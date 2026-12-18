# -*- coding: utf-8 -*-
"""
示波器 Blueprint (Siglent SDS5000X, SCPI over TCP)
=================================================
提供示波器通道配置、自动测量值读取、截图获取 API。
连接/断开/状态由统一连接管理器 (ConnectionManager) 管理, 不提供独立接口
(示波器与其它仪器一致, 部署时自动连接, 走 /api/connect 与 /api/disconnect)。

路由:
  POST /api/scope/setup       配置通道 (channel/scale/offset/coupling/bandwidth)
  GET  /api/scope/measure     读取自动测量值 (?channel=1)
  GET  /api/scope/screenshot  获取截图 (返回 PNG 或 BMP 二进制)
  GET  /api/scope/stream      MJPEG 实时画面流
  GET  /api/scope/waveform    raw 波形采样点 (包络降采样+受控深度对, 诊断/存档专用, #108)
  POST /api/scope/bitstream/export       导出当前示波器各通道比特流 → 后端备份 (异步任务)
  GET  /api/scope/bitstream/export/status  查询导出任务进度/结果
  GET  /api/scope/bitstream/list         列出比特流历史备份
  GET  /api/scope/bitstream/view         读取单份比特流备份 (前端示波器式回放)
  POST /api/scope/bitstream/delete       删除单份比特流备份
"""
import os, sys, time, io, glob, json, base64, threading, tempfile, copy, math
from flask import Blueprint, jsonify, request, send_file, Response, current_app, has_app_context, has_request_context, g
from PIL import Image

from src.services.runtime import state as st
from src.services.runtime import get_services
from src.services.waveforms import scope_sidecar
from src.utils.logger import log as _log
from src.runtime_paths import data_path
from src.utils.validator import validate_range as _vrange
from src.services.scope_diagnostics import ScopeDiagnosticsService, SCOPE_SOURCES, normalize_scope, sample_transform
from src.services.manual_instruments import ManualOperationBusy

bp = Blueprint('scope', __name__)

_diagnostic_binding_lock = threading.Lock()


def _diagnostics():
    services = get_services()
    with _diagnostic_binding_lock:
        diagnostic = current_app.extensions.get('powertest.scope_diagnostics')
        if diagnostic is None or diagnostic.state is not services.state:
            diagnostic = getattr(services, 'scope_diagnostics', None)
            if diagnostic is None:
                diagnostic = ScopeDiagnosticsService(services.state, getattr(services, 'manual', None))
            current_app.extensions['powertest.scope_diagnostics'] = diagnostic
        return diagnostic


@bp.before_request
def _diagnostic_admission():
    data = request.get_json(silent=True) if request.method == 'POST' else None
    if request.method == 'POST' and data is None and request.get_data(cache=True).strip():
        return jsonify({'ok': False, 'error': '请求参数必须为有效 JSON 对象'}), 400
    if data is not None and not isinstance(data, dict):
        return jsonify({'ok': False, 'error': '请求参数必须为 JSON 对象'}), 400
    name = (data or {}).get('scope', request.args.get('scope'))
    try:
        g.scope_key = normalize_scope(name)
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    if request.path in ('/api/scope/setup', '/api/scope/measure',
                        '/api/scope/screenshot', '/api/scope/stream') and g.scope_key != 'siglent':
        return jsonify({'ok': False, 'error': '泰克示波器仅支持诊断波形与比特流读取'}), 400
    if request.path in ('/api/scope/waveform', '/api/scope/bitstream/depth'):
        diagnostic = _diagnostics()
        if diagnostic._closed:
            return jsonify({'ok': False, 'error': '应用正在关闭'}), 503
        lease = diagnostic.manual.reader_lease()
        if not lease.__enter__():
            lease.__exit__(None, None, None)
            return jsonify({'ok': False, 'error': '测试或另一个仪器操作正在执行，诊断读取已禁用'}), 409
        g.scope_reader_lease = lease
    elif request.path == '/api/scope/bitstream/export':
        diagnostic = _diagnostics()
        if diagnostic._closed:
            return jsonify({'ok': False, 'error': '应用正在关闭'}), 503
        try:
            reservation = diagnostic.manual.reserve(request.path, cancellable=False)
        except ManualOperationBusy as exc:
            return jsonify({'ok': False, 'error': str(exc)}), 409
        g.scope_export_reservation = (diagnostic, reservation['id'])


@bp.after_request
def _release_diagnostic_admission(response):
    lease = g.pop('scope_reader_lease', None)
    if lease is not None:
        lease.__exit__(None, None, None)
    entry = g.pop('scope_export_reservation', None)
    if entry is not None and not g.pop('scope_export_deferred', False):
        body = response.get_json(silent=True) or {'ok': response.status_code < 400}
        entry[0].manual.finish(entry[1], body, response.status_code)
    return response


@bp.teardown_request
def _teardown_diagnostic_admission(error):
    lease = g.pop('scope_reader_lease', None)
    if lease is not None:
        lease.__exit__(None, None, None)
    entry = g.pop('scope_export_reservation', None)
    if entry is not None and not g.pop('scope_export_deferred', False):
        entry[0].manual.finish(entry[1], {'ok': False, 'error': '诊断请求异常'}, 500)


def _pick_scope(name=None):
    try:
        driver, key = _diagnostics().select(name)
        return driver, key, None
    except (ValueError, ConnectionError) as exc:
        return None, None, (jsonify({'ok': False, 'error': str(exc)}), 400)


def _read_archive(directory, name):
    record = st._archive_read(directory, name)
    if not has_request_context():
        return record
    body = request.get_json(silent=True) if request.method == 'POST' else None
    specified = request.args.get('scope') is not None or isinstance(body, dict) and 'scope' in body
    if record is not None and specified:
        try:
            source = normalize_scope((record.get('params') or {}).get('scope'))
        except ValueError:
            return None
        if source != g.scope_key:
            return None
    return record


def _integer_value(raw):
    if isinstance(raw, bool):
        raise ValueError('布尔值不是整数参数')
    number = float(raw)
    if not math.isfinite(number) or not number.is_integer():
        raise ValueError('参数必须为有限整数')
    return int(number)

# ── MJPEG 流广播机制 (模块级, 不依赖 app_state) ──
# 单生产者: 后台线程按固定间隔截图+压缩一次, 存共享最新帧
# 多消费者: 每个 /api/scope/stream 连接轮询帧序号, 各自推送共享帧
# 昂贵部分(截图占USB锁~1.1s + JPEG压缩)只做一次, N 个用户共享一份帧字节
_stream_lock = threading.Lock()
_screenshot_lock = threading.Lock()  # 防止并发截图竞争示波器硬件
_producer_thread = None              # type: threading.Thread | None
_producer_stop = threading.Event()
_active_conns = 0                    # 活跃流连接数 (MJPEG 直连)
_sse_viewers = 0                     # SSE 帧通道订阅数 (修复61: 共享前端架构, 帧并入 SSE)
_broadcast_frame = None              # bytes: 最新 JPEG 帧
_broadcast_mime = 'image/jpeg'
_broadcast_seq = 0                   # int: 帧序号, 消费者据此判断新帧
_producer_start_lock = threading.Lock()
_frame_binding_lock = threading.Lock()


def _app_frames():
    """Factory apps own their frames; main's module runtime is a legacy bridge."""
    if not has_app_context():
        return None
    runtime = current_app.extensions.get('powertest.web_runtime')
    channel = getattr(runtime, '_scope_mod', None)
    if getattr(channel, '_app_scoped', False):
        return channel
    if runtime is not None:
        return None  # The explicit main module keeps legacy globals/monkeypatches.
    services = current_app.extensions.get('powertest.services')
    if services is None:
        return None
    with _frame_binding_lock:
        channel = current_app.extensions.get('powertest.scope_frames')
        if channel is None:
            from src.services.scope_frames import ScopeFrameService
            channel = ScopeFrameService(services.state, _process_scope_frame,
                                        target_interval=TARGET_INTERVAL, test_interval=TEST_INTERVAL)
            current_app.extensions['powertest.scope_frames'] = channel
        return channel

# USB(USBTMC) 模式下截图一帧 ~1.1s, 目标间隔必须留出锁窗口:
# 间隔过小会让流线程几乎 100% 占用全局 USB 锁, 健康检查 *IDN? 抢不到锁/
# 固件忙 NAK 致探活失败 → 频繁断联-重连循环 (实机踩坑)
TARGET_INTERVAL = 1.5  # 截图后至少留 ~0.4s 空闲锁窗口
TEST_INTERVAL = 3.0    # 测试运行中降速为 3s/帧, 避免与测试引擎竞争 SCPI


def _process_scope_frame(bmp_bytes):
    """JPEG 压缩，保持原始分辨率 1280x800"""
    try:
        img = Image.open(io.BytesIO(bmp_bytes))
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=40, optimize=True)
        return buf.getvalue(), 'image/jpeg'
    except Exception:
        return bmp_bytes, 'image/bmp'


def _scope_producer_loop(state=None):
    """后台截图生产者 (常驻 daemon 线程, 进程内单例)

    有连接时按 TARGET/TEST_INTERVAL 截图+压缩一次, 更新共享帧供所有连接推送;
    无连接或示波器未连接时 1s 空转, 不截图不占 USB 锁 (重连后自动恢复推帧)。
    单帧失败不退出, 下轮重试。
    """
    global _broadcast_frame, _broadcast_mime, _broadcast_seq
    state = state if state is not None else get_services().state
    while not _producer_stop.is_set():
        with _stream_lock:
            has_conns = _active_conns > 0 or _sse_viewers > 0
        if not has_conns or not state.scope_connected:
            _producer_stop.wait(1.0)
            continue
        interval = TEST_INTERVAL if state.test_running else TARGET_INTERVAL
        t0 = time.time()
        try:
            with _screenshot_lock:
                bmp_data = state.engine.scope.get_screenshot()
            if bmp_data and len(bmp_data) > 100:
                frame_data, content_type = _process_scope_frame(bmp_data)
                with _stream_lock:
                    _broadcast_frame = frame_data
                    _broadcast_mime = content_type
                    _broadcast_seq += 1
        except Exception:
            pass  # 单帧失败不退出, 下轮重试
        remaining = interval - (time.time() - t0)
        if remaining > 0:
            _producer_stop.wait(remaining)


def _ensure_producer():
    """确保生产者线程已启动 (懒启动, 常驻直到进程退出)"""
    global _producer_thread
    channel = _app_frames()
    if channel is not None:
        return channel._ensure_producer()
    with _producer_start_lock:
        if _producer_thread is None or not _producer_thread.is_alive():
            state = get_services().state  # Resolve the legacy owner before losing request context.
            _producer_stop.clear()
            _producer_thread = threading.Thread(target=_scope_producer_loop, args=(state,), daemon=True)
            _producer_thread.start()
    return True


def stop_producer():
    channel = _app_frames()
    if channel is not None:
        return channel.stop_producer()
    _producer_stop.set()
    if _producer_thread and _producer_thread is not threading.current_thread():
        _producer_thread.join(timeout=6)

_TMP_MAX_FILES = 50  # _scope_tmp 目录最大保留文件数

def _cleanup_scope_tmp(tmp_dir):
    """清理 _scope_tmp 目录: 文件数超过阈值时删除最旧的文件"""
    try:
        files = glob.glob(os.path.join(tmp_dir, '*'))
        if len(files) <= _TMP_MAX_FILES:
            return
        # 按修改时间升序, 删除最旧的
        files.sort(key=os.path.getmtime)
        for f in files[:len(files) - _TMP_MAX_FILES]:
            try:
                os.remove(f)
            except OSError:
                pass
    except Exception:
        pass


@bp.route('/api/scope/setup', methods=['POST'])
def api_scope_setup():
    """配置示波器通道
    Body: {
        "channel": 1,           # 1~4
        "scale": 0.01,          # V/div
        "offset": 0,            # V (可选)
        "coupling": "AC",       # AC/DC/GND (可选)
        "bandwidth": "20M"      # 20M/FULL (可选)
    }
    """
    # 测试运行中禁止改通道配置: 纹波/动态/短路等正在采集的波形数据会全部作废 (P0-G)
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 示波器通道配置已禁用'}), 409
    if not st.scope_connected:
        return jsonify({'ok': False, 'error': '示波器未连接'}), 400
    data = request.get_json(silent=True) or {}
    channel = int(data.get('channel', 1))
    scale = float(data.get('scale', 0.02))
    offset = data.get('offset', 0)
    coupling = data.get('coupling', 'AC')
    bandwidth = data.get('bandwidth', '20M')
    # 参数范围校验
    ok, msg = _vrange(channel, 1, 4, 'channel')
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    if int(channel) != channel:
        return jsonify({'ok': False, 'error': 'channel 必须为整数'}), 400
    coupling = (coupling or 'AC').upper().strip()
    if coupling not in ('AC', 'DC', 'GND'):
        return jsonify({'ok': False, 'error': 'coupling 必须为 AC/DC/GND 之一，当前值: %s' % coupling}), 400
    try:
        offset = float(offset) if offset is not None else None
    except (TypeError, ValueError):
        offset = None
    ok, info = st.engine.scope_setup_channel(channel, scale, offset, coupling, bandwidth)
    return jsonify({'ok': ok, 'info': info})


@bp.route('/api/scope/measure', methods=['GET'])
def api_scope_measure():
    """读取自动测量值
    Query: ?channel=1
    返回: {"ok": true, "measurements": {vpp, vrms, vavg, vmax, vmin, freq, period}}
    """
    if not st.scope_connected:
        return jsonify({'ok': False, 'error': '示波器未连接'}), 400
    channel = int(request.args.get('channel', 1))
    ok, msg = _vrange(channel, 1, 4, 'channel')
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    meas = st.engine.scope_get_measurements(channel)
    if meas is None:
        return jsonify({'ok': False, 'error': '读取失败或无信号'}), 500
    return jsonify({'ok': True, 'measurements': meas, 'channel': channel})


@bp.route('/api/scope/screenshot', methods=['GET'])
def api_scope_screenshot():
    """获取示波器截图
    Query: ?download=1 (可选, 触发下载)
    返回: image/png 或 image/bmp 二进制
    """
    if not st.scope_connected:
        return jsonify({'ok': False, 'error': '示波器未连接'}), 400
    fmt = request.args.get('fmt', 'png').lower()
    # 保存到临时文件
    tmp_dir = data_path('_scope_tmp', legacy=os.path.join(st._BASE, '_scope_tmp'))
    os.makedirs(tmp_dir, exist_ok=True)
    ext = 'png' if fmt == 'png' else 'bmp'
    path = os.path.join(tmp_dir, 'scope_shot.%s' % ext)
    result = st.engine.scope_get_screenshot(path)
    # 清理积累的临时文件
    _cleanup_scope_tmp(tmp_dir)
    if not result or not os.path.exists(result):
        return jsonify({'ok': False, 'error': '截图失败'}), 500
    # 实际后缀可能是 .bmp (无 Pillow 时), 按真实后缀返回
    actual_ext = os.path.splitext(result)[1].lstrip('.')
    mime = 'image/png' if actual_ext == 'png' else 'image/bmp'
    download = request.args.get('download', '0') == '1'
    filename = 'scope_%s.%s' % (time.strftime('%Y%m%d_%H%M%S'), actual_ext)
    try:
        if download:
            return send_file(result, mimetype=mime, as_attachment=True, download_name=filename)
        return send_file(result, mimetype=mime)
    except Exception as e:
        _log("API error in bp_scope: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


# ── Raw 波形回读 (修复166续48/续50, backlog #108) ──────────────
# 诊断/存档专用通道: 读后软件降采样 (本机固件 WF? 单发载荷随存储深度配置变:
# 250Mpts=6.25M 点/12.5MB, 1.25Mpts=0.5M 点/1MB — 续54 对照; 驱动按块头动态
# 解析; SCPI 限点不存在 — 方言实证见 siglent_sds.py 注释块)。三条硬约束:
#   ① 绝不进测试主流程 → busy 直接 409 (不排队不等待, 与测试线程抢 TCP 是卡死帮凶);
#   ② 与 MJPEG 截图生产者串行 → 持 _screenshot_lock (非阻塞失败即 409 忙);
#   ③ 载荷受控 — 卡死与 250Mpts 重载荷(12.5MB)强相关 (续54/55), 取数默认降至
#      1.25Mpts 轻载荷(1MB), 收尾恒恢复 250M (驱动受控深度对); 全通道放行,
#      depth 参数限固件合法档位 (档位表与驱动 _WF_DEPTH_LADDER 一致性有单测锁)。
# 固件合法深度档位 (须与 SiglentSDS._WF_DEPTH_LADDER 一致, test_scope_raw_waveform 锁):
_DEPTH_LADDER = ('250K', '1.25M', '2.5M', '12.5M', '25M', '125M', '250M')
_RAW_WAVEFORM_TIMEOUT_NOTE = ('raw 波形回读: 默认 1.25M 档实机约 10-20s (受控深度升降对 '
                              '含降档校验+传输+恢复校验; 传输本身 1MB 约 8-11s), 高深度档载荷'
                            '更大更久, 调用方 curl 超时建议 >=150s')


def _bounded_raw_failure_meta(meta):
    """Failure responses carry scalar diagnostics, never waveform arrays."""
    result = {}
    for key in ('depth_before', 'depth_used', 'depth_restore_ok', 'was_running',
                'timebase', 'mdepth', 'displayed_channels'):
        value = (meta or {}).get(key)
        if value is None or isinstance(value, (bool, int, float)):
            result[key] = value
        elif isinstance(value, str):
            result[key] = value[:64]
    return result


def _raw_failure(data, scope=None):
    cleanup = getattr(scope, 'last_capture_cleanup', None)
    if isinstance(cleanup, dict) and cleanup.get('ok') is False:
        errors = [{'code': str(error.get('code', 'scope_capture_cleanup_failed'))[:80],
                   'message': str(error.get('message', ''))[:256]}
                  for error in (cleanup.get('errors') or [])[:8] if isinstance(error, dict)]
        return {'ok': False, 'error': 'scope_capture_cleanup_failed',
                'message': '示波器波形传输收尾失败，回读未完成；请检查仪器状态。',
                'meta': {'cleanup_errors': errors}}
    if data is not None and (data.get('meta') or {}).get('depth_restore_ok') is False:
        return {'ok': False, 'error': 'memory_depth_restore_failed',
                'message': '示波器存储深度恢复失败，回读未完成；请检查仪器状态。',
                'meta': _bounded_raw_failure_meta(data.get('meta'))}
    if data is None:
        error = getattr(scope if scope is not None else st.engine.scope, '_last_raw_error', None)
        if isinstance(error, dict) and error.get('error') in (
                'memory_depth_restore_unavailable', 'scope_trace_state_unavailable'):
            return {'ok': False, 'error': error['error'],
                    'message': '当前示波器通道配置无法保证存储深度恢复，请先检查显示通道。',
                    'meta': _bounded_raw_failure_meta(error.get('meta'))}
    return None


@bp.route('/api/scope/waveform', methods=['GET'])
def api_scope_waveform():
    """raw 波形采样点 (包络降采样) — AI 定量诊断入口, 见 SKILL.md 配方。
    Query: ?channel=1..4  &max_points=200..20000 (默认4000)
           &depth=250K|1.25M|2.5M|12.5M|25M|125M|250M (默认 1.25M, 档位外 400)
    返回: {ok, channel, points, voltage[], vmin[], vmax[], x0, dx, raw_points,
           decim_step, meta{vdiv,timebase,sample_rate,mdepth,depth_before,
           depth_used,depth_restore_ok,was_running,...}}
    注意: 取数期间存储深度临时降档、收尾恒恢复 250Mpts (受控深度对, 续55);
          取数会短暂切换 trace 显示。默认档实机单次约 10-20s (含深度升降校验)。
    """
    if g.scope_key == 'siglent' and not st.scope_connected:
        return jsonify({'ok': False, 'error': '示波器未连接'}), 400
    # 测试运行中禁止 (backlog #108 硬约束②: 只作诊断/存档, 不得进测试主流程)
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, raw 波形回读已禁用'}), 409
    scope, scope_key, selection_error = _pick_scope(g.scope_key)
    if selection_error:
        return selection_error
    depth_ladder = _DEPTH_LADDER if scope_key == 'siglent' else tuple(getattr(scope, '_WF_DEPTH_LADDER', ()))
    depth_capabilities = _diagnostics().describe(scope_key)[1] if scope_key != 'siglent' else None

    def _int_arg(name, raw, lo, hi, default):
        if raw is None:
            return default, None
        try:
            v = _integer_value(raw)
        except (TypeError, ValueError):
            return None, '%s 无效: %s' % (name, raw)
        if v < lo or v > hi:
            return None, '%s=%d 超出范围 [%d, %d]' % (name, v, lo, hi)
        return v, None

    def _depth_arg(raw):
        """depth 参数: 合法档位 (大小写宽容) 或等价点数; 档位外 → 400 文案。"""
        if raw is None:
            return None, None
        s = str(raw).strip().upper()
        if depth_capabilities and depth_capabilities.get('record_length_mode') == 'range' and s in ('FOLLOW', 'CURRENT'):
            return None, None
        if s in depth_ladder:
            return s, None
        try:
            n = _integer_value(raw)
        except (TypeError, ValueError):
            return None, 'depth 无效: %s (合法档位 %s)' % (raw, '/'.join(depth_ladder))
        _pts = ({'250K': 250000, '1.25M': 1250000, '2.5M': 2500000, '12.5M': 12500000,
                 '25M': 25000000, '125M': 125000000, '250M': 250000000}
                if scope_key == 'siglent' else getattr(scope, '_WF_DEPTH_PTS', {}))
        for k, v in _pts.items():
            if v == n:
                return k, None
        if depth_capabilities and depth_capabilities.get('record_length_mode') == 'range' and ScopeDiagnosticsService.supports_record_length(n, depth_capabilities):
            return str(n), None
        return None, 'depth=%s 非固件合法档位 (档位外值会被固件静默忽略), 合法: %s' % (
            raw, '/'.join(depth_ladder))

    channel, ch_err = _int_arg('channel', request.args.get('channel'), 1, 4, 1)
    if ch_err:
        return jsonify({'ok': False, 'error': ch_err}), 400
    max_points, mp_err = _int_arg('max_points', request.args.get('max_points'),
                                  200, 20000, 4000)
    if mp_err:
        return jsonify({'ok': False, 'error': mp_err}), 400
    depth, dp_err = _depth_arg(request.args.get('depth'))
    if dp_err:
        return jsonify({'ok': False, 'error': dp_err}), 400
    # 与截图生产者串行 (锁被流线程短期持有 ~1-2s/帧, 等一轮)
    if not _screenshot_lock.acquire(timeout=15):
        return jsonify({'ok': False, 'error': '截图流忙, 请稍后重试 (15s 未等到示波器空闲窗口)'}), 409
    try:
        if scope_key != 'siglent':
            try:
                data = _diagnostics().typed_read(scope, 'get_waveform_raw', channel=channel,
                                                max_points=max_points, depth=depth, timeout=120, scope_key=scope_key)
            except RuntimeError as exc:
                failure = _raw_failure(None, scope)
                if failure is not None:
                    return jsonify(failure), 502
                return jsonify({'ok': False, 'error': str(exc)}), 502
        else:
            data = scope.get_waveform_raw(channel=channel, max_points=max_points, depth=depth)
    finally:
        _screenshot_lock.release()
    failure = _raw_failure(data, scope)
    if failure is not None:
        st._log_access('SCOPE_RAW_FAIL', failure['error'])
        return jsonify(failure), 500
    if data is None:
        st._log_access('SCOPE_RAW_FAIL', 'channel=%d max_points=%d depth=%s' % (channel, max_points, depth))
        return jsonify({'ok': False,
                        'error': 'raw 回读失败 (传输/解析/换算任一环节, 详见服务端 [示波器] 日志; %s)'
                                 % _RAW_WAVEFORM_TIMEOUT_NOTE}), 500
    st._log_access('SCOPE_RAW_OK', 'ch=%d points=%d raw=%d step=%d elapsed_ms=%s' % (
        channel, data['points'], data['raw_points'], data['decim_step'],
        data['meta'].get('transfer_ms')))
    return jsonify({'ok': True, 'scope': scope_key, **data})


@bp.route('/api/scope/stream')
def api_scope_stream():
    """MJPEG 流: multipart/x-mixed-replace 持续推送示波器截图帧

    广播模式: 所有连接共享同一生产者线程的最新帧, 多用户可同时观看。
    前端用 <img src="/api/scope/stream"> 即可显示实时画面。
    - 慢消费者只丢自己的帧, 不影响生产者和其他连接
    - 连接断开/GeneratorExit 时注销, 引用计数归零后生产者空转
    """
    if not st.scope_connected:
        return jsonify({'ok': False, 'error': '示波器未连接'}), 400
    runtime = current_app.extensions.get('powertest.web_runtime')
    if runtime is not None and runtime._shutdown_event.is_set():
        return jsonify({'ok': False, 'error': 'Application is shutting down'}), 503
    frames = _app_frames() or sys.modules[__name__]
    with frames._stream_lock:
        frames._active_conns += 1
        try:
            if not frames._ensure_producer():
                frames._active_conns -= 1
                return jsonify({'ok': False, 'error': 'Frame service is closed'}), 503
        except Exception:
            frames._active_conns -= 1
            raise

    boundary = b'scopeframe'
    unregistered = False

    def unregister():
        nonlocal unregistered
        with frames._stream_lock:
            if not unregistered:
                unregistered = True
                frames._active_conns = max(0, frames._active_conns - 1)

    def generate():
        last_seq = 0
        try:
            while not frames._producer_stop.is_set():
                # 0.5s 轮询新帧 (可被 Event/GeneratorExit 打断, 断开响应及时)
                if frames._producer_stop.wait(0.5):
                    break
                with frames._stream_lock:
                    frame = frames._broadcast_frame
                    seq = frames._broadcast_seq
                    mime = frames._broadcast_mime
                if seq != last_seq and frame:
                    last_seq = seq
                    yield (b'--' + boundary + b'\r\n' +
                           b'Content-Type: ' + mime.encode() + b'\r\n' +
                           b'Content-Length: ' + str(len(frame)).encode() + b'\r\n\r\n' +
                           frame + b'\r\n')
        except GeneratorExit:
            return
        except (BrokenPipeError, ConnectionError, ConnectionResetError):
            return
        except Exception:
            return
        finally:
            # 注销本连接; 归零后生产者自动空转 (不占 USB 锁)
            unregister()

    response = Response(generate(), mimetype='multipart/x-mixed-replace; boundary=scopeframe')
    # Closing before the generator's first iteration must release its slot too.
    response.call_on_close(unregister)
    return response


# ── 比特流导出与备份 (计算工具·示波器比特流显示器, /calculator) ─────────
# 用户在 /calculator 比特流页点"导出": 控制当前示波器把所选通道的 raw 波形
# (比特流) 逐通道回读, 归档到 outputs/backups/scope_bitstream/, 供前端示波器
# 式回放 (时间/垂直刻度、通道叠加、放大镜缩放)。
# 硬约束完全沿用 #108 raw 回读: busy 409 不排队; 与截图生产者串行
# (_screenshot_lock); 固件 WF? 限速 (驱动 _WF_MIN_INTERVAL=30s) — 多通道为
# 分时采集, 通道间由工作线程等够限速间隔, 叠加显示按各自 x0/dx 对齐。
# 异步任务模型: WF? 单通道 10-20s, 多通道串行可达数分钟, 不占 HTTP 请求线程。
_BITSTREAM_DIR = 'scope_bitstream'   # outputs/backups 下的归档子目录
_BITSTREAM_KEEP = 20                 # 保留份数 (与 BACKUP_KEEP 惯例一致)
def _valid_sidecar_name(name):
    return isinstance(name, str) and bool(name) and not any(x in name for x in ('/', '\\', '..'))


def _sidecar_invalid(error):
    return jsonify({'ok': False, 'code': 'scope_sidecar_invalid',
                    'error': '波形存储损坏或格式不受支持: %s' % error}), 422


_bs_export_lock = threading.Lock()   # 防 double-start
_bs_export_state = {
    'running': False, 'done': False, 'progress': '', 'error': '',
    'file': None, 'channels': [], 'channels_done': [], 'failed': [],
    'started_at': 0, 'finished_at': 0,
}


def _resolve_bin(path):
    """Use the committed reference; fall back to v2 only if the old v1 is absent."""
    if path.endswith('.bin2') or os.path.isfile(path):
        return path
    v2 = scope_sidecar.v2_path_for(path)
    return v2 if os.path.isfile(v2) else path


def _drop_archive(json_path):
    # Delete/retention must not race the asynchronous metadata commit and
    # resurrect an archive after the user has removed it.
    with _bs_compact_lock:
        if (_bs_compact_state.get('running')
                and _bs_compact_state.get('file') == os.path.basename(json_path)):
            return False
        _drop_archive_files(json_path)
        return True


def _drop_archive_files(json_path):
    """删除一份备份: json + 它 `channels[*].bin` 引用的 int16 sidecar。

    sidecar 名**必须取自 JSON**（设计上与备份文件名解耦: 改名只动 json, 二进制沿用
    params.uid 命名, /raw 端点同样只认 bin 字段）——早先按文件名前缀找, 改过名的
    备份就删不掉 sidecar, 淘汰时也会堆积上百 MB 孤儿文件。前缀扫描仅作兜底。
    """
    d = os.path.dirname(json_path) or '.'
    stem = os.path.basename(json_path)[:-5]
    doomed = set()
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            rec = json.load(f)
        for ch in (rec.get('channels') or {}).values():
            b = ch.get('bin') if isinstance(ch, dict) else None
            if _valid_sidecar_name(b):
                doomed.add(b)
                if b.endswith('.int16.bin'):
                    doomed.add(scope_sidecar.v2_path_for(b))
    except Exception:
        pass
    try:
        for n in os.listdir(d):
            if n.startswith(stem + '_C') and (n.endswith('.int16.bin') or n.endswith('.bin2')):
                doomed.add(n)
    except OSError:
        pass
    try:
        if os.path.isfile(json_path):
            os.remove(json_path)
    except OSError:
        pass
    for n in doomed:
        try:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                os.remove(p)
        except OSError:
            pass


def _bitstream_export_worker(channels, depth, max_points, full=False, deep_points=0,
                             scope_obj=None, scope_key='siglent', state_obj=None,
                             export_state=None, cancel_event=None):
    """后台导出线程: 逐通道 get_waveform_raw → 归档 json (保留近 _BITSTREAM_KEEP 份)。

    full=True: 全分辨率原始波形 (max_points='full', step=1) — 三数组相等只存一份
    base64 float32 ('raw64.v'), 前端解码后自补 vmin/vmax; 避免几十 MB JSON。
    """
    scope_key = normalize_scope(scope_key)
    state = state_obj if state_obj is not None else get_services().state
    slot = export_state if export_state is not None else _bs_export_state
    scope = scope_obj if scope_obj is not None else state.engine.scope
    cancel = cancel_event if cancel_event is not None else threading.Event()
    state._log_access('BITSTREAM_START', 'channels=%s depth=%s max_points=%s full=%s' % (
        channels, depth or '1.25M', 'full' if full else max_points, full))
    min_interval = 31.0
    try:
        min_interval = float(getattr(scope, '_WF_MIN_INTERVAL', 30))
    except Exception:
        pass
    # 限速基准必须取驱动类属性"上一次真实传输时刻" (跨任务持续有效), 不能从 0 起算:
    # 否则每次导出的首个通道都不等窗, 撞上驱动 _WF_MIN_INTERVAL 快检直接返回 None
    # (实机 2026-09-05: 2.5M 档成功后 6s 发起的 12.5M 导出 2s 即 CH_FAIL, 看着像
    #  "固件不支持高深度", 实为未让路)。
    last_transfer = 0.0
    try:
        last_transfer = float(getattr(scope, '_wf_last_transfer', 0.0) or 0.0)
    except Exception:
        last_transfer = 0.0
    results = {}
    failed = []
    # 深读模式下备份名必须先定, 二进制 sidecar 才能共用同一 stem: <stem>_C<n>.int16.bin
    stem = time.strftime('%Y%m%d_%H%M%S') + '_%03d' % (int(time.time() * 1000) % 1000)
    deep_bins = []
    try:
        for ch in channels:
            if cancel.is_set() or state.check_test_busy():   # 导出中途开测: 立即让路, 绝不与测试线程抢 SCPI
                slot['error'] = ('比特流导出已取消' if cancel.is_set() else '测试运行中, 导出中止 (已取通道数据保留)')
                break
            wait = last_transfer + min_interval - time.time()
            if wait > 0:
                slot['progress'] = '固件限速等待 %.0fs 后回读 C%d' % (wait, ch)
                if cancel.wait(wait):
                    slot['error'] = '比特流导出已取消'
                    break
            if cancel.is_set() or state.check_test_busy():
                slot['error'] = ('比特流导出已取消' if cancel.is_set() else '测试运行中, 导出中止 (已取通道数据保留)')
                break
            slot['progress'] = '正在回读 C%d (单通道约 10-20s)...' % ch
            data = None
            deep_fh = None
            bin_name = None
            if deep_points:
                tdir0 = os.path.join(state._backups_dir, _BITSTREAM_DIR)
                os.makedirs(tdir0, exist_ok=True)
                bin_name = '%s_C%d.int16.bin' % (stem, ch)
                deep_bins.append(os.path.join(tdir0, bin_name))
                deep_fh = open(deep_bins[-1], 'wb')
                target = '整条当前记录' if deep_points == -1 else '目标 %s 点' % format(int(deep_points), ',')
                slot['progress'] = '正在分片深读 C%d (%s)...' % (ch, target)
            lock_wait = 20 if last_transfer == 0 else 5
            try:
                if _screenshot_lock.acquire(timeout=lock_wait):
                    try:
                        kwargs = {'channel': ch, 'depth': depth}
                        if deep_points:
                            kwargs.update(deep_points=int(deep_points), deep_sink=deep_fh)
                        else:
                            kwargs['max_points'] = 'full' if full else max_points
                        if scope_key != 'siglent':
                            kwargs.update(timeout=120, cancel_event=cancel)
                            try:
                                data = ScopeDiagnosticsService.typed_read(scope, 'get_waveform_raw', scope_key=scope_key, **kwargs)
                            except RuntimeError as exc:
                                slot.setdefault('failed_why', {})[str(ch)] = str(exc)
                        else:
                            data = scope.get_waveform_raw(**kwargs)
                    finally:
                        _screenshot_lock.release()
            finally:
                if deep_fh is not None:
                    try:
                        deep_fh.close()
                    except Exception:
                        pass
            last_transfer = time.time()
            failure = _raw_failure(data, scope)
            if failure is not None:
                # A valid transfer with failed instrument cleanup is a failed
                # capture. Keep raw evidence separately; never publish it as an
                # ordinary bitstream archive or continue on the unsafe state.
                slot['error'] = failure['error']
                slot['failure_meta'] = failure['meta']
                failed.append(ch)
                slot['failed'] = list(failed)
                results.clear()
                slot['channels_done'] = []
                try:
                    diagnostic_dir = os.path.join(state._backups_dir, _BITSTREAM_DIR, 'failed')
                    os.makedirs(diagnostic_dir, exist_ok=True)
                    evidence = []
                    for path in deep_bins:
                        if os.path.isfile(path):
                            name = os.path.basename(path)
                            os.replace(path, os.path.join(diagnostic_dir, name))
                            evidence.append(name)
                    diagnostic = {'ok': False, 'error': failure['error'], 'channel': ch,
                                  'meta': failure['meta'], 'raw_files': evidence}
                    with open(os.path.join(diagnostic_dir, stem + '.json'), 'w', encoding='utf-8') as file:
                        json.dump(diagnostic, file, ensure_ascii=False)
                    slot['diagnostics'] = [stem + '.json', *evidence]
                    # Bound retained failures independently of normal archives.
                    records = sorted(glob.glob(os.path.join(diagnostic_dir, '*.json')))
                    for old in records[:-10]:
                        with open(old, encoding='utf-8') as file:
                            record = json.load(file)
                        for name in record.get('raw_files') or []:
                            if os.path.basename(name) == name:
                                candidate = os.path.join(diagnostic_dir, name)
                                if os.path.isfile(candidate):
                                    os.remove(candidate)
                        os.remove(old)
                except Exception as exc:
                    _log('scope failed capture evidence save failed: %s' % exc)
                state._log_access('BITSTREAM_CH_FAIL', failure['error'])
                break
            if deep_points and data is not None:
                # 驱动没按深读形态返回 → 判失败, 绝不把半吊子数据写成备份
                if not data.get('deep'):
                    data = None
                else:
                    data['bin'] = bin_name
                    data['full_res'] = True
            if data is not None:
                if full:
                    try:
                        import numpy as np
                        data['raw64'] = {'v': base64.b64encode(
                            np.asarray(data['voltage'], dtype='<f4').tobytes()).decode('ascii')}
                        data['full_res'] = True
                        for _k in ('voltage', 'vmin', 'vmax'):
                            data.pop(_k, None)
                    except Exception as e:
                        _log("bp_scope bitstream full-res encode failed ch%d: %s" % (ch, e))
                        data = None
                if data is not None:
                    results[str(ch)] = data
                    slot['channels_done'].append(ch)
                    state._log_access('BITSTREAM_CH_OK', 'ch=%d points=%d raw=%d full=%s' % (
                        ch, data['points'], data['raw_points'], full))
                    slot['progress'] = 'C%d 完成 (%d/%d)' % (ch, len(results), len(channels))
            if data is None:
                if bin_name:
                    failed_bin = os.path.join(state._backups_dir, _BITSTREAM_DIR, bin_name)
                    if os.path.isfile(failed_bin):
                        os.remove(failed_bin)
                failed.append(ch)
                slot['failed'] = list(failed)
                why = str(getattr(scope, 'last_error', '') or '').strip()
                if why:
                    slot.setdefault('failed_why', {})[str(ch)] = why
                slot['progress'] = 'C%d 回读失败%s' % (ch, (' — ' + why) if why else '')
                state._log_access('BITSTREAM_CH_FAIL', 'ch=%d' % ch)

        fname = None
        if results:
            payload = {
                'test_type': _BITSTREAM_DIR,
                'type_label': _BITSTREAM_DIR,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'ts': time.time(),
                'count': len(results),
                'records': [],   # 归档惯例字段 (本类型无记录列表, 波形数据在 channels)
                'params': {'channels': list(channels), 'depth': depth or '1.25M',
                           'max_points': ('full' if full else max_points), 'full': full,
                           'deep_points': int(deep_points or 0),
                           # uid 与备份文件名解耦: 重命名 json 不动 sidecar, 深读端点只认
                           # channels[ch]['bin'] 字段 (防改名后二进制失联)
                           'scope': scope_key,
                           'model': str(getattr(scope, 'model', '') or SCOPE_SOURCES[scope_key]['model']),
                           'uid': stem},
                'channels': results,
            }
            try:
                tdir = os.path.join(state._backups_dir, _BITSTREAM_DIR)
                os.makedirs(tdir, exist_ok=True)
                fname = stem + '.json'
                fpath = os.path.join(tdir, fname)
                tmp_path = '%s.tmp.%d' % (fpath, threading.get_ident())
                with open(tmp_path, 'w', encoding='utf-8') as f:
                    json.dump(payload, f, ensure_ascii=False)
                os.replace(tmp_path, fpath)
                files = sorted((os.path.join(tdir, n) for n in os.listdir(tdir)
                                if n.endswith('.json') and not n.endswith('.tmp')),
                               key=lambda p: p)
                while len(files) > _BITSTREAM_KEEP:
                    _drop_archive(files.pop(0))
            except Exception as e:
                fname = None
                slot['error'] = '备份写入失败: %s' % e
                _log("bp_scope bitstream archive error: %s" % e)
        # 未产出备份: 清掉本次已写的 sidecar, 不留孤儿大文件
        if not fname and deep_bins:
            for p in deep_bins:
                try:
                    if os.path.isfile(p):
                        os.remove(p)
                except OSError:
                    pass
        if export_state is None:
            # The owned entry point publishes completion only after releasing
            # its reservation. Legacy direct workers have no such owner.
            slot.update(running=False, done=True, finished_at=time.time())
        slot['file'] = fname
        if fname:
            slot['progress'] = '完成'
        elif not results and not slot['error']:
            slot['error'] = '全部通道回读失败 (%s); %s' % (
                ','.join(str(c) for c in failed) or '-', _RAW_WAVEFORM_TIMEOUT_NOTE)
            slot['progress'] = '失败'
        else:
            slot['progress'] = '结束 (未产生备份)'
        state._log_access('BITSTREAM_END', 'ok=%s file=%s failed=%s' % (
            bool(fname), fname, failed))
    except Exception:
        if not locals().get('fname'):
            for path in deep_bins:
                try:
                    if os.path.isfile(path):
                        os.remove(path)
                except OSError:
                    pass
        raise


def _owned_bitstream_export(diagnostic, operation_id, scope, scope_key,
                            channels, depth, max_points, full, deep_points):
    """A captured application owner, never a background request-local proxy."""
    slot = diagnostic.export_state
    try:
        _bitstream_export_worker(channels, depth, max_points, full, deep_points,
                                 scope_obj=scope, scope_key=scope_key,
                                 state_obj=diagnostic.state, export_state=slot,
                                 cancel_event=diagnostic.cancel_event)
    except Exception as exc:
        slot.update(error='比特流导出异常: %s' % exc, progress='失败', file=None)
    finally:
        with diagnostic.export_lock:
            cleanup_failed = slot.get('failure_meta') is not None
            clear_abort = getattr(scope, 'clear_abort', None)
            if callable(clear_abort):
                try:
                    clear_abort()
                except Exception as exc:
                    cleanup_failed = True
                    slot.update(error='示波器取消状态清理失败: %s' % exc, progress='失败')
            cancelled = diagnostic.cancel_event.is_set() and not cleanup_failed
            if cancelled:
                slot.update(error='比特流导出已取消', cancelled=True, progress='已取消')
            ok = bool(slot.get('file')) and not slot.get('error') and not slot.get('failed')
            diagnostic.manual.finish(operation_id,
                {'ok': ok, 'error': slot.get('error') or '部分通道回读失败'}, 200 if ok else 502)
            slot.update(running=False, done=True, finished_at=time.time(),
                        state='cancelled' if cancelled else 'completed' if ok else 'failed')


@bp.route('/api/scope/bitstream/export/cancel', methods=['POST'])
def api_scope_bitstream_cancel():
    data = request.get_json(silent=True) or {}
    diagnostic = _diagnostics()
    with diagnostic.export_lock:
        slot = diagnostic.export_state
        if not data.get('operation_id') or data['operation_id'] != slot.get('operation_id'):
            return jsonify({'ok': False, 'error': '操作 ID 已过期，未停止当前导出'}), 409
        if slot.get('scope') != g.scope_key:
            return jsonify({'ok': False, 'error': '导出来源不匹配'}), 409
        if slot.get('running'):
            diagnostic.cancel_event.set()
            abort = getattr(diagnostic.export_scope, 'abort', None)
            if callable(abort):
                abort()  # Driver cancellation is an explicitly lock-free flag.
            slot['progress'] = '正在取消，等待当前传输与清理完成'
            slot.update(cancel_requested=True, state='stopping')
        return jsonify({'ok': True, 'operation_id': slot['operation_id'],
                        'scope': slot['scope'], 'running': slot.get('running', False),
                        'done': slot['done'], 'state': slot['state'],
                        'cancel_requested': slot['cancel_requested']})


@bp.route('/api/scope/bitstream/export', methods=['POST'])
def api_scope_bitstream_export():
    """导出当前示波器所选通道比特流并归档 (异步任务受理, 进度查 export/status)。

    Body: {"channels": [1,2], "depth": "1.25M", "max_points": 4000}
    """
    data = request.get_json(silent=True) or {}
    _sc, scope_key, selection_error = _pick_scope(g.scope_key)
    if selection_error:
        return selection_error
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 比特流导出已禁用'}), 409
    channels = data.get('channels', [1])
    if not isinstance(channels, list) or not channels:
        return jsonify({'ok': False, 'error': 'channels 必须为非空数组, 如 [1,2]'}), 400
    norm = []
    for c in channels:
        try:
            c = _integer_value(c)
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': '通道无效: %s' % c}), 400
        if c < 1 or c > 4:
            return jsonify({'ok': False, 'error': '通道号超出 1-4: %d' % c}), 400
        if c not in norm:
            norm.append(c)
    norm.sort()
    full = data.get('full', False)
    if not isinstance(full, bool):
        return jsonify({'ok': False, 'error': 'full 必须为布尔值'}), 400
    deep_points = 0
    dp = data.get('deep_points')
    if dp:
        # 深读 (分片取满 point_num): 原始 int16 直存 sidecar, 与 full 的 float32 base64 互斥
        try:
            deep_points = _integer_value(dp)
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'deep_points 无效'}), 400
        if deep_points != -1 and (deep_points < 100000 or deep_points > 250000000):
            return jsonify({'ok': False, 'error': 'deep_points 超出 [10万, 2.5亿] (-1 = 整条记录全量)'}), 400
        full = False
    max_points = data.get('max_points', 4000)
    if not full and not deep_points:
        try:
            max_points = _integer_value(max_points)
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'max_points 无效'}), 400
        if max_points < 200 or max_points > 20000:
            return jsonify({'ok': False, 'error': 'max_points 超出 [200, 20000]'}), 400
    else:
        max_points = 0   # 全分辨率模式忽略桶数
    # Follow uses the panel's current record as the requested transfer target.
    # Tek never changes record depth. Siglent's controlled raw path may adjust
    # capture settings and always restores/verifies 250M in the driver finally;
    # no API or ordinary test writes memory-depth commands directly.
    depth = data.get('depth')
    follow = depth is None or str(depth).strip().upper() in ('', 'FOLLOW', 'CURRENT')
    _ladder = tuple(getattr(_sc, '_WF_DEPTH_LADDER', _DEPTH_LADDER))
    _map = getattr(_sc, '_WF_DEPTH_PTS', {})
    if follow:
        if _sc is None:
            return jsonify({'ok': False, 'error': '示波器未连接, 读不到当前存储深度'}), 409
        try:
            cur_pts = int(ScopeDiagnosticsService.typed_read(_sc, 'get_memory_depth', scope_key=scope_key)
                          if scope_key != 'siglent' else _sc.get_memory_depth() or 0)
        except Exception as e:
            return jsonify({'ok': False, 'error': '读取当前存储深度失败: %s' % e}), 500
        depth = next((k for k, v in _map.items() if int(v) == cur_pts), '')
        capabilities = _diagnostics().describe(scope_key)[1]
        if capabilities.get('record_length_mode') == 'range' and ScopeDiagnosticsService.supports_record_length(cur_pts, capabilities):
            depth = 'FOLLOW'
        if not depth:
            return jsonify({'ok': False, 'error': '当前存储深度 %s 点不在标准档位表内, '
                            '请在示波器面板上选一个标准深度 (%s)' % (format(cur_pts, ','), '/'.join(_ladder))}), 400
    else:
        depth = str(depth).strip().upper()
        if depth not in _ladder:
            capabilities = _diagnostics().describe(scope_key)[1]
            try:
                value = _integer_value(depth)
            except (ValueError, TypeError):
                value = None
            if capabilities.get('record_length_mode') != 'range' or value is None or not ScopeDiagnosticsService.supports_record_length(value, capabilities):
                return jsonify({'ok': False, 'error': 'depth 非固件合法档位, 合法: %s'
                                % '/'.join(_ladder)}), 400
    # Explicit point targets use the driver's declared observed capacity.
    # Tek resolves -1 against the actual record during transfer, so a newly
    # observed installed option or a panel change cannot truncate full record.
    if deep_points:
        _fuse = _diagnostics().describe(scope_key)[1]['deep_max_points']
        if _fuse <= 0:
            return jsonify({'ok': False, 'error': '所选示波器未声明深读能力'}), 400
        if deep_points != -1:
            deep_points = min(deep_points, _fuse)
    # deep_points = -1 → 整条记录全量。**不能在这里查 ACQ:POIN?**: 那是"改深度之前"的
    # 记录长度 (09-05 实机抓出: 请求 depth=250M + deep_points=-1, 解析出 1.25M 点并
    # 真按 1.25M 导了, 日志 CH_OK points=1250000 raw=250000000 铁证)。正解 = 传驱动
    # 上限, 由驱动在传输时刻的 want=min(want, total_rec) 夹成当时的真实记录长度。
    if deep_points == -1 and scope_key == 'siglent':
        deep_points = _fuse
    diagnostic, operation_id = g.scope_export_reservation
    with diagnostic.export_lock:
        if diagnostic._closed:
            return jsonify({'ok': False, 'error': '应用正在关闭，导出未启动'}), 503
        if diagnostic.export_state['running']:
            return jsonify({'ok': False, 'error': '已有比特流导出任务进行中, 请等待完成'}), 409
        clear_abort = getattr(_sc, 'clear_abort', None)
        if callable(clear_abort):
            clear_abort()
        diagnostic.cancel_event.clear()
        diagnostic.export_state.update({
            'running': True, 'done': False, 'progress': '任务受理', 'error': '',
            'failure_meta': None, 'diagnostics': [],
            'file': None, 'channels': norm, 'channels_done': [], 'failed': [],
            'started_at': time.time(), 'finished_at': 0,
            'scope': scope_key, 'operation_id': operation_id, 'failed_why': {},
            'cancelled': False, 'cancel_requested': False, 'state': 'running',
        })
        diagnostic.export_scope = _sc
    try:
        # Ownership lasts through every channel, archive commit and cleanup;
        # a test cannot enter between the HTTP acknowledgement and worker I/O.
        with diagnostic.export_lock:
            if diagnostic._closed:
                diagnostic.export_state.update(running=False, done=True, state='cancelled',
                                                error='应用正在关闭，导出未启动')
                return jsonify({'ok': False, 'error': '应用正在关闭，导出未启动'}), 503
            g.scope_export_deferred = True
            thread = threading.Thread(target=_owned_bitstream_export,
                             args=(diagnostic, operation_id, _sc, scope_key,
                                   norm, depth, max_points, full, deep_points),
                             name='scope-bitstream-export', daemon=True)
            diagnostic.export_thread = thread
            thread.start()
    except Exception:
        g.scope_export_deferred = False
        diagnostic.export_state.update(running=False, done=True, error='无法启动导出线程')
        raise
    # 实测标定: 单片 6.25M 点 ≈ 9s/片 (25M=4片→36s), 非深读每通道 ≈ 35s
    est = (len(norm) * 5 + int(-(-deep_points // 6250000)) * 9) if deep_points else len(norm) * 35
    return jsonify({'ok': True, 'channels': norm, 'depth': depth or '1.25M',
                    'max_points': ('full' if full else max_points), 'full': full,
                    'deep_points': deep_points,
                    'scope': scope_key, 'operation_id': operation_id,
                    'running': True, 'state': 'running', 'cancel_requested': False,
                    'note': (('泰克导出按当前已采集记录分通道读取，不修改存储深度；可轮询进度。')
                             if scope_key != 'siglent' else
                            '%s导出为分时逐通道回读 (固件 30s 限速), 预计 %d-%d s, '
                            '可用 export/status 轮询进度' % (
                                '全分辨率模式 (备份文件较大), ' if full else '',
                                len(norm) * 15, est))})


@bp.route('/api/scope/bitstream/export/status', methods=['GET'])
def api_scope_bitstream_status():
    """查询比特流导出任务进度/结果。"""
    diagnostic = _diagnostics()
    with diagnostic.export_lock:
        snapshot = copy.deepcopy(diagnostic.export_state)
    return jsonify({'ok': True, **snapshot})


@bp.route('/api/scope/bitstream/list', methods=['GET'])
def api_scope_bitstream_list():
    """列出比特流历史备份 (新→旧, 最多 _BITSTREAM_KEEP 份)。"""
    entries = st._archive_list(_BITSTREAM_DIR)
    entries.reverse()
    return jsonify({'ok': True, 'backups': entries, 'total': len(entries)})


@bp.route('/api/scope/bitstream/view', methods=['GET'])
def api_scope_bitstream_view():
    """读取单份比特流备份。返回 channels: {'1': {voltage,vmin,vmax,x0,dx,raw_points,
    decim_step,meta}, ...} + params + timestamp。"""
    fname = request.args.get('file', '')
    payload = _read_archive(_BITSTREAM_DIR, fname)
    if payload is None:
        return jsonify({'ok': False, 'error': '备份不存在或文件名无效'}), 404
    if str(request.args.get('meta', '')).lower() in ('1', 'true', 'yes'):
        # 低带宽客户端: 只回元数据 (波形经 /window 按窗口取), 避免整包 base64 过公网
        slim = {}
        for k, ch in (payload.get('channels') or {}).items():
            if not isinstance(ch, dict):
                continue
            c = {kk: ch.get(kk) for kk in ('channel', 'points', 'raw_points', 'decim_step',
                                           'x0', 'dx', 'meta', 'deep', 'bin', 'full_res')}
            c['has_payload'] = bool(ch.get('bin') or (ch.get('raw64') or {}).get('v')
                                    or ch.get('voltage') is not None)
            slim[k] = c
        payload = dict(payload)
        payload['channels'] = slim
        payload['meta_only'] = True
    return jsonify({'ok': True, **payload})


@bp.get('/api/scope/bitstream/download')
def api_scope_bitstream_download():
    """Download a complete offline waveform, including deep-read sidecars."""
    from src.services.scope_waveform_file import build_waveform_file
    fname = request.args.get('file', '')
    payload = _read_archive(_BITSTREAM_DIR, fname)
    if payload is None:
        return jsonify(ok=False, error='备份不存在或文件名无效'), 404
    def read_raw(key, start, count):
        name = payload['channels'][key]['bin']
        if not _valid_sidecar_name(name):
            raise ValueError('波形二进制文件名无效')
        path = _resolve_bin(os.path.join(st._backups_dir, _BITSTREAM_DIR, name))
        if scope_sidecar.total_points(path) != payload['channels'][key]['points']:
            raise ValueError('波形二进制点数与备份不符')
        return scope_sidecar.read_points(path, start, start + count)
    try:
        output = build_waveform_file(payload, read_raw)
    except (ValueError, OSError, scope_sidecar.SidecarError) as error:
        return jsonify(ok=False, error=str(error)), 422
    response = send_file(output, mimetype='application/x-powertest-waveform',
                         as_attachment=True, download_name=os.path.splitext(fname)[0] + '.ptwave', max_age=0)
    response.call_on_close(output.close)
    return response


@bp.route('/api/scope/bitstream/raw', methods=['GET'])
def api_scope_bitstream_raw():
    """深读备份的二进制切片 (int16 小端裸数据, 供前端分块建包络金字塔/放大时取原窗)。

    Query: file=<备份.json> & ch=<1..4> & from=<起始点序号> & count=<点数>
    返回 application/octet-stream + 头 X-Total-Points / X-Bytes; 越界自动夹紧不报错。
    波形文件名取自备份内的 channels[ch]['bin'] (与备份改名解耦), 且禁止路径分隔符。
    """
    fname = request.args.get('file', '')
    rec = _read_archive(_BITSTREAM_DIR, fname)
    if rec is None:
        return jsonify({'ok': False, 'error': '备份不存在或文件名无效'}), 404
    try:
        ch = int(request.args.get('ch', 1))
        frm = int(request.args.get('from', 0))
        cnt = int(request.args.get('count', 0))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'ch/from/count 必须为整数'}), 400
    if not (1 <= ch <= 4):
        return jsonify({'ok': False, 'error': 'ch 必须为 1~4'}), 400
    chan = (rec.get('channels') or {}).get(str(ch))
    if not chan or not chan.get('bin'):
        return jsonify({'ok': False, 'error': '该通道无深读二进制数据 (非 deep 备份)'}), 404
    bin_name = chan['bin']
    if not _valid_sidecar_name(bin_name):
        return jsonify({'ok': False, 'error': 'sidecar 文件名无效'}), 400
    try:
        bpath = _resolve_bin(os.path.join(st._backups_dir, _BITSTREAM_DIR, bin_name))
    except (scope_sidecar.SidecarError, OSError) as error:
        return _sidecar_invalid(error)
    if not os.path.isfile(bpath):
        return jsonify({'ok': False, 'error': '二进制数据缺失 (sidecar 不存在)'}), 404
    try:
        total_points = scope_sidecar.total_points(bpath)
    except (scope_sidecar.SidecarError, OSError) as error:
        return _sidecar_invalid(error)
    frm = max(0, min(frm, total_points))
    cnt = max(1, min(cnt if cnt > 0 else 1, 2000000))
    cnt = min(cnt, total_points - frm)
    try:
        scale, offset = sample_transform(chan.get('meta') or {})
    except (ValueError, TypeError) as error:
        return _sidecar_invalid(error)
    transform_headers = {'X-Scale': repr(scale), 'X-Offset': repr(offset),
                         'X-Sample-Dtype': 'int16-le'}
    if cnt <= 0:
        return Response(b'', mimetype='application/octet-stream',
                        headers={'X-Total-Points': str(total_points), 'X-Bytes': '0',
                                 **transform_headers})
    try:
        blob = scope_sidecar.read_points(bpath, frm, frm + cnt)
    except (scope_sidecar.SidecarError, OSError) as error:
        return _sidecar_invalid(error)
    return Response(blob, mimetype='application/octet-stream',
                    headers={'X-Gzip-Ok': '1',        # int16 载荷 opt-in gzip (真实波形实测 ~13~19%)
                             'X-Total-Points': str(total_points),
                             'X-Bytes': str(len(blob)),
                             **transform_headers,
                             'Cache-Control': 'no-store'})


@bp.route('/api/scope/bitstream/window', methods=['GET'])
def api_scope_bitstream_window():
    """按窗口返回**降采样包络** (int16 min/max 交替), 为低带宽客户端 (外网 ~3Mbps) 设计。

    Query: file=<备份.json> & ch=<1..4> & buckets=<目标桶数, 默认 8192, 上限 40万>
           [&from=<起始点> &to=<结束点>] (缺省 = 整条记录)
    响应: application/octet-stream, 每桶 4 字节 (min,max 小端 int16 **原始码**),
          头 X-Buckets / X-Total-Points / X-Scale (伏每码, 乘回即电压)。
    意义: 6.25M 点备份从 31.8MB 降到 8192桶=32KB(0.1s) / 40万桶=1.6MB(4.4s),
          深读 25M 点从 50MB 同比例下降 —— 客户端不再需要整段下载。
    三种存储形态都支持: int16 sidecar(deep) / base64 float32(full) / vmin+vmax 列表(降采样)。
    """
    fname = request.args.get('file', '')
    rec = _read_archive(_BITSTREAM_DIR, fname)
    if rec is None:
        return jsonify({'ok': False, 'error': '备份不存在或文件名无效'}), 404
    try:
        ch = int(request.args.get('ch', 1))
        buckets = int(request.args.get('buckets', 8192))
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'ch/buckets 必须为整数'}), 400
    if not (1 <= ch <= 4):
        return jsonify({'ok': False, 'error': 'ch 必须为 1~4'}), 400
    chan = (rec.get('channels') or {}).get(str(ch))
    if not chan:
        return jsonify({'ok': False, 'error': '该通道无数据'}), 404
    buckets = max(1, min(buckets, 400000))
    meta = chan.get('meta') or {}
    try:
        scale, offset = sample_transform(meta)
    except (TypeError, ValueError) as error:
        return _sidecar_invalid(error)
    import numpy as np
    import base64 as _b64
    codes = None
    total = int(chan.get('points') or 0)
    try:
        lo_raw = int(request.args.get('from') or 0)
        hi_raw = request.args.get('to', '')
        hi_raw = None if hi_raw == '' else int(hi_raw)
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': 'from/to 必须为整数'}), 400

    def _bounds(n):
        if n <= 0:
            return 0, 0
        lo = lo_raw
        hi = n if hi_raw is None else hi_raw
        lo = max(0, min(lo, max(0, n - 1)))
        hi = max(lo + 1, min(hi, n))
        return lo, hi

    if chan.get('bin'):
        bin_name = chan['bin']
        if not _valid_sidecar_name(bin_name):
            return jsonify({'ok': False, 'error': 'sidecar 文件名无效'}), 400
        try:
            bpath = _resolve_bin(os.path.join(st._backups_dir, _BITSTREAM_DIR, bin_name))
        except (scope_sidecar.SidecarError, OSError) as error:
            return _sidecar_invalid(error)
        if not os.path.isfile(bpath):
            return jsonify({'ok': False, 'error': '二进制数据缺失 (sidecar 不存在)'}), 404
        try:
            total = scope_sidecar.total_points(bpath)
            lo, hi = _bounds(total)
            codes = np.frombuffer(scope_sidecar.read_points(bpath, lo, hi), dtype='<i2')
        except (scope_sidecar.SidecarError, OSError) as error:
            return _sidecar_invalid(error)
    elif (chan.get('raw64') or {}).get('v'):
        v = np.frombuffer(_b64.b64decode(chan['raw64']['v']), dtype='<f4')
        total = len(v)
        lo, hi = _bounds(total)
        codes = np.rint((v[lo:hi] - offset) / scale).astype('<i2')
    elif chan.get('vmin') is not None and chan.get('vmax') is not None:
        mn0 = np.asarray(chan['vmin'], dtype='<f4')
        mx0 = np.asarray(chan['vmax'], dtype='<f4')
        total = len(mn0)
        lo, hi = _bounds(total)
        seg_mn, seg_mx = mn0[lo:hi], mx0[lo:hi]
        k = max(1, -(-len(seg_mn) // buckets))
        nb = len(seg_mn) // k
        if nb < 1:
            return jsonify({'ok': False, 'error': '窗口过窄'}), 400
        out = np.empty((nb, 2), dtype='<i2')
        out[:, 0] = np.rint((seg_mn[:nb * k].reshape(nb, k).min(axis=1) - offset) / scale).astype('<i2')
        out[:, 1] = np.rint((seg_mx[:nb * k].reshape(nb, k).max(axis=1) - offset) / scale).astype('<i2')
        return Response(out.tobytes(), mimetype='application/octet-stream', headers={
            'X-Gzip-Ok': '1',   # 二进制载荷 opt-in gzip
            'X-Buckets': str(nb), 'X-Total-Points': str(total), 'X-Scale': repr(scale),
            'X-Offset': repr(offset), 'X-Sample-Dtype': 'int16-le',
            'Cache-Control': 'private, max-age=60'})
    if codes is None or not len(codes):
        return jsonify({'ok': False, 'error': '该备份没有可用的波形数据'}), 404
    k = max(1, -(-len(codes) // buckets))
    nb = len(codes) // k
    if nb < 1:
        return jsonify({'ok': False, 'error': '窗口过窄'}), 400
    blk = codes[:nb * k].reshape(nb, k)
    out = np.empty((nb, 2), dtype='<i2')
    out[:, 0] = blk.min(axis=1)
    out[:, 1] = blk.max(axis=1)
    return Response(out.tobytes(), mimetype='application/octet-stream', headers={
        'X-Gzip-Ok': '1',   # 二进制载荷 opt-in gzip
        'X-Buckets': str(nb), 'X-Total-Points': str(total), 'X-Scale': repr(scale),
        'X-Offset': repr(offset), 'X-Sample-Dtype': 'int16-le',
        'Cache-Control': 'private, max-age=60'})


@bp.route('/api/scope/bitstream/depth', methods=['GET'])
def api_scope_bitstream_depth():
    """查示波器**当前**存储深度与记录总点数。

    存储深度在本功能里不可选 (波形由用户在面板上手动抓好), 前端只把它当读数显示。
    """
    try:
        _sc, info = _diagnostics().describe(g.scope_key)
    except ValueError as error:
        return jsonify({'ok': False, 'error': str(error)}), 400
    scope_key = info['scope']
    out = {'ok': True, **info}
    if not info['connected']:
        return jsonify({**out, 'points': 0, 'label': '', 'ladder_ok': False, 'acq_points': 0})
    try:
        out['points'] = int(ScopeDiagnosticsService.typed_read(_sc, 'get_memory_depth', scope_key=scope_key)
                            if scope_key != 'siglent' else _sc.get_memory_depth() or 0)
    except Exception as e:
        return jsonify({'ok': False, 'error': '读 MDEPTH 失败: %s' % e}), 500
    out.update(_diagnostics().describe(scope_key)[1])  # Refresh observed option capacity after the actual read.
    try:
        out['label'] = next((k2 for k2, v in getattr(_sc, '_WF_DEPTH_PTS', {}).items()
                             if int(v) == out['points']), '')
    except Exception:
        out['label'] = ''
    out['ladder_ok'] = bool(out['label'])
    if out.get('record_length_mode') == 'range':
        out['ladder_ok'] = ScopeDiagnosticsService.supports_record_length(out['points'], out)
        if out['ladder_ok'] and not out['label']:
            out['label'] = format(out['points'], ',') + ' 点'
    try:
        out['acq_points'] = int(_sc._wf_acq_points() or 0)
    except Exception:
        out['acq_points'] = 0
    return jsonify(out)


def _bs_compact_do(fname):
    """把深读备份的 int16 sidecar 就地转成 v2 容器: 4MB 定长分块 + 每块 lzma-6,
    并探测"低字节恒零"→ 裁成 1 字节/点 (满速率 5GSa/s 下有效垂直分辨率只有 ~8bit)。

    为什么不在响应路径上压: 实测 lzma-6 要 13~17s/40MB, 476MB 侧车=200s; 而它是
    "存一次、发多次"的数据, 压一次就终身受益, 读侧只需解压 (快 10~20 倍, 单块 ~40ms)。
    幂等: 已有 v2 就跳过; /raw 与 /window 语义不变 (仍吐裸 int16), 前端零改动。
    """
    rec = _read_archive(_BITSTREAM_DIR, fname)
    if rec is None:
        return {'ok': False, 'error': '备份不存在或文件名无效'}
    rec = copy.deepcopy(rec)                     # failed commit must not mutate cached metadata
    tdir = os.path.join(st._backups_dir, _BITSTREAM_DIR)
    out, originals, changed = [], [], False
    for key, ch in (rec.get('channels') or {}).items():
        if not isinstance(ch, dict) or not ch.get('bin'):
            continue
        bn = ch['bin']
        if not _valid_sidecar_name(bn):
            return {'ok': False, 'error': 'sidecar 文件名无效'}
        p1 = os.path.join(tdir, bn)
        try:
            p2 = scope_sidecar.v2_path_for(p1)
            if bn.endswith('.bin2'):
                info = scope_sidecar.validate(p2)
                out.append({'channel': ch.get('channel'), 'bin': bn, 'skipped': True})
                continue
            if not os.path.isfile(p1):
                raise FileNotFoundError('Original v1 sidecar is missing')
            # Recover safely after a prior metadata commit failure: an existing
            # v2 must be decoded and match the still-present original exactly.
            if not os.path.isfile(p2):
                scope_sidecar.build_v2(p1, progress=_bs_compact_prog)
            info = scope_sidecar.validate(p2)
            original = scope_sidecar.validate(p1)
            if (info['total_points'] != original['total_points']
                    or info['raw_sha256'] != original['raw_sha256']):
                raise scope_sidecar.SidecarError('V2 does not match the original samples')
        except Exception as e:
            return {'ok': False, 'error': '压缩或完整性校验失败 (保留原 sidecar): %s' % e}
        ch['bin'] = os.path.basename(p2)
        ch['bin_v2'] = info                      # 比例/块数/裁位, 便于事后核对
        originals.append(p1)
        changed = True
        out.append({'channel': ch.get('channel'), 'bin': ch['bin'],
                    'raw_bytes': info['raw_bytes'], 'packed_bytes': info['packed_bytes'],
                    'ratio_pct': info['ratio'], 'blocks': info['blocks'],
                    'code_shift': info['code_shift']})
    if changed:
        fpath = os.path.join(tdir, fname)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=tdir,
                                             prefix=fname + '.', suffix='.tmp', delete=False) as f:
                tmp = f.name
                json.dump(rec, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, fpath)
            tmp = None
            scope_sidecar._sync_directory(tdir)
        except Exception as e:
            return {'ok': False, 'error': '写回元数据失败: %s' % e}
        finally:
            if tmp is not None:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        for p1 in originals:                      # JSON 已指向 v2, 原件可删
            try:
                os.remove(p1)
            except OSError:
                pass
    st._log_access('BITSTREAM_COMPACT', '%s %s' % (fname, out))
    return {'ok': True, 'file': fname, 'changed': changed, 'channels': out}


# ── compact 异步任务槽 (500MB 实测几十分钟, 同步 POST 必被客户端超时掐断) ──
_bs_compact_lock = threading.Lock()
_bs_compact_state = {'running': False, 'done': False, 'progress': '', 'error': '',
                     'result': None, 'file': None}


def _bs_compact_prog(done, total):
    _bs_compact_state['progress'] = '压缩 %s / %s 点 (%.0f%%)' % (
        format(int(done), ','), format(int(total), ','), 100.0 * int(done) / max(1, int(total)))


def _bs_compact_thread(fname):
    try:
        res = _bs_compact_do(fname)
        _bs_compact_state['result'] = res
        _bs_compact_state['error'] = '' if res.get('ok') else str(res.get('error', ''))
    except Exception as e:
        _bs_compact_state['result'] = {'ok': False, 'error': str(e)}
        _bs_compact_state['error'] = '压缩异常: %s' % e
    finally:
        _bs_compact_state.update({'running': False, 'done': True})


@bp.route('/api/scope/bitstream/compact', methods=['POST'])
def api_scope_bitstream_compact():
    """受理一次备份归档压缩 (转 v2 容器: 4MB 分块 lzma + 裁恒零低字节), 立即返回。

    为什么必须异步: 500MB 级 lzma 实测要几十分钟 (09-05 现网: 客户端 120s 超时,
    服务端 2820s 才落盘, 中间无人知道进度)。轮询 /compact/status 看 progress/result。
    """
    data = request.get_json(silent=True) or {}
    fname = str(data.get('file') or '')
    if _read_archive(_BITSTREAM_DIR, fname) is None:
        return jsonify({'ok': False, 'error': '备份不存在或文件名无效'}), 404
    with _bs_compact_lock:
        if _bs_compact_state['running']:
            return jsonify({'ok': False, 'error': '已有归档压缩任务在跑, 请等待完成',
                            'progress': _bs_compact_state.get('progress')}), 409
        _bs_compact_state.update({'running': True, 'done': False, 'progress': '任务受理',
                                  'error': '', 'result': None, 'file': fname,
                                  'started_at': time.time()})
    threading.Thread(target=_bs_compact_thread, args=(fname,), daemon=True).start()
    return jsonify({'ok': True, 'started': True, 'file': fname,
                    'note': '异步压缩中, 轮询 /api/scope/bitstream/compact/status'})


@bp.route('/api/scope/bitstream/compact/status', methods=['GET'])
def api_scope_bitstream_compact_status():
    s = dict(_bs_compact_state)
    if s.get('started_at'):
        s['elapsed_sec'] = round(time.time() - s['started_at'], 1)
    s.pop('started_at', None)
    return jsonify({'ok': True, **s})


@bp.route('/api/scope/bitstream/delete', methods=['POST'])
def api_scope_bitstream_delete():
    """删除单份比特流备份。Body: {"file": "<文件名>.json"}"""
    data = request.get_json(silent=True) or {}
    fname = data.get('file', '')
    if (not fname or not fname.endswith('.json') or os.sep in fname
            or '/' in fname or '..' in fname):
        return jsonify({'ok': False, 'error': '文件名无效'}), 400
    fpath = os.path.join(st._backups_dir, _BITSTREAM_DIR, fname)
    if not os.path.isfile(fpath):
        return jsonify({'ok': False, 'error': '备份不存在'}), 404
    if _read_archive(_BITSTREAM_DIR, fname) is None:
        return jsonify({'ok': False, 'error': '备份来源不匹配'}), 404
    try:
        if not _drop_archive(fpath):
            return jsonify({'ok': False, 'error': '该备份正在压缩, 完成后才能删除'}), 409
    except OSError as e:
        return jsonify({'ok': False, 'error': '删除失败: %s' % e}), 500
    st._log_access('BITSTREAM_DELETE', fname)
    return jsonify({'ok': True})


@bp.route('/api/scope/bitstream/rename', methods=['POST'])
def api_scope_bitstream_rename():
    """重命名单份比特流备份。Body: {"file": "旧名.json", "new_name": "新名.json"}
    新旧名均仅允许备份目录内的 json 文件名 (防路径穿越); 同名已存在时 400。"""
    data = request.get_json(silent=True) or {}
    fname = data.get('file', '')
    new_name = (data.get('new_name') or '').strip()
    for name in (fname, new_name):
        if (not name or not name.endswith('.json') or os.sep in name
                or '/' in name or '..' in name):
            return jsonify({'ok': False, 'error': '文件名无效'}), 400
    tdir = os.path.join(st._backups_dir, _BITSTREAM_DIR)
    fpath = os.path.join(tdir, fname)
    npath = os.path.join(tdir, new_name)
    with _bs_compact_lock:
        if _bs_compact_state.get('running') and _bs_compact_state.get('file') == fname:
            return jsonify({'ok': False, 'error': '该备份正在压缩, 完成后才能重命名'}), 409
        if not os.path.isfile(fpath):
            return jsonify({'ok': False, 'error': '备份不存在'}), 404
        if _read_archive(_BITSTREAM_DIR, fname) is None:
            return jsonify({'ok': False, 'error': '备份来源不匹配'}), 404
        if os.path.exists(npath):
            return jsonify({'ok': False, 'error': '同名备份已存在'}), 400
        try:
            os.rename(fpath, npath)
        except OSError as e:
            return jsonify({'ok': False, 'error': '重命名失败: %s' % e}), 500
    st._log_access('BITSTREAM_RENAME', '%s -> %s' % (fname, new_name))
    return jsonify({'ok': True, 'file': new_name})

