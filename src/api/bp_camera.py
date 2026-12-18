# -*- coding: utf-8 -*-
"""摄像头 Blueprint (外接 USB Camera, OpenCV 采集)
=================================================
提供外接摄像头的实时画面 MJPEG 流、状态查询与拍照。

路由:
  GET  /api/camera/stream       MJPEG 实时画面流
  GET  /api/camera/h264stream   H.264 流畅流 (fMP4 分片, 低带宽)
  GET  /api/camera/status       摄像头状态 (在线/分辨率)
  POST /api/camera/snapshot     拍照保存到 screenshots/camera/

架构 (与 bp_scope MJPEG 广播一致):
  单生产者: 后台线程按 CAMERA_INTERVAL 采集+JPEG压缩一次, 存共享最新帧
  多消费者: 每个 /api/camera/stream 连接轮询帧序号, 各自推送共享帧
  摄像头 (DirectShow) 独立于仪器传输 (主链路已 WinUSB 直调, 无全局锁), 无锁竞争。
  摄像头后端常驻 (修复57): 服务启动即打开摄像头并持续采集, 无论有无前端观看
  都保持在线 (无消费者时降频采集省 CPU); 前端只是后端的镜像, 不触发摄像头开关。
"""
import os, sys, time, threading
from fractions import Fraction
from flask import Blueprint, jsonify, Response, request

from src.services.runtime import state as st
from src.utils.logger import log as _log
from src.runtime_paths import data_path

bp = Blueprint('camera', __name__)

# 外置 USB Camera (VID_0C45) 在 DirectShow 枚举中的索引 (实机探测确认: 0 全黑, 1 为外置镜头)
_camera_device = os.environ.get('POWERTEST_CAMERA_DEVICE')
CAMERA_INDEX = (_camera_device if _camera_device else
                int(os.environ.get('POWERTEST_CAMERA_INDEX', '1' if sys.platform == 'win32' else '0')))
# 目标分辨率 1080p: UVC 摄像头需 MJPG 模式才能跑 1080p@30 (YUY2 下 1080p30
# 约 124MB/s 超 USB2.0 带宽), 摄像头不支持时会自动 fallback (实际值见 status)
CAMERA_WIDTH = 1920
CAMERA_HEIGHT = 1080
CAMERA_FPS = 30          # 请求摄像头输出帧率 (UVC MJPG 模式通常支持)
CAMERA_INTERVAL = 0.2   # 目标节拍 ~5fps: 监控画面足够, 避免 JPEG 压缩持续占 CPU
JPEG_QUALITY = 60

# 带宽档位 (MJPEG 流 + H.264 流共享, 由流请求 ?profile=low|hd 切换):
#   'hd'  = 1080p 原始分辨率 q60 ~0.2s 节拍 (实测 ~3-5Mbps, 仅局域网/高带宽场景)
#   'low' = 640x480 降采样 q50 ~0.5s 节拍 (实测 ~0.3Mbps, 外网内网穿透 3Mbps 上限场景)
# width/height=0 表示不缩放 (保持采集分辨率)。前端只做显示不传参, 默认 low 档传输
# (采集仍保持 1080p 高清, 档位只影响压缩前降采样); ?profile= 参数保留给调试/扩展。
_PROFILE_CFG = {
    'hd': {'width': 0, 'height': 0, 'quality': JPEG_QUALITY, 'interval': CAMERA_INTERVAL},
    'low': {'width': 640, 'height': 480, 'quality': 50, 'interval': 0.5},
}
_stream_profile = 'low'  # 默认流畅档: 采集 1080p 高清, 传输降采样低带宽 (修复48/49)

# H.264 流畅流参数 (外网低带宽场景, HTTP chunked 流 + MSE 播放, 与 MJPEG 共享采集)
# 依赖 PyAV (av): 进程内 libx264 编码, 输出 fMP4 分片 (PoC 验证: init/fragment 即时输出,
# 无 ffmpeg 子进程管道缓冲问题; ffmpeg 子进程方案实测 stdout 32KB 缓冲不可用)
H264_GOP = 10          # 关键帧间隔 (帧), 5fps 下每 2s 一个关键帧 → 每个 fragment 独立可解码
H264_CRF = 28          # libx264 质量 (越大带宽越小, 1080p 下实测 ~0.6-1.5Mbps)
H264_PRESET = 'veryfast'   # 编码速度档位 (CPU 占用与压缩率折中)
H264_FRAG_KEEP = 3     # 广播保留的 fragment 数 (新连接从最近关键帧接入)
H264_FPS = 5           # 编码时间基准 (与 CAMERA_INTERVAL 节拍一致)

# 安全#4: 视频流并发连接上限 (MJPEG/H.264 各计; 超限 503, 防占满 waitress 线程)
_MAX_STREAM_CONNS = 8

# 实际采集分辨率 (摄像头可能 fallback; 首帧采集后记录, status 返回真实值)
_actual_width = 0
_actual_height = 0

# ── MJPEG 流广播机制 (模块级, 仿 bp_scope) ──
_stream_lock = threading.Lock()
_producer_thread = None              # type: threading.Thread | None
_producer_stop = threading.Event()
_active_conns = 0                    # 活跃流连接数 (MJPEG 直连)
_sse_viewers = 0                     # SSE 帧通道订阅数 (修复61: 共享前端架构, 帧并入 SSE)
_broadcast_frame = None              # bytes: 最新 JPEG 帧
_broadcast_mime = 'image/jpeg'
_broadcast_seq = 0                   # int: 帧序号, 消费者据此判断新帧
_capture_ok = False                  # bool: 摄像头当前是否可用 (最近一次采集成功)
_flip_enabled = True                 # bool: 上下翻转 180° (摄像头安装方向修正, 全局生效; 默认翻转: 2026-08 用户确认安装方向需 180°, 前端按钮可随时切换)

# ── H.264 流状态 (与 MJPEG 广播并行, 仅在有 H.264 消费者时编码) ──
# 传输: HTTP chunked 流 (与 MJPEG 同架构, 每连接生成器轮询 fragment 序号)。
# 注: 不使用 WebSocket — waitress WSGI 不支持升级 (flask-sock 在 waitress 下报
# 'Cannot obtain socket from WSGI environment'), 故用普通 HTTP 流 + 前端 fetch 解析。
_h264_lock = threading.Lock()
_h264_active_conns = 0           # int: 活跃 H.264 流连接数 (0 时编码器关闭)
_h264_encoder = None             # dict: {'container','stream','writer','pending','init_segment'}
_h264_fragments = []             # list[bytes]: 最近 fragment (每个从关键帧开始)
_h264_seq = 0                    # int: fragment 序号 (消费者据此轮询新帧)
_h264_codecs = 'avc1.64001e'     # str: MSE codecs 参数 (默认 High@3.0, 编码器首帧后更新实际值)
_h264_ready = False              # bool: 编码器可用 (av 导入成功)
try:
    import av as _av
    _h264_ready = True
except Exception:
    _av = None
    _h264_ready = False


def _ensure_producer():
    """确保生产者线程已启动 (懒启动, 常驻直到进程退出)"""
    global _producer_thread
    if _producer_thread is None:
        _producer_stop.clear()
        _producer_thread = threading.Thread(target=_camera_producer_loop, daemon=True)
        _producer_thread.start()


def _camera_producer_loop():
    """后台采集生产者 (常驻 daemon 线程, 进程内单例)

    摄像头由后端全生命周期管理 (修复57): 服务启动即打开并持续采集,
    有消费者按档位节拍, 无消费者降频 (1.0s) 保持帧缓存新鲜, 不释放句柄;
    摄像头异常自动重开 (1s 退避), 插入/恢复后自动回到在线。
    单帧失败不退出, 下轮重试。
    """
    global _broadcast_frame, _broadcast_mime, _broadcast_seq, _capture_ok
    cap = None
    while not _producer_stop.is_set():
        with _stream_lock:
            # 任一类型消费者在场即按档位节拍采集 (MJPEG 或 H.264, 共享同一帧)
            has_conns = _active_conns > 0 or _h264_active_conns > 0 or _sse_viewers > 0
        # 摄像头常驻: 句柄保持打开 (打开失败持续退避重试, 恢复后自动在线)
        if cap is None:
            try:
                import cv2
                backend = cv2.CAP_DSHOW if sys.platform == 'win32' else cv2.CAP_V4L2
                cap = cv2.VideoCapture(CAMERA_INDEX, backend)
                if not cap.isOpened():
                    try:
                        cap.release()
                    except Exception:
                        pass
                    cap = None
                    _capture_ok = False
                    time.sleep(1.0)  # 打开失败退避
                    continue
                # UVC 参数请求: MJPG 模式 + 1080p@30 (不支持则静默 fallback)
                try:
                    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
                    cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
                except Exception:
                    pass
            except Exception:
                cap = None
                _capture_ok = False
                time.sleep(1.0)
                continue
        try:
            with _stream_lock:
                profile = _stream_profile
            cfg = _PROFILE_CFG.get(profile, _PROFILE_CFG['hd'])
            t0 = time.time()
            ok, frame = cap.read()
            if ok:
                if _flip_enabled:
                    frame = cv2.rotate(frame, cv2.ROTATE_180)
                # 首帧记录实际分辨率 (摄像头 fallback 后可能不是目标值)
                global _actual_width, _actual_height
                h, w = frame.shape[:2]
                if _actual_width != w or _actual_height != h:
                    _actual_width, _actual_height = w, h
                    _log('camera actual resolution: %dx%d' % (w, h))
                # 低带宽档: 降采样后再压缩 (采集保持原始分辨率, 档位切换无需重开摄像头)
                if cfg['width'] and w != cfg['width']:
                    frame = cv2.resize(frame, (cfg['width'], cfg['height']))
                ok_jpg, buf = cv2.imencode(
                    '.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, cfg['quality']])
                if ok_jpg:
                    with _stream_lock:
                        _broadcast_frame = buf.tobytes()
                        _broadcast_mime = 'image/jpeg'
                        _broadcast_seq += 1
                    _capture_ok = True
                # H.264 流畅流: 仅在有消费者时编码 (共享同一帧, 不额外采集)
                if _h264_active_conns:
                    _h264_feed(frame)
        except Exception:
            _capture_ok = False
        # 耗时自适应节拍: 采集+压缩快则按间隔补足, 慢则自然降帧
        # (固定 sleep(interval) 会与采集耗时叠加, 640x480 时实测被拖到 ~1.9fps)
        # 无消费者时降频 1.0s: 摄像头常驻在线但 JPEG 压缩 CPU 占用可控 (修复57)
        interval = cfg['interval'] if has_conns else 1.0
        remaining = interval - (time.time() - t0)
        if remaining > 0:
            _producer_stop.wait(remaining)
    if cap is not None:
        cap.release()
    _capture_ok = False
    _close_h264_encoder()


def stop_producer():
    """Stop capture and let the owning thread release camera/encoder handles."""
    _producer_stop.set()
    if _producer_thread and _producer_thread is not threading.current_thread():
        _producer_thread.join(timeout=3)


# ── H.264 编码器 (PyAV 进程内 libx264, 无子进程管道) ──

class _FragWriter:
    """内存 writer: PyAV muxer 输出写入内存缓冲, 每帧 mux 后取出新增字节。

    mp4 muxer 在 open 时写 ftyp, 首个 packet mux 时写 moov (empty_moov),
    之后每遇到关键帧写出一个 moof+mdat fragment —— 全部即时可见 (PoC 验证)。
    """

    def __init__(self):
        self._buf = bytearray()
        self._pos = 0

    def write(self, b):
        self._buf.extend(b)
        return len(b)

    def seek(self, offset, whence=0):
        if whence == 0:
            self._pos = offset
        elif whence == 1:
            self._pos += offset
        elif whence == 2:
            self._pos = len(self._buf) + offset
        return self._pos

    def tell(self):
        return self._pos

    def flush(self):
        pass

    def drain(self):
        """取出并清空全部缓冲 (调用方用 pending 保留不完整 box 尾部)"""
        new = bytes(self._buf)
        self._buf.clear()
        return new



def _parse_fmp4_boxes(data):
    """按 MP4 box 边界切分字节流。

    返回 (init_bytes, fragment_list, rest):
      - init_bytes: ftyp+moov 连接初始化段 (空串表示尚未完整)
      - fragment_list: 每个元素为一个完整 fragment (moof+mdat, 从关键帧开始)
      - rest: 尾部不完整 box 字节 (保留到下次解析)
    """
    boxes = []
    pos = 0
    while pos + 8 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], 'big')
        btype = data[pos + 4:pos + 8]
        if size == 1:  # 64-bit size
            if pos + 16 > len(data):
                break
            size = int.from_bytes(data[pos + 8:pos + 16], 'big')
        if size < 8 or pos + size > len(data):
            break  # 不完整 box
        boxes.append((btype, data[pos:pos + size]))
        pos += size
    rest = data[pos:]
    init = b''.join(b for t, b in boxes if t in (b'ftyp', b'moov'))
    frags = []
    i = 0
    while i < len(boxes):
        if boxes[i][0] == b'moof':
            frag = boxes[i][1]
            j = i + 1
            has_mdat = False
            while j < len(boxes) and boxes[j][0] not in (b'moof', b'mfra'):
                frag += boxes[j][1]
                has_mdat = has_mdat or boxes[j][0] == b'mdat'
                j += 1
            if has_mdat:
                frags.append(frag)
            else:
                rest = frag + rest  # moof 悬空 (mdat 未到): 保留给下次
            i = j
        else:
            i += 1
    return init, frags, rest


def _codecs_string(stream):
    """从编码器上下文构造 MSE 需要的 codecs 字符串 (avc1.PPCCLL)。"""
    try:
        prof = (stream.codec_context.profile or '').lower()
        lvl = int(stream.codec_context.level or 0)
    except Exception:
        prof, lvl = 'high', 30
    pp = {'baseline': '42', 'main': '4d', 'high': '64'}.get(prof, '64')
    return 'avc1.%s00%02x' % (pp, lvl & 0xFF)  # avc1.PPCCLL (constraint 固定 00)


def _ensure_h264_encoder(frame):
    """懒创建 H.264 编码器 (有消费者时由生产者线程调用); 失败返回 None 并自动重试

    编码尺寸取实际帧 shape (档位切换后 frame 尺寸变化, 由 _h264_feed 检测后
    先关闭再重建, 因此此处总是以最新帧尺寸创建)。
    """
    global _h264_encoder
    if not _h264_ready:
        return None
    if _h264_encoder is not None:
        return _h264_encoder
    try:
        h, w = frame.shape[:2]
        writer = _FragWriter()
        container = _av.open(writer, mode='w', format='mp4',
                             options={'movflags': 'frag_keyframe+empty_moov+default_base_moof'})
        stream = container.add_stream('h264', rate=Fraction(H264_FPS, 1))
        cc = stream.codec_context
        cc.width = w
        cc.height = h
        cc.pix_fmt = 'yuv420p'
        cc.gop_size = H264_GOP
        cc.max_b_frames = 0
        cc.options = {
            'preset': H264_PRESET,
            'tune': 'zerolatency',
            'crf': str(H264_CRF),
            'sc_threshold': '0',  # 关闭场景切换关键帧, 保证固定 GOP → 每 fragment 独立可解码
        }
        _h264_encoder = {
            'container': container,
            'stream': stream,
            'writer': writer,
            'pending': b'',
            'init_segment': b'',
            'codecs': 'avc1.64001e',  # 默认 High@3.0, 首帧后按实际 profile 更新
        }
        _log('camera h264 encoder created (%dx%d gop=%d crf=%d)' % (
            cc.width, cc.height, H264_GOP, H264_CRF))
    except Exception as e:
        _log('camera h264 encoder create 失败: %s' % e)
        _h264_encoder = None
    return _h264_encoder


def _close_h264_encoder():
    """关闭编码器 (无 H.264 消费者时调用, 释放资源)"""
    global _h264_encoder
    enc = _h264_encoder
    _h264_encoder = None
    if enc is None:
        return
    try:
        for packet in enc['stream'].encode(None):
            enc['container'].mux(packet)
        enc['container'].close()
    except Exception:
        pass
    _log('camera h264 encoder closed')


def _h264_feed(frame):
    """生产者线程: 编码一帧并发布新 fragment (失败自动重建编码器)"""
    global _h264_encoder, _h264_fragments, _h264_seq, _h264_codecs
    enc = _ensure_h264_encoder(frame)
    if enc is None:
        return
    try:
        # 档位切换后 frame 尺寸变化 (libx264 编码尺寸固定) → 重建编码器
        cc = enc['stream'].codec_context
        if cc.width != frame.shape[1] or cc.height != frame.shape[0]:
            _close_h264_encoder()
            enc = _ensure_h264_encoder(frame)
            if enc is None:
                return
        avf = _av.VideoFrame.from_ndarray(frame, format='bgr24')
        for packet in enc['stream'].encode(avf):
            enc['container'].mux(packet)
        new = enc['writer'].drain()
        if not new:
            return
        data = enc['pending'] + new
        init, frags, rest = _parse_fmp4_boxes(data)
        enc['pending'] = rest
        if init and not enc['init_segment']:
            enc['init_segment'] = init
            enc['codecs'] = _codecs_string(enc['stream'])
            _h264_codecs = enc['codecs']
        if frags:
            with _h264_lock:
                for frag in frags:
                    _h264_fragments.append(frag)
                    if len(_h264_fragments) > H264_FRAG_KEEP:
                        _h264_fragments.pop(0)
                _h264_seq += len(frags)
    except Exception as e:
        _log('camera h264 feed 异常: %s (重建编码器)' % e)
        _close_h264_encoder()


@bp.route('/api/camera/h264stream')
def api_camera_h264stream():
    """H.264 流畅流: HTTP chunked 二进制流 (fMP4 init + fragment)

    传输: 与 MJPEG 同架构 (waitress WSGI 不支持 WebSocket 升级,
    故不用 flask-sock, 改普通 HTTP 流 + 前端 fetch 解析)。
    时序: 首段 init segment (ftyp+moov), 之后每个 GOP 一个 fragment (关键帧开头)。
    新连接可随时接入: 先等 init 就绪, 再补发最近 fragments 从关键帧开始解码。
    断开: 生成器 GeneratorExit/BrokenPipe → finally 递减计数, 0 时关闭编码器。
    Query: ?profile=low|hd 已废弃 (修复52 固定 low, hd 请求被忽略并记日志)。
    """
    global _h264_active_conns
    _apply_stream_profile()

    # 安全#4: 并发连接上限 — 局域网内无限连接会占满 waitress 线程使整个系统卡死
    with _h264_lock:
        if _h264_active_conns >= _MAX_STREAM_CONNS:
            return jsonify({'ok': False, 'error': '视频流连接数已达上限 (%d)' % _MAX_STREAM_CONNS}), 503
        _h264_active_conns += 1
        _ensure_producer()

    def generate():
        try:
            # 等 init 就绪 (编码器创建+首帧编码后即出, ≤6s 兜底)
            deadline = time.time() + 6.0
            init = b''
            while time.time() < deadline and not _producer_stop.is_set():
                with _h264_lock:
                    enc = _h264_encoder
                    init = enc['init_segment'] if enc else b''
                if init:
                    break
                time.sleep(0.05)
            if not init:
                return
            with _h264_lock:
                frags = list(_h264_fragments)
                last_seq = _h264_seq
            yield init
            for f in frags:
                yield f
            # 0.1s 轮询新 fragment (与 MJPEG 消费者同模式; 慢消费者只丢自己的帧)
            while not _producer_stop.wait(0.1):
                with _h264_lock:
                    seq = _h264_seq
                    # 尾部取新 fragment; 消费滞后超保留数时从最近关键帧全量补发
                    skip = max(0, len(_h264_fragments) - (seq - last_seq))
                    new_frags = _h264_fragments[skip:]
                    last_seq = seq
                for f in new_frags:
                    yield f
        except GeneratorExit:
            return
        except (BrokenPipeError, ConnectionError, ConnectionResetError):
            return
        except Exception:
            return
        finally:
            with _h264_lock:
                global _h264_active_conns
                if _h264_active_conns > 0:
                    _h264_active_conns -= 1
                if _h264_active_conns == 0:
                    _close_h264_encoder()

    return Response(generate(), mimetype='video/mp4',
                    headers={'Cache-Control': 'no-cache',
                             'X-Accel-Buffering': 'no'})


def _apply_stream_profile():
    """传输带宽档位: 固定 low (流畅档) (修复52)

    修复49 起前端只做显示、带宽由后端统一管理, 用户确认"采集高清、传输流畅";
    ?profile=hd 曾是调试入口, 但档位是全局共享 (广播帧), 任何客户端切 hd 会
    让所有消费者 (含外网) 变 1080p q60 ~4.9Mbps, 瞬间吃满内网穿透 3Mbps 上限,
    导致拥塞/延迟飙升/断线 (实测 2026-08 外网 4s 延迟根因之一)。
    故忽略参数固定 low; 记录尝试来源便于追溯。
    """
    global _stream_profile
    profile = request.args.get('profile', '')
    if profile and profile != 'low':
        _log('camera profile=%s 请求被忽略 (固定流畅档, 来源 %s)' % (
            profile, request.remote_addr or '?'))
    if _stream_profile != 'low':
        with _stream_lock:
            _stream_profile = 'low'


@bp.route('/api/camera/status', methods=['GET'])
def api_camera_status():
    """摄像头状态: 在线/分辨率/索引/档位"""
    return jsonify({
        'ok': True,
        'available': _capture_ok,
        'index': CAMERA_INDEX,
        'width': _actual_width or CAMERA_WIDTH,
        'height': _actual_height or CAMERA_HEIGHT,
        'flip': _flip_enabled,
        'h264': _h264_ready,
        'h264_codecs': _h264_codecs,
        'profile': _stream_profile,
    })


@bp.route('/api/camera/snapshot', methods=['POST'])
def api_camera_snapshot():
    """拍照: 保存最新共享帧到 screenshots/camera/ 目录"""
    with _stream_lock:
        frame = _broadcast_frame
    if not frame:
        return jsonify({'ok': False, 'error': '摄像头无画面'}), 500
    shot_dir = data_path('screenshots', 'camera', legacy=os.path.join(st._BASE, 'screenshots', 'camera'))
    try:
        os.makedirs(shot_dir, exist_ok=True)
        fn = 'camera_%s.jpg' % time.strftime('%Y%m%d_%H%M%S')
        path = os.path.join(shot_dir, fn)
        with open(path, 'wb') as f:
            f.write(frame)
        return jsonify({'ok': True, 'path': os.path.join('screenshots', 'camera', fn)})
    except Exception as e:
        _log("camera snapshot 异常: %s" % e)
        return jsonify({'ok': False, 'error': str(e)}), 500


@bp.route('/api/camera/flip', methods=['POST'])
def api_camera_flip():
    """设置上下翻转: body {"flip": true|false}

    广播模式下翻转是全局状态 (所有连接共享同一生产者输出), 不能按连接独立。
    下一帧采集即生效, 不影响已连接的 MJPEG 流。
    """
    global _flip_enabled
    body = request.get_json(silent=True) or {}
    if 'flip' not in body:
        return jsonify({'ok': False, 'error': '缺少 flip 参数'}), 400
    _flip_enabled = body.get('flip') is True  # 修复93: 字符串 "false" 不再反转
    _log('camera flip -> %s' % _flip_enabled)
    return jsonify({'ok': True, 'flip': _flip_enabled})


@bp.route('/api/camera/stream')
def api_camera_stream():
    """MJPEG 流: multipart/x-mixed-replace 持续推送摄像头帧

    广播模式: 所有连接共享同一生产者线程的最新帧, 多用户可同时观看。
    慢消费者只丢自己的帧, 不影响生产者和其他连接。
    Query: ?profile=low|hd 已废弃 (修复52 固定 low, hd 请求被忽略并记日志)。
    """
    global _active_conns
    _apply_stream_profile()

    my_event = threading.Event()
    # 安全#4: 并发连接上限 — 局域网内无限连接会占满 waitress 线程使整个系统卡死
    with _stream_lock:
        if _active_conns >= _MAX_STREAM_CONNS:
            return jsonify({'ok': False, 'error': '视频流连接数已达上限 (%d)' % _MAX_STREAM_CONNS}), 503
        _active_conns += 1
        _ensure_producer()

    boundary = b'cameraframe'

    def generate():
        last_seq = 0
        try:
            while not _producer_stop.is_set():
                # 0.1s 轮询新帧: 生产者 ~4.5fps (YUY2 1080p read ~220ms),
                # 0.5s 轮询采样上限仅 2fps, 会丢帧 (实测客户端只有 ~1.3-1.9fps)
                my_event.wait(0.1)
                if my_event.is_set():
                    break
                with _stream_lock:
                    frame = _broadcast_frame
                    seq = _broadcast_seq
                    mime = _broadcast_mime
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
            with _stream_lock:
                global _active_conns
                if _active_conns > 0:
                    _active_conns -= 1

    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=cameraframe')
