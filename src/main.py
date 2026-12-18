"""电源效率测试工具 - Web 后端 (Flask)
提供 REST API + SSE 实时推送，前端为单文件 HTML

共享状态/回调/辅助函数已抽离到 src.core.app_state, 路由按职责拆分到各 Blueprint。
"""

import sys, os, time, webbrowser, threading, atexit, signal
import traceback
import datetime

# windowed 打包模式 (console=False) 下 sys.stdout/stderr 为 None, Flask/click 写 banner 会抛
# OSError [Errno 22], 导致 Flask 后台线程崩溃。重定向到丢弃缓冲, 仅在打包且不可写时生效。
if getattr(sys, 'frozen', False):
    class _NullStream:
        def write(self, *a, **k): return 0
        def flush(self, *a, **k): pass
        def isatty(self): return False
        def fileno(self): raise OSError("no fileno")
    if not hasattr(sys.stdout, 'write') or sys.stdout is None:
        sys.stdout = _NullStream()
    if not hasattr(sys.stderr, 'write') or sys.stderr is None:
        sys.stderr = _NullStream()

from src.utils.logger import log as _log
from src.runtime_paths import state_path, log_path, ensure_parent, env_enabled

# ==================== 崩溃日志 ====================
_CRASH_LOG_DIR = log_path(legacy=os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'outputs', 'logs'))
_crash_log_lock = threading.Lock()
_fh_file = None  # faulthandler 输出文件对象 (进程生命周期内保持打开)

def _crash_log(msg, tb_str=''):
    """写入崩溃日志到 outputs/logs/crash.log (线程安全, 自动轮转)"""
    try:
        os.makedirs(_CRASH_LOG_DIR, exist_ok=True)
        log_path = os.path.join(_CRASH_LOG_DIR, 'crash.log')
        ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        entry = '[%s] PID=%d %s\n%s\n' % (ts, os.getpid(), msg, tb_str)
        with _crash_log_lock:
            # 轮转: 超过2MB时保留旧日志
            try:
                if os.path.exists(log_path) and os.path.getsize(log_path) > 2 * 1024 * 1024:
                    old_path = log_path + '.old'
                    if os.path.exists(old_path):
                        os.remove(old_path)
                    os.rename(log_path, old_path)
            except Exception:
                pass
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(entry)
    except Exception:
        pass


def _install_crash_hooks():
    """安装全局异常钩子: 捕获主线程和子线程的未处理异常"""
    # 1) 主线程未捕获异常
    _orig_excepthook = sys.excepthook
    def _global_excepthook(exc_type, exc_value, exc_tb):
        tb_str = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
        _crash_log('UNCAUGHT EXCEPTION (main thread): %s: %s' % (exc_type.__name__, exc_value), tb_str)
        _log('[CRASH] UNCAUGHT: %s: %s' % (exc_type.__name__, exc_value))
        # 调用原始 hook (输出到 stderr)
        _orig_excepthook(exc_type, exc_value, exc_tb)
    sys.excepthook = _global_excepthook

    # 2) 子线程未捕获异常 (Python 3.8+)
    _orig_thread_excepthook = getattr(threading, 'excepthook', None)
    def _thread_excepthook(args):
        tb_str = ''.join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        _crash_log('UNCAUGHT EXCEPTION (thread: %s): %s: %s' % (
            args.thread.name if args.thread else '?',
            args.exc_type.__name__, args.exc_value), tb_str)
        _log('[CRASH] THREAD %s: %s: %s' % (
            args.thread.name if args.thread else '?',
            args.exc_type.__name__, args.exc_value))
        if _orig_thread_excepthook:
            _orig_thread_excepthook(args)
    threading.excepthook = _thread_excepthook

    # 3) faulthandler: 捕获原生致命错误(段错误/访问违规/abort/总线错误)的 C 级全线程堆栈。
    # 这是“无 Python traceback、进程静默消失”最关键的抓手 —— excepthook/atexit/signal
    # 都无法捕获 C 扩展(libusb/pyusb/pyserial/socket 等)的原生崩溃, 只有 faulthandler 能。
    try:
        import faulthandler
        os.makedirs(_CRASH_LOG_DIR, exist_ok=True)
        global _fh_file
        _fh_file = open(os.path.join(_CRASH_LOG_DIR, 'faulthandler.log'),
                        'a', buffering=1, encoding='utf-8', errors='replace')
        _fh_file.write('\n===== [%s] PID=%d faulthandler enabled =====\n' % (
            datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), os.getpid()))
        _fh_file.flush()
        # all_threads=True: 崩溃时转储所有线程, 可看出是否后台健康检查/测量线程的 USB/串口调用崩溃
        faulthandler.enable(file=_fh_file, all_threads=True)
        _log('[CRASH] faulthandler enabled -> outputs/logs/faulthandler.log')
    except Exception as _fe:
        _crash_log('faulthandler 启用失败: %s' % _fe)


_install_crash_hooks()

_T0 = time.time()
_TIMING = []
def _timing(label):
    _TIMING.append((label, round(time.time() - _T0, 3)))
_timing('imports_start')

_timing('flask_imported')

def run_webengine_browser(url, title="电源效率测试工具 v3.0"):
    from src.desktop.browser import run_webengine_browser as open_browser
    return open_browser(url, title, runtime=sys.modules[__name__])

if getattr(sys, 'frozen', False):
    _BASE = sys._MEIPASS
    if not os.path.exists(os.path.join(_BASE, 'templates')):
        _internal_dir = os.path.join(_BASE, '_internal')
        if os.path.isdir(_internal_dir):
            _BASE = _internal_dir
    _RES_DIR = _BASE
else:
    _BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _RES_DIR = os.path.join(_BASE, 'src', 'report')
sys.path.insert(0, _BASE)
_timing('path_setup')

from src.core import app_state as st
_timing('app_state_imported')

from src.api import bp_scope as _scope_mod
from src.api import bp_camera as _cam_mod

_timing('blueprints_imported')

from src.web.factory import create_app
app = create_app(runtime=sys.modules[__name__])
# Public compatibility aliases delegate to the canonical web adapters.
globals().update(app.extensions["powertest.routes"])
_frame_viewer_sweeper = app.extensions['powertest.routes']['_frame_viewer_sweeper']
sock = app.extensions.get("powertest.sock")
_external_url = os.environ.get('POWERTEST_EXTERNAL_URL', '').rstrip('/')
_timing('blueprints_registered')

# ==================== WebSocket 实时推送 ====================










_request_count = 0
_request_count_lock = threading.Lock()

# ---- 慢请求环形记录 (修复59 监测: 局域网前端偶发无响应排查) ----
_SLOW_MAX = 50
_slow_requests = []
_slow_lock = threading.Lock()




# ==================== gzip 压缩 (外网/内网穿透低带宽优化) ====================
_GZIP_MIN_SIZE = 500   # 小于该字节数的响应压缩收益为负
_GZIP_LEVEL = 6


def _gzip_if_supported(response):
    from src.web.response import compress
    return compress(response, _GZIP_MIN_SIZE, _GZIP_LEVEL)


def _deployment_auth_token():
    from src.web.auth import deployment_token
    return deployment_token(st)


from src.web.auth import equal as _auth_equal  # noqa: F401 - compatibility export






_start_time = time.time()
_waitress_shutdown = None
# waitress server 实例容器 (server 模式由 main() 赋值, 诊断端点读取)
_waitress_server_ref = [None]



# ==================== HTML 前端 ====================
_VUE_DIST = os.path.join(app.template_folder, 'dist')

# 修复166续71 (#5): 门禁豁免路径 — /api/stop 是"断电"安全方向, 任何持 cookie 与否都必须可达
_AUTH_EXEMPT_PATHS = frozenset(('/api/stop',))









# ==================== 版本信息 ====================








# ==================== 操作日志查看 (免 token 同源访问, 替代调试服务 8001 的日志端点) ====================


# ==================== 状态 / 设备控制 ====================


# ==================== SSE 实时推送 ====================
# 多客户端连接治理 (修复61): 摄像头/示波器 MJPEG 帧并入 SSE 通道推送
# (camera_frame / scope_frame 事件, base64), 每页面长连接从 3 降为 1,
# 避免 Chrome 同站点 6 TCP 连接上限被多标签页流占满导致整站无响应。
_SSE_FRAME_POLL = 0.1      # 帧轮询间隔 (秒): 兼顾帧延迟与空转唤醒开销
_SSE_FRAME_KEEPALIVE = 1.5 # 空闲 keepalive 间隔 (秒)

# ── 帧订阅租约 (修复61): 前端组件订阅/取消帧时上报, 据此启停截图/采集生产者 ──
# 租约 90s 过期 (前端每 30s 续约), 页面刷新/崩溃自动失效, 不会因 on=false 丢失
# 而永久占用生产者 (scope 截图占 USB 锁 ~1.1s, 无人观看时必须回到空转)。
_frame_viewers = {}        # viewer_id -> {'ts': float, 'streams': set}
_frame_viewers_lock = threading.Lock()
_FRAME_LEASE_TTL = 90.0
_FRAME_SWEEP_INTERVAL = 30.0
_frame_last_sweep = 0.0








# SSE 长连接上限: 每个连接占用一个 waitress 线程, 无上限时连接泄漏会占满线程池
# 导致整站挂起 (修复62: 接管 POST 全站停滞根因之一); 超限拒绝新连接保底
_SSE_MAX_CLIENTS = 24




# 帧租约守护清理线程: 前端全部关闭后仍能回收过期租约, 生产者回到空转
_shutdown_event = threading.Event()
_runtime_started = False
_runtime_owner_pid = None
_auto_connect_thread = None
_background_threads = []
_cleanup_done = threading.Event()



_frame_sweeper_thread = None


# ==================== 诊断监测端点 (修复59: 局域网前端偶发无响应排查) ====================


# ==================== 启动入口 ====================
def _get_lan_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


def _make_plug_scheduler(state, services):
    """Compose the opt-in schedule without connecting any device.

    Manual reservations include assistant instrument tools and diagnostic
    exports until their cleanup finishes. Background readers are excluded
    from the ten-minute idle clock; the atomic reader lease still prevents
    relay operations from overlapping a reader or a newly admitted task.
    """
    from src.core.plug_scheduler import PlugScheduler

    manual = services.manual
    read_only_operations = frozenset((
        '/api/ac/measure', '/api/load/measure', '/api/dmm/measure',
        '/api/temp/read', '/api/pwr/measure',
        'status',  # KM003C GET /api/pd/status uses this reservation name.
    ))
    last_manual_activity = [None]

    def busy():
        with manual._lock():
            engine = state.engine
            thread = getattr(engine, '_thread', None)
            operation = engine._manual_operation
            return bool(getattr(engine, '_task_active', False)
                        or (thread is not None and thread.is_alive())
                        or (operation.get('active')
                            and operation.get('operation') not in read_only_operations)
                        or state.check_test_busy())

    def activity_revision():
        # A short task/manual operation may start and finish between 30-second
        # ticks. Its unique ID still invalidates an earlier idle observation.
        with manual._lock():
            engine = state.engine
            operation = engine._manual_operation
            if operation.get('id') and operation.get('operation') not in read_only_operations:
                last_manual_activity[0] = operation['id']
            else:
                # Dashboard measurements also use manual reservations. Skip
                # those polling IDs without losing a real action that finished
                # between ticks and was then replaced by another cached read.
                for item in reversed(engine._manual_operation_history.values()):
                    if item.get('operation') not in read_only_operations:
                        last_manual_activity[0] = item['id']
                        break
            return (getattr(getattr(engine, '_task', None), 'id', None),
                    last_manual_activity[0])

    def should_yield():
        # Explicit connection commands wait for current readers. Let their
        # admission cancel a long background MQTT wait instead of timing out.
        with manual._lock():
            return state.engine._manual_reader_waiter is not None

    return PlugScheduler(
        state.engine.plug, is_busy=busy,
        disabled=lambda: bool(state._saved_config.get('plug_schedule_disabled')),
        log=_log, operation_lease=manual.reader_lease,
        activity_revision=activity_revision, should_yield=should_yield,
        publish_lock=manual._lock())


def main():
    _timing('main_start')
    _crash_log('SERVER STARTING')
    instance_owner_pid = [None]

    def _kill_old_instances():
        """Compatibility name: reject another lease owner without signalling a PID."""
        if instance_owner_pid[0] == os.getpid():
            return
        _server_instance_guard()
        instance_owner_pid[0] = os.getpid()
    def _pid_alive(pid):
        # Windows 禁用 os.kill(pid,0) 探活: 那会 TerminateProcess 杀掉目标!
        if sys.platform != 'win32':
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False
        try:
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                ctypes.windll.kernel32.CloseHandle(h)
                return True
            return False
        except Exception:
            return True  # 探测失败按活着处理 (保守: 宁可拒启也不双实例)

    def _server_instance_guard():
        """Acquire the serving process's OS lease; PID is display metadata only."""
        from src.runtime_instance import acquire_instance, InstanceAlreadyRunning
        pid_file = ensure_parent(state_path('_app.pid', legacy=os.path.join(_BASE, '_app.pid')))
        lock_file = ensure_parent(state_path('_app.lock', legacy=os.path.join(_BASE, '_app.lock')))
        my_pid = os.getpid()
        try:
            lease = acquire_instance(lock_file)
        except InstanceAlreadyRunning:
            print('  ❌ 已有服务实例持有运行锁，拒绝启动第二实例 (串口互斥)。')
            print('     需要重启请先结束该进程; PID 信息位于 %s' % pid_file)
            sys.exit(2)
        try:
            with open(pid_file, 'w') as f:
                f.write(str(my_pid))
        except OSError as exc:
            lease.release()
            raise RuntimeError('Cannot write PowerTest PID file: %s' % pid_file) from exc

    def _port_precheck(host, p):
        """端口预检 (修复166续43): 被占→明确报错退出, 不再等 waitress 抛 OSError。
        探测后立即释放, 与真实 bind 间有毫秒级竞态 — 互斥权威在 OS 运行租约, 此处仅友好拦截。"""
        import socket as _sk
        address = _sk.getaddrinfo(host, p, type=_sk.SOCK_STREAM, flags=_sk.AI_PASSIVE)[0]
        s = _sk.socket(address[0], address[1], address[2])
        try:
            if os.name != 'nt':
                # Match the serving socket on Unix: recently closed clients may
                # leave TIME_WAIT entries, which are not another live server.
                # SO_REUSEADDR still rejects an existing listening socket.
                s.setsockopt(_sk.SOL_SOCKET, _sk.SO_REUSEADDR, 1)
            s.bind(address[4])
        except OSError:
            print('  ❌ 端口 %d 已被占用 (旧实例或其他进程), 拒绝启动。'
                  '用 netstat -ano 定位, 或 --port 指定其他端口' % p)
            sys.exit(2)
        finally:
            s.close()

    import argparse
    parser = argparse.ArgumentParser(description='电源效率测试工具 Web 版')
    SERVER_PORT = int(os.environ.get('POWERTEST_PORT', '8080'))
    parser.add_argument('--port', type=int, default=SERVER_PORT,
                        help='HTTP 端口 (默认: %d)' % SERVER_PORT, dest='port')
    parser.add_argument('--no-browser', action='store_true', help='不自动打开浏览器')
    parser.add_argument('--browser', action='store_true', help='使用系统浏览器而非内嵌 WebEngine')
    parser.add_argument('--server', action='store_true',
                        help='服务器模式: 绑定 0.0.0.0, 局域网内可通过IP访问')
    parser.add_argument('--host', default=os.environ.get('POWERTEST_HOST'),
                        help='HTTP 监听地址 (或 POWERTEST_HOST)')
    parser.add_argument('--no-auto-connect', action='store_true',
                        help='启动时不自动连接仪器或打开摄像头（插座定时策略由独立环境开关控制）')
    args = parser.parse_args()
    args.port_specified = '--port' in sys.argv
    port = args.port
    if not 1 <= port <= 65535:
        parser.error('port must be between 1 and 65535')
    auto_connect = not args.no_auto_connect and env_enabled('POWERTEST_AUTO_CONNECT', False)
    plug_schedule = env_enabled('POWERTEST_PLUG_SCHEDULE', False)

    if args.server:
        args.no_browser = True

    st.headless_server_mode = getattr(args, 'server', False)

    # 修复166续71 (#5): server 模式启动即预热访问 token (首次生成落盘
    # .server_auth_token, gitignored; 重启复用), 避免首个 POST 撞上空 token
    if st.headless_server_mode:
        _auth_tok = _deployment_auth_token() or st.ensure_server_auth_token()
        if _auth_tok and _deployment_auth_token():
            _log('[auth] Password session and API Bearer authentication enabled')
        elif _auth_tok:
            _log('[auth] --server 访问门禁已启用: 写操作需首页会话 cookie; '
                 '回退方式 config.json 设 server_auth_disabled: true 后重启')

    # 修复93: 桌面模式只绑本机回环 (局域网任意主机可操作 AC/负载硬件是真实风险);
    # --server 模式是用户显式开启的局域网共享, 才绑 0.0.0.0
    bind_host = args.host or '127.0.0.1'

    # Desktop serving runs in a background thread. Reject a second owner in the
    # main thread before it can open a UI against another process's listener.
    if not args.server:
        _kill_old_instances()

    # The serving process acquires the common OS lease in _start_runtime.
    # A Gunicorn master only checks its port and never owns instrument resources.
    if args.server:
        _port_precheck(bind_host, port)
    _timing('port_resolved')

    def _auto_connect():
        if _shutdown_event.is_set():
            return
        # 修复166续46 (#104): 启动扫描未归档老化增量残留 (上次进程崩溃/强杀)
        st.scan_aging_incr_leftover()
        st._broadcast({'event': 'status', 'data': '正在自动检测仪器...'})
        with st._conn_lock:
            if _shutdown_event.is_set():
                return
            results = st.engine.connect_all()
        for nm, ok, info in results:
            st.dev_status['Scope' if nm == 'SiglentSDS' else nm] = ok
            if nm == 'KM003C':
                st.pd_connected = ok
                st.pd_port = st.engine.pd.port if ok else ''
            if nm == 'SiglentSDS':
                st.scope_connected = ok
        st._broadcast({'event': 'device_status', 'data': {
            'results': [{'name': n, 'ok': o} for n, o, _ in results]
        }})
        connected = sum(1 for _, o, _ in results if o)
        total_devs = len(results)
        st._broadcast({'event': 'status',
            'data': '自动检测完成：%d/%d 台仪器已连接（需手动连接的请点击"全部连接"）' % (connected, total_devs)})
        if _shutdown_event.is_set():
            return
        # 修复166续41 (#103): 启动安全归零——kill -9/断电后仪器残留带电状态(AC输出开/
        # 负载灌流/PD 停在高电压), 对连接成功的仪器扫一遍归零, 结果广播到状态栏
        try:
            with st._conn_lock:
                sweep = st.engine.safety_sweep([n for n, o, _ in results if o])
            if sweep:
                ok_n = sum(1 for _, _, o in sweep if o)
                detail = '、'.join('%s%s' % (n, '✓' if o else '✗') for n, _, o in sweep)
                st._broadcast({'event': 'status',
                    'data': '启动安全归零：%d/%d 项完成（%s）' % (ok_n, len(sweep), detail)})
                _log('[sweep] 启动安全归零 %d/%d: %s' % (ok_n, len(sweep), detail))
        except Exception as e:
            _log('[sweep] 启动安全归零异常(不阻塞启动): %s' % e)
        st._start_meas_if_ready()
    def _start_runtime():
        """Called after bind, in the serving process (after a Gunicorn fork)."""
        global _runtime_started, _runtime_owner_pid, _frame_sweeper_thread, _auto_connect_thread
        if _runtime_started and _runtime_owner_pid == os.getpid():
            return
        _kill_old_instances()
        _runtime_started = True
        _runtime_owner_pid = os.getpid()
        _shutdown_event.clear()
        _cleanup_done.clear()
        st._load_config()  # A replacement Gunicorn worker must reread current disk settings.
        from src.utils.environment import interpreter_warning
        st._env_warning_msg = interpreter_warning()
        if st._env_warning_msg:
            _log('[启动环境] ' + st._env_warning_msg)
        _frame_sweeper_thread = threading.Thread(target=_frame_viewer_sweeper, daemon=True,
                                                 name='frame-viewer-sweeper')
        _frame_sweeper_thread.start()
        _background_threads.append(_frame_sweeper_thread)
        def _heartbeat_loop():
            while not _shutdown_event.wait(60):
                _crash_log('HEARTBEAT alive, running=%s, test=%s' % (
                    st.test_running, st.test_start_time is not None))
        heartbeat = threading.Thread(target=_heartbeat_loop, daemon=True, name='heartbeat')
        heartbeat.start()
        _background_threads.append(heartbeat)
        st.scan_aging_incr_leftover()
        if auto_connect:
            _cam_mod._ensure_producer()
            _auto_connect_thread = threading.Thread(target=_auto_connect, daemon=True, name='auto-connect')
            _auto_connect_thread.start()
        else:
            _log('Automatic instrument connection and camera startup disabled')
        # Explicitly independent of instrument autoconnect. Only the serving
        # process holding the common instance lease may start this worker.
        if plug_schedule:
            try:
                if getattr(st.engine, 'plug', None) is None:
                    _log('[PlugSched] 未配置智能插座，定时策略未启动')
                elif getattr(st.engine, '_plug_sched', None) is None:
                    st.engine._plug_sched = _make_plug_scheduler(
                        st, app.extensions['powertest.services'])
                    st.engine._plug_sched.start()
                    _log('[PlugSched] 插座定时策略已启动（北京时间工作日09:30开/19:00关；忙时收尾后空闲10分钟再查）')
            except Exception as e:
                _log('[PlugSched] 启动失败(不影响主服务): %s' % e)
        else:
            _log('[PlugSched] 插座定时策略未启用 (POWERTEST_PLUG_SCHEDULE=0)')

    print('=' * 60)
    print('  电源效率测试工具 v3.0 (Web版)')
    print('  服务地址: http://127.0.0.1:%d' % port)
    print('=' * 60)

    import socket as _sock_mod

    def _try_start_flask(target_runner):
        nonlocal port
        try:
            target_runner(port)
        except OSError as e:
            if 'Address already in use' in str(e):
                print('  ❌ 端口 %d 被占用, 请使用 --port 指定其他端口或释放该端口' % port)
            raise
        return port

    def _run_waitress_or_flask(host, port, threads=32):
        try:
            from waitress import create_server as _wcs
        except ImportError:
            if args.server:
                raise RuntimeError('Server mode requires waitress or POWERTEST_SERVER_BACKEND=gunicorn')
            print('[WARN] waitress 未安装, 回退到 Flask 内置服务器 (threaded)')
            _start_runtime()
            app.run(host=host, port=port, debug=False, threaded=True)
            return
        srv = _wcs(app, host=host, port=port, threads=threads,
                   connection_limit=100, channel_timeout=120)
        _waitress_server_ref[0] = srv
        _start_runtime()
        print('  [waitress] 服务器已启动, 端口 %d (threads=%d)' % (port, threads))
        try:
            srv.run()
        except Exception as e:
            _crash_log('WAITRESS SERVER CRASH: %s' % e, traceback.format_exc())
            _log('[CRASH] waitress.run() 异常退出: %s' % e)
            raise

    try:
        # 仅清理测试中断遗留的临时采样文件(*_try*), 保留最终截图
        # 各测试主循环开头已有 clear_screenshots(subdir) 清空对应目录
        from src.core.test_engine import _SCREENSHOT_BASE, _SCREENSHOT_SUBDIRS
        for sd in _SCREENSHOT_SUBDIRS:
            d = os.path.join(_SCREENSHOT_BASE, sd)
            if os.path.isdir(d):
                for f in os.listdir(d):
                    if '_try' in f:
                        try:
                            os.remove(os.path.join(d, f))
                        except OSError:
                            pass
    except Exception:
        pass

    if args.server:
        lan_ip = _get_lan_ip()
        print('=' * 60)
        print('  电源效率测试工具 (服务器模式)')
        print('  本机 IP: %s' % lan_ip)
        print('  访问地址: %s' % (_external_url or 'http://%s:%d' % (bind_host if bind_host != '0.0.0.0' else lan_ip, port)))
        print('  请在局域网内任意设备的浏览器中访问上述地址')
        print('  按 Ctrl+C 停止服务')
        print('=' * 60)
        _waitress_server_ref[0] = None

        def _shutdown_waitress():
            srv = _waitress_server_ref[0]
            if srv:
                try:
                    srv.close()
                except Exception:
                    pass
                try:
                    srv.task_dispatcher.shutdown(timeout=5)
                except Exception:
                    pass
        global _waitress_shutdown
        _waitress_shutdown = _shutdown_waitress

        backend = os.environ.get('POWERTEST_SERVER_BACKEND', 'waitress').lower()
        try:
            if backend == 'gunicorn':
                from src.server_runtime import run_server
                run_server(app, bind_host, port, _start_runtime, _cleanup_on_exit,
                           on_stop_accepting=_begin_shutdown)
            elif backend == 'waitress':
                _run_waitress_or_flask(bind_host, port)
            else:
                raise ValueError('POWERTEST_SERVER_BACKEND must be waitress or gunicorn')
        finally:
            _cleanup_on_exit()
    elif args.no_browser:
        _try_start_flask(lambda p: _run_waitress_or_flask(bind_host, p))
    elif args.browser:
        t = threading.Timer(1.0, lambda: webbrowser.open('http://127.0.0.1:%d' % port))
        t.daemon = True
        t.start()
        _try_start_flask(lambda p: _run_waitress_or_flask(bind_host, p))
    else:
        flask_bind_port = {'port': port}
        flask_started = threading.Event()
        flask_error = [None]

        def _flask_thread_fn():
            try:
                _run_waitress_or_flask(bind_host, flask_bind_port['port'])
            except OSError as e:
                if 'Address already in use' in str(e):
                    _log('Flask 端口 %d 被占用' % flask_bind_port['port'])
                    print('  ❌ 端口 %d 被占用, 请使用 --port 指定其他端口或释放该端口' % flask_bind_port['port'])
                flask_error[0] = e
                flask_started.set()

        flask_thread = threading.Thread(target=_flask_thread_fn, daemon=True)
        flask_thread.start()
        _timing('flask_thread_started')

        ready = False
        for _ in range(200):
            if flask_error[0]:
                break
            cur_port = flask_bind_port['port']
            try:
                s = _sock_mod.create_connection(('127.0.0.1', cur_port), timeout=0.05)
                s.close()
                ready = True
                port = cur_port
                break
            except OSError:
                time.sleep(0.05)
        _timing('flask_ready')

        if not ready:
            err = flask_error[0] or 'Flask 启动超时 (端口 %d 无响应)' % flask_bind_port['port']
            print('  ❌ Flask 启动失败: %s' % err)
            print('  请检查端口占用或使用 --port 指定端口')
            try:
                sys.exit(1)
            except SystemExit:
                os._exit(1)

        print('  正在启动内嵌 WebEngine 浏览器...')
        run_webengine_browser('http://127.0.0.1:%d' % port)
        print('  浏览器已关闭，程序退出')


def _begin_shutdown():
    """End long-lived responses before Gunicorn waits for request threads.

    Device teardown and config persistence remain in worker_exit, after active
    requests drain. This callback only signals workers and closes WebSockets.
    """
    if not _runtime_started or _runtime_owner_pid != os.getpid() or _shutdown_event.is_set():
        return
    _shutdown_event.set()
    scheduler = getattr(st.engine, '_plug_sched', None)
    if scheduler is not None:
        # Signal only in Gunicorn's early shutdown notification. Final join
        # and device release remain in worker cleanup after requests drain.
        scheduler.stop(timeout=0)
    assistant = app.extensions.get('powertest.assistant')
    if assistant is not None:
        try:
            assistant.begin_shutdown()
        except Exception as exc:
            _crash_log('Assistant stop notification failed: %s' % type(exc).__name__)
    services = app.extensions.get('powertest.services')
    diagnostics = getattr(services, 'scope_diagnostics', None)
    if diagnostics is not None:
        diagnostics.begin_shutdown()
    st.engine.stop_test()
    # Both frame HTTP generators observe these events. Do not join producer
    # threads or release instrument handles from the signal handler.
    for module in (_cam_mod, _scope_mod):
        module._producer_stop.set()
    from src.realtime.ws_server import ws_hub
    ws_hub.close_all()


@atexit.register
def _cleanup_on_exit():
    if not _runtime_started or _runtime_owner_pid != os.getpid() or _cleanup_done.is_set():
        return
    _cleanup_done.set()
    _shutdown_event.set()
    for thread in _background_threads:
        if thread is not threading.current_thread():
            thread.join(timeout=1)
    _background_threads.clear()
    _crash_log('ATEXIT cleanup start')
    _log("ATEXIT _cleanup_on_exit 开始")
    for module in (_cam_mod, _scope_mod):
        try:
            module.stop_producer()
        except Exception as exc:
            _log('Producer shutdown failed: %s' % exc)
    try:
        from src.realtime.ws_server import ws_hub
        ws_hub.close_all()
    except Exception:
        pass
    assistant_stopped = False
    try:
        assistant = app.extensions.get('powertest.assistant')
        if assistant is not None:
            assistant.close()
        unsubscribe = app.extensions.get('powertest.assistant.unsubscribe')
        if unsubscribe is not None:
            unsubscribe()
        assistant_stopped = True
    except Exception as exc:
        _crash_log('Assistant shutdown failed: %s' % type(exc).__name__)
    # Stop engine workers outside the connection lock: a test may need that lock
    # to finish its own cleanup before the final handle release.
    engine_stopped = False
    try:
        if not assistant_stopped:
            raise RuntimeError('Assistant tools did not finish before device teardown')
        if _auto_connect_thread and _auto_connect_thread is not threading.current_thread():
            _auto_connect_thread.join(timeout=30)
            if _auto_connect_thread.is_alive():
                raise RuntimeError('Instrument connection worker did not stop')
        services = app.extensions.get('powertest.services')
        diagnostics = getattr(services, 'scope_diagnostics', None)
        if diagnostics is not None and not diagnostics.stop_export(timeout=5):
            raise RuntimeError('Scope diagnostic export did not finish before device teardown')
        st.engine.shutdown()
        engine_stopped = True
    except Exception as exc:
        _crash_log('Engine shutdown error: %s' % exc, traceback.format_exc())
    try:
        st._save_config(st._saved_config)
    except Exception as e:
        _crash_log('ATEXIT config save exception: %s' % e, traceback.format_exc())
    try:
        if _waitress_shutdown:
            _waitress_shutdown()
    except Exception:
        pass
    try:
        # 修复166续43 (#91): 只删自己登记的 PID 文件 (server 模式也写 _app.pid 后,
        # 无条件删除可能把新实例的登记删掉)
        pid_file = state_path('_app.pid', legacy=os.path.join(_BASE, '_app.pid'))
        if os.path.exists(pid_file):
            with open(pid_file, 'r') as f:
                _filed_pid = int(f.read().strip())
            if _filed_pid == os.getpid():
                os.remove(pid_file)
    except Exception:
        pass
    if engine_stopped:
        try:
            from src.runtime_instance import release_instance
            release_instance(state_path('_app.lock', legacy=os.path.join(_BASE, '_app.lock')))
        except OSError as exc:
            _crash_log('Instance lease release failed: %s' % exc)


try:
    def _signal_handler(sig, frame):
        _sig_name = {signal.SIGINT: 'SIGINT', signal.SIGTERM: 'SIGTERM'}.get(sig, 'signal-%d' % sig)
        _crash_log('SIGNAL RECEIVED: %s (sig=%d)' % (_sig_name, sig))
        _log('[Signal] 收到关闭信号 (%s, %d)，正在清理...' % (_sig_name, sig))
        print('[Signal] 收到关闭信号 (%s)，正在清理...' % _sig_name)
        _cleanup_on_exit()
        sys.exit(0)
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)
    # Windows: 控制台关闭 / Ctrl+Break / 部分终止会发 SIGBREAK
    if hasattr(signal, 'SIGBREAK'):
        signal.signal(signal.SIGBREAK, _signal_handler)
except Exception:
    pass


if __name__ == '__main__':
    main()
