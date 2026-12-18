"""Policy transport adapters; runtime supplied by composition."""
import time
from flask import request,jsonify
from src.services.runtime import state as st

def internal_error(runtime, e):
    return (jsonify({'ok': False, 'error': '服务器内部错误'}), 500)

def request_too_large(runtime, e):
    return (jsonify({'ok': False, 'error': '请求数据过大'}), 413)

def method_not_allowed(runtime, e):
    return (jsonify({'ok': False, 'error': '请求方法不允许'}), 405)

def _record_slow_request(runtime, method, path, elapsed_ms):
    """记录超过 1s 的请求到内存环形列表 (诊断端点可查, 排查线程/连接耗尽)。"""
    with runtime._slow_lock:
        runtime._slow_requests.append((time.strftime('%H:%M:%S'), method, path, round(elapsed_ms)))
        if len(runtime._slow_requests) > runtime._SLOW_MAX:
            del runtime._slow_requests[:len(runtime._slow_requests) - runtime._SLOW_MAX]

def after_request(runtime, response):
    if response.content_type and 'application/json' in response.content_type:
        response.headers['Cache-Control'] = 'no-cache, no-store'
    elif response.content_type and 'text/html' in response.content_type:
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    elif response.content_type and ('javascript' in response.content_type or 'text/css' in response.content_type):
        response.headers['Cache-Control'] = 'public, max-age=60'
    if hasattr(request, '_start_time'):
        elapsed = time.monotonic() - request._start_time
        if elapsed > 0.5:
            print('[SLOW] %s %s: %.1fms' % (request.method, request.path, elapsed * 1000))
        if elapsed > 1.0:
            runtime._record_slow_request(request.method, request.path, elapsed * 1000)
    return runtime._gzip_if_supported(response)

def before_request(runtime):
    request._start_time = time.monotonic()
    if runtime._runtime_started and runtime._shutdown_event.is_set():
        return (jsonify({'ok': False, 'error': 'Service is shutting down'}), 503)
    with runtime._request_count_lock:
        runtime._request_count += 1
    from src.web.auth import authorize
    return authorize(st)

def _issue_auth_cookie(runtime, resp):
    from src.web.auth import issue_cookie
    return issue_cookie(resp, st)
