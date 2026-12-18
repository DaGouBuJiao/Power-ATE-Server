# -*- coding: utf-8 -*-
"""仪器控制 Blueprint"""
import threading
import time
from flask import Blueprint, request, jsonify

from src.services.runtime import state as st, get_services
from src.utils.logger import log as _log
from src.api.manual_access import install_manual_access
from src.services.manual_instruments import ManualInstrumentService
from src.utils.validator import (
    validate_ac_voltage, validate_ac_frequency, validate_load_current,
    validate_load_mode_value, validate_dynamic_current,
    validate_dynamic_freq, validate_duty_cycle,
)

bp = Blueprint('control', __name__)
install_manual_access(bp, serial_gets=('/api/ac/measure', '/api/load/measure',
                                     '/api/dmm/measure', '/api/temp/read', '/api/pwr/measure'))


def _busy_guard():
    """测试/报告会话运行中拒绝仪器控制 (防止污染正在采集的数据, P0-G)。"""
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 仪器控制已禁用'}), 409
    return None


def _safe_float(val):
    try:
        return float(val) if val and 'ERROR' not in str(val) else None
    except Exception:
        return None


def _write_failed(result):
    """Preserve legacy None setters, but never report an explicit refusal as success."""
    if hasattr(result, 'ok'):
        if result.ok:
            return None
        return jsonify({'ok': False, 'error': result.message or '仪器未确认操作成功',
                        'code': result.code.value}), 502
    failed = result is False
    if isinstance(result, tuple) and result:
        failed = result[0] is False
    if isinstance(result, str):
        failed = result.strip().upper() in ('ERROR', 'TIMEOUT')
    if failed:
        return jsonify({'ok': False, 'error': '仪器未确认操作成功，请检查连接和服务器日志'}), 502
    return None


def _read_ac_measure():
    """读 AC Source 测量值 (IT7324 用 measure_vi, Chroma61602 用 query)"""
    if hasattr(st.engine.ac, 'measure_vi'):
        return st.engine.ac.measure_vi()
    v = _safe_float(st.engine.ac.query("MEAS:VOLT?"))
    i = _safe_float(st.engine.ac.query("MEAS:CURR?"))
    p = _safe_float(st.engine.ac.query("MEAS:POW?"))
    return v, i, p


# ==================== AC 电源控制 ====================

@bp.route('/api/ac/apply', methods=['POST'])
def api_ac_apply():
    g = _busy_guard()
    if g:
        return g
    data = request.get_json(silent=True) or {}
    try:
        v = float(data.get('v', 0))
        f = float(data.get('f', 50))
    except (ValueError, TypeError):
        return jsonify({'ok': False, 'error': '无效的电压/频率参数'}), 400
    ok, msg = validate_ac_voltage(v)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    ok, msg = validate_ac_frequency(f)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    if not getattr(st.engine.ac, '_connected', False):
        return jsonify({'ok': False, 'error': 'AC 电源未连接'}), 400
    try:
        failure = _write_failed(get_services().instruments.apply_ac(v, f))
        if failure:
            return failure
        return jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/ac/on', methods=['POST'])
def api_ac_on():
    g = _busy_guard()
    if g:
        return g
    # 修复93: CSRF 防护 — 状态变更端点仅接受 JSON (跨站 form 无法伪造)
    if not request.is_json:
        return jsonify({'ok': False, 'error': '需要 JSON 请求'}), 400
    if not getattr(st.engine.ac, '_connected', False):
        return jsonify({'ok': False, 'error': 'AC 电源未连接'}), 400
    try:
        failure = _write_failed(get_services().instruments.set_output('IT7324', True))
        if failure:
            return failure
        st.ac_output_on = True
        return jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/ac/off', methods=['POST'])
def api_ac_off():
    g = _busy_guard()
    if g:
        return g
    # 修复93: CSRF 防护 — 状态变更端点仅接受 JSON (跨站 form 无法伪造)
    if not request.is_json:
        return jsonify({'ok': False, 'error': '需要 JSON 请求'}), 400
    if not getattr(st.engine.ac, '_connected', False):
        return jsonify({'ok': False, 'error': 'AC 电源未连接'}), 400
    try:
        failure = _write_failed(get_services().instruments.set_output('IT7324', False))
        if failure:
            return failure
        st.ac_output_on = False
        return jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/ac/measure')
def api_ac_measure():
    if not getattr(st.engine.ac, '_connected', False):
        return jsonify({'ok': False, 'error': 'AC Source 未连接'}), 400
    try:
        with st._conn_lock:
            v, i, p = _read_ac_measure()
        return jsonify({'ok': True, 'v': v, 'i': i, 'p': p})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


# ==================== 温度仪 (SH-X) ====================

@bp.route('/api/temp/read')
def api_temp_read():
    if not getattr(st.engine.temp_meter, '_connected', False):
        return jsonify({'ok': False, 'error': '温度仪未连接'}), 400
    # 测试运行中禁用: 老化/自由组合可能正在占用 SH-X 串口 (串口互斥)
    if st.check_test_busy():
        return jsonify({'ok': False, 'error': '测试运行中, 温度读取已禁用'}), 409
    try:
        temps = st.engine.temp_meter.read_temperatures() or []
        # NaN(断偶/短路/通道关) → None 便于 JSON 序列化
        temps = [None if (isinstance(t, float) and t != t) else t for t in temps]
        return jsonify({'ok': True, 'temps': temps})
    except Exception as e:
        _log("API error in bp_control (temp): %s" % e)
        return jsonify({'ok': False, 'error': '温度读取失败，请查看服务器日志'}), 500


# ==================== 电子负载控制 ====================

@bp.route('/api/load/on', methods=['POST'])
def api_load_on():
    g = _busy_guard()
    if g:
        return g
    # 修复93: CSRF 防护 — 状态变更端点仅接受 JSON (跨站 form 无法伪造)
    if not request.is_json:
        return jsonify({'ok': False, 'error': '需要 JSON 请求'}), 400
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        failure = _write_failed(get_services().instruments.set_output('IT8514B+', True))
        if failure:
            return failure
        st.load_output_on = True
        return jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/load/off', methods=['POST'])
def api_load_off():
    g = _busy_guard()
    if g:
        return g
    # 修复93: CSRF 防护 — 状态变更端点仅接受 JSON (跨站 form 无法伪造)
    if not request.is_json:
        return jsonify({'ok': False, 'error': '需要 JSON 请求'}), 400
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        failure = _write_failed(get_services().instruments.set_output('IT8514B+', False))
        if failure:
            return failure
        st.load_output_on = False
        return jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/load/set', methods=['POST'])
def api_load_set():
    g = _busy_guard()
    if g:
        return g
    data = request.get_json(silent=True) or {}
    try:
        cur = float(data.get('current', 0))
    except (ValueError, TypeError):
        return jsonify({'ok': False, 'error': '无效的电流参数'}), 400
    ok, msg = validate_load_current(cur)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        failure = _write_failed(get_services().instruments.set_current(cur))
        if failure:
            return failure
        return jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/load/mode', methods=['POST'])
def api_load_mode():
    g = _busy_guard()
    if g:
        return g
    data = request.get_json(silent=True) or {}
    mode = data.get('mode', 'CC') or 'CC'
    if not isinstance(mode, str):
        return jsonify({'ok': False, 'error': '负载模式必须为字符串'}), 400
    mode = mode.upper().strip()
    try:
        value = float(data.get('value', 0))
    except (ValueError, TypeError):
        return jsonify({'ok': False, 'error': '无效的设定值'}), 400
    if mode not in ('CC', 'CV', 'CR', 'CW'):
        return jsonify({'ok': False, 'error': '不支持的模式: %s' % mode}), 400
    ok, msg = validate_load_mode_value(mode, value)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        result = get_services().instruments.command('IT8514B+', 'set_load_mode', mode, value)
        failure = _write_failed(result)
        return failure if failure else jsonify({'ok': True, 'mode': mode, 'value': value})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/load/dynamic', methods=['POST'])
def api_load_dynamic():
    g = _busy_guard()
    if g:
        return g
    data = request.get_json(silent=True) or {}
    try:
        low_a = float(data.get('low_a', 0))
        high_a = float(data.get('high_a', 0))
        freq = float(data.get('freq', 100))
        duty = float(data.get('duty', 50))
    except (ValueError, TypeError):
        return jsonify({'ok': False, 'error': '无效的参数'}), 400
    for _name, _val in [('low_a', low_a), ('high_a', high_a)]:
        ok, msg = validate_dynamic_current(_val)
        if not ok:
            return jsonify({'ok': False, 'error': msg}), 400
    ok, msg = validate_dynamic_freq(freq)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    ok, msg = validate_duty_cycle(duty)
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 400
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        result = get_services().instruments.command('IT8514B+', 'set_dynamic_mode', low_a, high_a, freq, duty)
        failure = _write_failed(result)
        return failure if failure else jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/load/stop_dynamic', methods=['POST'])
def api_load_stop_dynamic():
    g = _busy_guard()
    if g:
        return g
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        result = get_services().instruments.command('IT8514B+', 'stop_dynamic_mode')
        failure = _write_failed(result)
        return failure if failure else jsonify({'ok': True})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/load/measure')
def api_load_measure():
    if not getattr(st.engine.load, '_connected', False):
        return jsonify({'ok': False, 'error': '电子负载未连接'}), 400
    try:
        result = get_services().instruments.measure('IT8514B+', 'read_vi')
        failure = _write_failed(result)
        if failure:
            return failure
        v, i, p = result.value
        return jsonify({'ok': True, 'v': v, 'i': i, 'p': p})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


# ==================== 万用表测量 ====================

@bp.route('/api/dmm/measure')
def api_dmm_measure():
    if not getattr(st.engine.dmm, '_connected', False):
        return jsonify({'ok': False, 'error': '万用表未连接'}), 400
    try:
        result = get_services().instruments.measure('SDM3065X', 'read_voltage')
        failure = _write_failed(result)
        return failure if failure else jsonify({'ok': True, 'voltage': result.value})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


# ==================== 功率计测量 ====================

@bp.route('/api/pwr/measure')
def api_pwr_measure():
    """读功率计全部数据 (空载保护: pin<=1W 时不读 THD/PF)

    非测试运行时读面板缓存 (20s 周期后台刷新): read_all 8 字段逐项查询在
    USB 全局锁竞争下实测 4-6s, 直读会让 AC 等控制按钮排队数秒; 缓存未就绪
    时回退共享数据 pin, 不直读。测试运行中保持直读 (测量数据采集路径)。
    """
    if not getattr(st.engine.pwr, '_connected', False):
        return jsonify({'ok': False, 'error': '功率计未连接'}), 400
    if not st.test_running:
        cached = _cached_pwr()
        if cached:
            return jsonify({'ok': True, **cached})
        latest = st.engine.get_latest_meas() or {}
        return jsonify({'ok': True, 'pin': latest.get('pin')})
    try:
        with st._conn_lock:
            result = st.engine.pwr.read_all()
        return jsonify({'ok': True, **result})
    except Exception as e:
        _log("API error in bp_control: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


# ==================== 批量测量 ====================

# 面板测量缓存 (ac/pd): /api/measure/all 每次轮询直读 ac/pd 串口实测数百 ms
# (IT7324 单次 ~1s), 500ms 面板轮询被串口往返拖慢, 且测试运行中会与测试流程
# 抢串口。改为后台缓存线程周期刷新, 请求只读缓存 (毫秒级); 测试运行中缓存
# 线程暂停 (零串口访问), 请求返回最近已知值不闪烁; load/dmm/pwr 仍走后台
# 测量线程共享数据。
PANEL_CACHE_INTERVAL = 2.0   # 秒: ac/pd 缓存刷新周期 (tick 实际周期含串口耗时;
                             # 2s 而非 1s: IT7324 单次读 ~0.7s 持全局 USB 锁,
                             # 1s 间隔使缓存线程持续占锁, 拖慢 AC 控制按钮)
PWR_CACHE_INTERVAL = 20.0  # 秒: pwr 缓存刷新节流 (read_all 8 字段逐项查询实测 4-6s,
                           # 拉长节流周期避免长时间占用 USB 全局锁拖慢控制操作)
_panel_cache_lock = threading.Lock()
_panel_cache = {}            # {'ac': (ts, data), 'pd': (ts, data), 'pwr': (ts, data), 'pwr_ts': ts}
_panel_cache_thread = None


def _panel_cache_tick():
    """Skip busy ticks atomically; background reads never interleave manual PD."""
    services = get_services()
    manual = getattr(services, 'manual', None) or ManualInstrumentService(services.state)
    with manual.reader_lease() as accepted:
        if accepted:
            _panel_cache_tick_owned()


def _panel_cache_tick_owned():
    """One bounded tick owns read admission; failure preserves last valid data."""
    if st.test_running:
        return
    if getattr(st.engine.ac, '_connected', False):
        try:
            v, i, p = _read_ac_measure()
            with _panel_cache_lock:
                _panel_cache['ac'] = (time.time(), {'v': v, 'i': i, 'p': p})
        except Exception:
            pass  # 保留旧值, 下一轮重试
    if hasattr(st.engine, 'pd') and st.engine.pd and getattr(st.engine.pd, 'connected', False):
        try:
            mv, ma, error = st.engine.pd.get_status()
            if not error:
                with _panel_cache_lock:
                    _panel_cache['pd'] = (time.time(), {'mv': mv, 'ma': ma})
        except Exception:
            pass
    # 功率计: 低频刷新 (非测试运行时 _meas_loop 已跳过功率计, 面板 pwr 数据源
    # 转移到这里; 测试运行中由 _meas_loop 提供, 此处不读)
    if getattr(st.engine.pwr, '_connected', False):
        now = time.time()
        with _panel_cache_lock:
            last = _panel_cache.get('pwr_ts', 0)
        if now - last >= PWR_CACHE_INTERVAL:
            try:
                data = st.engine.pwr.read_all()
                with _panel_cache_lock:
                    _panel_cache['pwr'] = (now, data)
                    _panel_cache['pwr_ts'] = now
            except Exception:
                pass  # 保留旧值, 下一轮重试


def _panel_cache_loop():
    """后台缓存线程 (daemon, 懒启动常驻)。"""
    while True:
        try:
            _panel_cache_tick()
        except Exception:
            pass
        time.sleep(PANEL_CACHE_INTERVAL)


def _ensure_panel_cache():
    global _panel_cache_thread
    if _panel_cache_thread is None:
        _panel_cache_thread = threading.Thread(target=_panel_cache_loop, daemon=True)
        _panel_cache_thread.start()


def _cached_ac():
    """Pure cached AC read; an empty cache is unknown, not a serial fallback."""
    if not getattr(st.engine.ac, '_connected', False):
        return None
    with _panel_cache_lock:
        hit = _panel_cache.get('ac')
    return hit[1] if hit else None


def _cached_pd():
    """Pure cached PD read; never clear or probe an active negotiation."""
    if not (hasattr(st.engine, 'pd') and st.engine.pd and getattr(st.engine.pd, 'connected', False)):
        return None
    with _panel_cache_lock:
        hit = _panel_cache.get('pd')
    return hit[1] if hit else None


def _cached_pwr():
    """读 pwr 缓存 (PWR_CACHE_INTERVAL 周期后台刷新): 非测试运行时面板数据源;
    测试运行中返回 None (由后台测量线程共享数据提供, 避免双读)。
    与 ac/pd 不同, 无缓存时不做同步直读兑底 (read_all 4-6s 不能放进请求路径),
    由调用方回退共享数据 pin。"""
    if not getattr(st.engine.pwr, '_connected', False):
        return None
    if st.test_running:
        return None
    with _panel_cache_lock:
        hit = _panel_cache.get('pwr')
    return hit[1] if hit else None


@bp.route('/api/measure/all')
def api_measure_all():
    """Pure cached/shared measurements; missing samples never initiate I/O."""
    _ensure_panel_cache()
    result = {}

    # 1) 共享数据: 后台测量循环最新结果 (功率计/万用表/负载), 零仪器通信
    try:
        latest = st.engine.get_latest_meas() if hasattr(st.engine, 'get_latest_meas') else None
    except Exception:
        latest = None
    if latest:
        result['load'] = {'ok': True,
                          'v': latest.get('vout'), 'i': latest.get('iout'), 'p': latest.get('pout')}
        result['dmm'] = {'ok': True, 'voltage': latest.get('vout')}
        # 功率计: 测试运行中读共享数据 (测量循环实时采集); 非测试运行时读
        # 面板缓存 (20s 周期后台刷新, 含完整 8 字段) — 缓存未就绪时回退共享
        # 数据 pin, 不直读仪器 (逐项查询 4-6s 会长时间占用 USB 全局锁, 拖慢
        # AC 等控制按钮)。
        if st.test_running:
            pwr_part = {'pin': latest.get('pin')}
            if latest.get('thd') is not None:
                pwr_part['thd'] = latest['thd']
            if latest.get('pf') is not None:
                pwr_part['pf'] = latest['pf']
        else:
            cached_pwr = _cached_pwr()
            pwr_part = cached_pwr if cached_pwr else {'pin': latest.get('pin')}
        result['pwr'] = {'ok': True, **pwr_part}
    else:
        result['load'] = {'ok': False, 'error': '尚无负载共享测量数据'}
        result['dmm'] = {'ok': False, 'error': '尚无万用表共享测量数据'}
        cached = _cached_pwr()
        result['pwr'] = ({'ok': True, **cached} if cached
                         else {'ok': False, 'error': '尚无功率计缓存测量数据'})

    # 2) ac/pd: 面板缓存 (后台线程刷新; 测试运行中暂停刷新, 返回最近已知值)
    ac_data = _cached_ac()
    result['ac'] = {'ok': True, **ac_data} if ac_data else {'ok': False, 'error': '尚无交流源缓存测量数据'}
    pd_data = _cached_pd()
    result['pd'] = {'ok': True, **pd_data} if pd_data else {'ok': False, 'error': '尚无 KM003C 缓存测量数据'}

    # 测试运行状态 (前端 refreshAll 读取, 与 /api/status.running 同源;
    # 500ms 轮询比 status 1s 更快感知测试启停)
    result['test_running'] = st.test_running
    services = get_services()
    manual = getattr(services, 'manual', None) or ManualInstrumentService(services.state)
    result['manual_operation'] = manual.snapshot()

    return jsonify(result)
