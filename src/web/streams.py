"""Streams transport adapters; runtime supplied by composition."""
import time,json,queue,base64
from flask import request,jsonify,Response
from src.services.runtime import get_services

def _recalc_frame_producers(runtime):
    """清理过期租约并重算两路生产者的 SSE 帧订阅数 (带节流, 30s 才真清理一次) """
    with runtime._frame_viewers_lock:
        now = time.time()
        dirty = False
        if now - runtime._frame_last_sweep >= runtime._FRAME_SWEEP_INTERVAL:
            runtime._frame_last_sweep = now
            expired = [v for v, e in runtime._frame_viewers.items() if now - e['ts'] > runtime._FRAME_LEASE_TTL]
            for v in expired:
                del runtime._frame_viewers[v]
            if expired:
                dirty = True
        n_cam = sum((1 for e in runtime._frame_viewers.values() if 'camera' in e['streams']))
        n_scope = sum((1 for e in runtime._frame_viewers.values() if 'scope' in e['streams']))
    if dirty:
        with runtime._cam_mod._stream_lock:
            runtime._cam_mod._sse_viewers = n_cam
        with runtime._scope_mod._stream_lock:
            runtime._scope_mod._sse_viewers = n_scope
    return (n_cam, n_scope)

def _set_sse_viewers(runtime, stream, n):
    """直接写入单个流的 SSE 订阅数 (POST 端点与守护清理共用) """
    if stream == 'camera':
        with runtime._cam_mod._stream_lock:
            runtime._cam_mod._sse_viewers = max(0, n)
    else:
        with runtime._scope_mod._stream_lock:
            runtime._scope_mod._sse_viewers = max(0, n)

def api_stream_viewers(runtime):
    """帧订阅租约上报: body {"viewer": "<客户端随机id>", "stream": "camera|scope", "on": bool}

    前端组件订阅帧时 on=true 并每 30s 续约, 取消时 on=false;
    租约 90s 过期由守护线程清理, 页面刷新/崩溃无需显式注销。
    """
    body = request.get_json(silent=True) or {}
    viewer = (body.get('viewer') or '').strip()[:64]
    stream = (body.get('stream') or '').strip()
    on = body.get('on') is True
    if runtime._shutdown_event.is_set():
        return (jsonify({'ok': False, 'error': 'Application is shutting down'}), 503)
    if not viewer or stream not in ('camera', 'scope'):
        return (jsonify({'ok': False, 'error': 'viewer/stream 参数错误'}), 400)
    with runtime._frame_viewers_lock:
        entry = runtime._frame_viewers.setdefault(viewer, {'ts': time.time(), 'streams': set()})
        if on:
            entry['streams'].add(stream)
        else:
            entry['streams'].discard(stream)
        entry['ts'] = time.time()
        n_cam = sum((1 for e in runtime._frame_viewers.values() if 'camera' in e['streams']))
        n_scope = sum((1 for e in runtime._frame_viewers.values() if 'scope' in e['streams']))
    runtime._set_sse_viewers('camera', n_cam)
    runtime._set_sse_viewers('scope', n_scope)
    if on:
        try:
            if stream == 'camera' or not getattr(runtime._scope_mod, '_app_scoped', False):
                runtime._cam_mod._ensure_producer()
        except Exception:
            pass
        try:
            if stream == 'scope' or not getattr(runtime._scope_mod, '_app_scoped', False):
                runtime._scope_mod._ensure_producer()
        except Exception:
            pass
    return jsonify({'ok': True, 'viewers': {'camera': n_cam, 'scope': n_scope}})

def api_stream(runtime):
    st = get_services().state
    with st._sse_clients_lock:
        if len(st._sse_clients) >= runtime._SSE_MAX_CLIENTS:
            return (jsonify({'ok': False, 'error': 'SSE 连接数已达上限, 请关闭多余页面'}), 503)
        q = queue.Queue(maxsize=200)
        if getattr(st, '_aging_incr_leftover_msg', ''):
            try:
                q.put_nowait({'event': 'status', 'data': st._aging_incr_leftover_msg})
            except queue.Full:
                pass
        if getattr(st, '_env_warning_msg', ''):
            try:
                q.put_nowait({'event': 'status', 'data': st._env_warning_msg})
            except queue.Full:
                pass
        st._sse_clients.add(q)

    def _latest_frame(mod):
        """读取模块最新广播帧 (线程安全) """
        with mod._stream_lock:
            return (mod._broadcast_frame, mod._broadcast_seq, mod._broadcast_mime)

    def generate():
        last_cam_seq = 0
        last_scope_seq = 0
        idle_since = time.time()
        try:
            while not runtime._shutdown_event.is_set():
                n_cam, n_scope = runtime._recalc_frame_producers()
                try:
                    evt = q.get(timeout=runtime._SSE_FRAME_POLL)
                    idle_since = time.time()
                    yield ('event: %s\ndata: %s\n\n' % (evt['event'], json.dumps(evt['data'], ensure_ascii=False)))
                    continue
                except queue.Empty:
                    pass
                except GeneratorExit:
                    return
                if n_cam:
                    frame, seq, mime = _latest_frame(runtime._cam_mod)
                    if seq != last_cam_seq and frame:
                        last_cam_seq = seq
                        yield ('event: camera_frame\ndata: %s\n\n' % json.dumps({'b64': base64.b64encode(frame).decode('ascii'), 'mime': mime}, ensure_ascii=False))
                        idle_since = time.time()
                        continue
                if n_scope:
                    frame, seq, mime = _latest_frame(runtime._scope_mod)
                    if seq != last_scope_seq and frame:
                        last_scope_seq = seq
                        yield ('event: scope_frame\ndata: %s\n\n' % json.dumps({'b64': base64.b64encode(frame).decode('ascii'), 'mime': mime}, ensure_ascii=False))
                        idle_since = time.time()
                        continue
                if time.time() - idle_since >= runtime._SSE_FRAME_KEEPALIVE:
                    yield ': keepalive\n\n'
                    idle_since = time.time()
        finally:
            with st._sse_clients_lock:
                st._sse_clients.discard(q)
            with st._sse_overflow_lock:
                st._sse_overflow_counts.pop(q, None)
    return Response(generate(), mimetype='text/event-stream', headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})

def _frame_viewer_sweeper(runtime):
    while not runtime._shutdown_event.wait(runtime._FRAME_SWEEP_INTERVAL):
        try:
            runtime._recalc_frame_producers()
        except Exception:
            pass
