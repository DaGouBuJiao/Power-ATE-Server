"""Status transport adapters; runtime supplied by composition."""
import os,sys,time,threading
from flask import jsonify
from src.services.runtime import state as st
from src.runtime_paths import log_path

def api_version(runtime):
    return jsonify({'version': '4.0', 'build': 'Web', 'python': sys.version.split()[0], 'platform': sys.platform, 'headless_server_mode': st.headless_server_mode})

def api_health(runtime):
    with st._records_lock:
        rec_count = len(st.test_records)
    uptime_secs = int(time.time() - runtime._start_time)
    if uptime_secs < 3600:
        uptime_str = '%dm' % (uptime_secs // 60)
    elif uptime_secs < 86400:
        uptime_str = '%dh%dm' % (uptime_secs // 3600, uptime_secs % 3600 // 60)
    else:
        uptime_str = '%dd%dh' % (uptime_secs // 86400, uptime_secs % 86400 // 3600)
    with runtime._request_count_lock:
        req_count = runtime._request_count
    return jsonify({'ok': True, 'running': st.test_running, 'test_start_time': st.test_start_time, 'records': rec_count, 'uptime': uptime_secs, 'uptime_str': uptime_str, 'request_count': req_count})

def api_dsh_status(runtime):
    """DSH (DeepSeek Harness) 侧车状态 — 修复166续3, 供调测助手页轮询。"""
    if not runtime.dsh_sidecar or not runtime.DSH_ENABLED:
        return jsonify({'ok': True, 'enabled': bool(runtime.dsh_sidecar) and runtime.DSH_ENABLED, 'running': False, 'healthy': False})
    try:
        stt = runtime.dsh_sidecar.status()
        return jsonify({'ok': True, 'enabled': True, 'running': bool(stt.get('running')), 'healthy': bool(stt.get('healthy')), 'installed': bool(stt.get('installed')), 'url': stt.get('url', '')})
    except Exception as e:
        return jsonify({'ok': True, 'enabled': True, 'running': False, 'healthy': False, 'error': str(e)[:200]})

def api_dsh_start(runtime):
    """按需拉起 DSH 侧车 (修复166续3, 兜底: 侧车异常退出后手动重拉)。"""
    if not runtime.dsh_sidecar:
        return (jsonify({'ok': False, 'error': 'DSH 侧车模块不可用'}), 503)
    if not runtime.DSH_ENABLED:
        return (jsonify({'ok': False, 'error': 'DSH 安全开关已关闭 (PT_DSH_ENABLED=1 可恢复)'}), 403)
    threading.Thread(target=runtime._dsh_boot_async, daemon=True).start()
    return jsonify({'ok': True, 'note': 'DSH 启动中...'})

def api_logs(runtime):
    """读取运行日志尾部 (前端设置页用): 返回 {name: [lines]}。
    与旧调试服务 /api/debug/log 返回结构一致, 前端无需携带 token (P0-F 后 8001 默认不启动)。"""

    def _tail(path, n=100):
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()
            return lines[-n:]
        except Exception:
            return []
    candidates = [log_path('km003c_debug.log', legacy=os.path.join(runtime._BASE, 'src', 'km003c_debug.log')), os.path.join(runtime._BASE, 'km003c_debug.log'), os.path.join(runtime._BASE, 'src', 'km003c_debug.log')]
    existing = [p for p in candidates if os.path.exists(p)]
    main_log = []
    if existing:
        main_log = _tail(max(existing, key=os.path.getmtime))
    logs = {'km003c_debug': main_log, 'access': _tail(getattr(st, '_access_log_path', ''), 100)}
    return jsonify(logs)

def api_status(runtime):
    from src.services.runtime import get_services
    task = get_services().task_snapshot()
    with st._records_lock:
        rec_count = len(st.test_records)
        rec_slice = list(st.test_records[-50:]) if rec_count > 50 else list(st.test_records)
    with st._test_type_lock:
        cur_type = st._current_test_type or ''
    payload = {'task': task, 'task_id': task.get('id'), 'devices': st.dev_status, 'device_models': {'IT7324': getattr(st.engine, 'ac_model', 'IT7324'), 'SDM3065X': getattr(st.engine, 'dmm_model', 'SDM3065X')}, 'pd_connected': st.pd_connected, 'pd_port': st.pd_port, 'scope_connected': st.scope_connected, 'running': st.test_running, 'test_start_time': st.test_start_time, 'test_type': task.get('type') or cur_type, 'ac_on': st.ac_output_on, 'load_on': st.load_output_on, 'latest': st.latest_meas, 'records': rec_slice, 'record_count': rec_count}
    _eng = st.engine
    models = getattr(_eng, 'device_models', None)
    if isinstance(models, dict):
        payload['device_models'].update({'Scope' if name == 'SiglentSDS' else name: model
                                         for name, model in models.items()})
    configured = getattr(_eng, 'configured_devices', None)
    if isinstance(configured, frozenset):
        payload['configured_devices'] = sorted('Scope' if name == 'SiglentSDS' else name for name in configured)
    if _eng is not None and getattr(_eng, 'plug', None) is not None:
        payload['plug'] = _eng.plug.snapshot()
    if cur_type == 'freecombo':
        eng = st.engine
        payload['fc'] = {'step_no': getattr(eng, '_fc_step_no', 0), 'total': getattr(eng, '_fc_total', 0), 'err': getattr(eng, '_fc_err', 0)}
    return jsonify(payload)

def api_diag_status(runtime):
    """运行期诊断快照: 线程数 / SSE 客户端数 / waitress 活跃连接 / 慢请求 / 内存。

    配合 _scope_tmp/diag_monitor.py 周期性采样, 用于定位 waitress 线程或连接
    耗尽导致的整站无响应 (前端表现为空闲挂机后页面卡死, 刷新恢复)。
    """
    info = {'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'uptime_s': round(time.time() - runtime._start_time), 'threads': threading.active_count(), 'sse_clients': 0, 'conns': None, 'request_count': 0, 'mem_mb': None, 'slow': []}
    with st._sse_clients_lock:
        info['sse_clients'] = len(st._sse_clients)
    with runtime._request_count_lock:
        info['request_count'] = runtime._request_count
    srv = runtime._waitress_server_ref[0] if runtime._waitress_server_ref else None
    if srv is not None:
        try:
            info['conns'] = len(srv.active_channels)
        except Exception:
            info['conns'] = -1
    try:
        import ctypes

        class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [('cb', ctypes.c_ulong), ('PageFaultCount', ctypes.c_ulong), ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t)]
        _k32 = ctypes.windll.kernel32
        _psapi = ctypes.windll.psapi
        _k32.GetCurrentProcess.restype = ctypes.c_void_p
        _psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        _psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        _hproc = _k32.GetCurrentProcess()
        pmc = _PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        if _psapi.GetProcessMemoryInfo(_hproc, ctypes.byref(pmc), ctypes.sizeof(pmc)):
            info['mem_mb'] = round(pmc.WorkingSetSize / 1048576)
    except Exception:
        pass
    with runtime._slow_lock:
        info['slow'] = list(runtime._slow_requests)
    return jsonify(info)
