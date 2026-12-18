"""Assets transport adapters; runtime supplied by composition."""
import os
from flask import request,jsonify,send_file,send_from_directory,current_app,redirect
from src.services.runtime import state as st

def spa_fallback(runtime, e):
    if request.path.startswith('/api/'):
        return (jsonify({'ok': False, 'error': '接口不存在'}), 404)
    if request.path.startswith(('/assets/', '/js/', '/sounds/')):
        return (jsonify({'ok': False, 'error': '资源不存在'}), 404)
    last_segment = request.path.rsplit('/', 1)[-1]
    if '.' in last_segment:
        return (jsonify({'ok': False, 'error': '文件不存在'}), 404)
    vue_index = os.path.join(runtime._VUE_DIST, 'index.html')
    if os.path.exists(vue_index):
        return send_file(vue_index)
    return send_from_directory(current_app.template_folder, 'index.html')

def serve_js(runtime, filename):
    if not (filename.endswith('.js') or filename.endswith('.css')):
        return (jsonify({'ok': False, 'error': '不允许的文件类型'}), 403)
    return send_from_directory(os.path.join(st._RES_DIR, 'templates'), filename)

def index(runtime):
    vue_index = os.path.join(runtime._VUE_DIST, 'index.html')
    if os.path.exists(vue_index) and (not request.args.get('legacy')):
        resp = send_file(vue_index)
    else:
        resp = send_from_directory(current_app.template_folder, 'index.html')
    if st.headless_server_mode and (not runtime._deployment_auth_token()) and (not st._saved_config.get('server_auth_disabled')):
        _tok = st.get_server_auth_token()
        if _tok:
            resp.set_cookie('pt_auth', _tok, httponly=True, samesite='Lax')
    return resp

def vue_assets(runtime, filename):
    return send_from_directory(os.path.join(runtime._VUE_DIST, 'assets'), filename)

def serve_sound(runtime, filename):
    """Serve only the two public WAV files shipped in the frontend build."""
    if filename not in ('complete.wav', 'fail.wav'):
        return (jsonify({'ok': False, 'error': '资源不存在'}), 404)
    return send_from_directory(os.path.join(runtime._VUE_DIST, 'sounds'), filename,
                               mimetype='audio/wav')

def vue_root_static(runtime):
    filename = request.path.lstrip('/')
    return send_from_directory(runtime._VUE_DIST, filename)

def serve_screenshot(runtime, filename):
    """提供测试截图静态文件 (前端记录表点击预览缩略图/大图)。
    send_from_directory 会拒绝路径穿越, 仅允许访问 screenshots 目录内文件。"""
    from src.core.test_engine import _SCREENSHOT_BASE
    return send_from_directory(_SCREENSHOT_BASE, filename)


