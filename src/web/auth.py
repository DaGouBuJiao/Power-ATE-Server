"""One credential and request-origin policy for HTML, REST, SSE and WS."""
import hashlib
import hmac
import ipaddress
import math
import os
import re
import secrets
from pathlib import Path
import stat
from urllib.parse import unquote, urlsplit

from flask import g, jsonify, make_response, redirect, render_template, request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash
from src.runtime_paths import env_enabled, state_path


WRITE_METHODS = frozenset(('POST', 'PUT', 'DELETE', 'PATCH'))
SESSION_COOKIE = 'pt_session'
MEETING_COOKIE = 'pt_meeting_session'
# Browser retention slides on authenticated use. Credential/key rotation, rather
# than the signature's issuance time, invalidates a saved login server-side.
SESSION_MAX_AGE = 365 * 24 * 60 * 60


def initialize_login_password(path, password):
    """Create a private password hash once; an existing credential is preserved.

    Deployment supplies the initial password and writes only its private hash.
    Runtime credential files are never copied into application release assets.
    """
    if not isinstance(password, str) or not password or len(password) > 1024:
        raise ValueError('A nonempty login password is required')
    path = Path(path)
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError('Login password path must not contain symbolic links')
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        existing = path.lstat()
    except FileNotFoundError:
        pass
    else:
        if not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1:
            raise ValueError('Existing login password must be a regular file with one link')
        return False
    hashed = generate_password_hash(password)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                             | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    except FileExistsError:
        existing = path.lstat()
        if path.is_symlink() or not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1:
            raise ValueError('Existing login password must be a regular file with one link') from None
        return False
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        stream.write(hashed + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    return True


def _password_hash(state):
    legacy = str(Path(getattr(state, '_server_auth_token_path', state_path('.server_auth_token')))
                 .with_name('.web_login_password'))
    path = Path(os.environ.get('POWERTEST_LOGIN_PASSWORD_FILE')
                or state_path('.web_login_password', legacy=legacy))
    try:
        if any(item.is_symlink() for item in (path, *path.parents)):
            return ''
        before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or (os.name != 'nt' and stat.S_IMODE(before.st_mode) & 0o077)):
            return ''
        descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
                             | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(descriptor, 'rb') as stream:
            metadata = os.fstat(stream.fileno())
            if ((before.st_dev, before.st_ino) != (metadata.st_dev, metadata.st_ino)
                    or not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1
                    or (os.name != 'nt' and stat.S_IMODE(metadata.st_mode) & 0o077)):
                return ''
            raw = stream.read(4097)
        if len(raw) > 4096:
            return ''
        hashed = raw.decode('utf-8').strip()
        return hashed if hashed.startswith(('scrypt:', 'pbkdf2:')) else ''
    except (OSError, UnicodeError, ValueError):
        return ''


def _session_serializer(token):
    return URLSafeTimedSerializer(token, salt='powertest-browser-session-v1',
                                  signer_kwargs={'digest_method': hashlib.sha256})


def _credential_version(token, hashed):
    return hmac.digest(token.encode('utf-8'), hashed.encode('utf-8'), 'sha256').hex()


def _session_valid(state, token):
    value = request.cookies.get(SESSION_COOKIE, '')
    if not value or len(value) > 2048:
        return False
    hashed = _password_hash(state)
    if not hashed:
        return False
    try:
        session = _session_serializer(token).loads(value)
        return (isinstance(session, dict) and session.get('version') == 1
                and isinstance(session.get('credential'), str)
                and equal(session['credential'], _credential_version(token, hashed)))
    except (BadSignature, ValueError, TypeError):
        return False


def _meeting_key(state):
    return deployment_token(state) or state.get_server_auth_token() or ''


def _meeting_serializer(key):
    return URLSafeTimedSerializer(key, salt='powertest-meeting-session-v1',
                                  signer_kwargs={'digest_method': hashlib.sha256})


def get_meeting_identity(state):
    key = _meeting_key(state)
    value = request.cookies.get(MEETING_COOKIE, '')
    if not key or not value or len(value) > 2048:
        return None
    try:
        data = _meeting_serializer(key).loads(value)
        hashed = _password_hash(state)
        if not isinstance(data, dict):
            return None
        uid = data.get('uid')
        if (data.get('version') == 1 and data.get('scope') == 'meeting'
                and isinstance(uid, str) and re.fullmatch(r'[0-9a-f]{48}', uid)
                and isinstance(data.get('credential'), str)
                and equal(data['credential'], _credential_version(key, hashed))):
            return uid
    except (BadSignature, ValueError, TypeError):
        pass
    return None


def ensure_meeting_identity(state):
    uid = get_meeting_identity(state)
    if uid:
        g._powertest_meeting_cookie = request.cookies[MEETING_COOKIE]
        return uid
    key = _meeting_key(state)
    if not key:
        return None
    uid = secrets.token_hex(24)
    g._powertest_meeting_cookie = _meeting_serializer(key).dumps({
        'version': 1, 'scope': 'meeting', 'uid': uid,
        'credential': _credential_version(key, _password_hash(state))})
    return uid


def _meeting_allowed(path):
    if path in ('/meeting', '/meeting/login', '/meeting/logout', '/favicon.svg', '/api/ai-tools/meetings'):
        return True
    if path.startswith('/api/ai-tools/meetings/'):
        return True
    return bool(re.fullmatch(r'/assets/(?:meeting|SafeMarkdown|_plugin-vue_export-helper|useMeetingMinutes|http)-[A-Za-z0-9_-]+\.(?:js|css|svg)', path))


def _meeting_page(error='', status=200, denied=False):
    response = make_response(render_template('meeting-login.html', error=error, denied=denied), status)
    response.headers['Cache-Control'] = 'no-store'
    return response


def _set_meeting_cookie(response, value):
    response.set_cookie(MEETING_COOKIE, value, max_age=SESSION_MAX_AGE,
                        httponly=True, secure=request.is_secure, samesite='Lax', path='/')


def _trusted_lan_request():
    """Authorize only a configured LAN listener and its direct LAN peers.

    Gunicorn provides the accepted socket for HTTP and WebSocket requests.
    Its kernel addresses remain authoritative even when Host, forwarded
    headers, ProxyFix or PROXY protocol change the WSGI address fields. FRP
    must target the separate loopback listener in the same single worker.
    Missing configuration or unavailable socket provenance keeps login on.
    """
    binding = os.environ.get('POWERTEST_AUTH_LAN_BIND', '').strip()
    cidrs = os.environ.get('POWERTEST_AUTH_LAN_CIDRS', '').strip()
    if not binding or not cidrs:
        return False
    try:
        parsed = urlsplit('tcp://' + binding)
        address = ipaddress.ip_address(parsed.hostname)
        port = parsed.port
        if (parsed.username is not None or parsed.password is not None
                or parsed.path or parsed.query or parsed.fragment
                or not port or address.is_unspecified or address.is_loopback
                or address.is_multicast or address.is_link_local):
            return False
        networks = tuple(ipaddress.ip_network(value.strip()) for value in cidrs.split(','))
        connection = request.environ.get('gunicorn.socket')
        local = connection.getsockname()
        peer = connection.getpeername()
        if not isinstance(local, tuple) or not isinstance(peer, tuple):
            return False
        peer_address = ipaddress.ip_address(peer[0])
        if (peer_address.is_unspecified or peer_address.is_loopback
                or peer_address.is_multicast or peer_address.is_link_local):
            return False
        if not (ipaddress.ip_address(local[0]) == address and local[1] == port
                and any(peer_address in network for network in networks)):
            return False
        # Rebinding a hostile DNS name to the LAN must not remove its login.
        # Host only narrows the socket-based grant; it never proves LAN access.
        original = request.environ.get('werkzeug.proxy_fix.orig', {})
        host = original.get('HTTP_HOST', request.environ.get('HTTP_HOST', ''))
        scheme = original.get('wsgi.url_scheme', request.environ.get('wsgi.url_scheme', 'http'))
        authority = urlsplit('tcp://' + host)
        host_port = authority.port if authority.port is not None else (443 if scheme == 'https' else 80)
        return (authority.username is None and authority.password is None
                and not (authority.path or authority.query or authority.fragment)
                and ipaddress.ip_address(authority.hostname) == address and host_port == port)
    except (AttributeError, IndexError, OSError, TypeError, ValueError):
        return False


def _same_origin():
    """Browser-authenticated writes/WS never accept a foreign browser origin."""
    origin = request.headers.get('Origin')
    if origin:
        return origin == request.host_url.rstrip('/')
    referer = request.headers.get('Referer')
    if referer:
        parsed = urlsplit(referer)
        return parsed.scheme + '://' + parsed.netloc == request.host_url.rstrip('/')
    return True


def _safe_next(value):
    if (not isinstance(value, str) or not value.startswith('/') or value.startswith('//')
            or '\\' in value or any(ord(char) < 32 for char in value)):
        return '/'
    decoded = unquote(value)
    if decoded.startswith('//') or '\\' in decoded or any(ord(char) < 32 for char in decoded):
        return '/'
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or parsed.path in ('/login', '/logout'):
        return '/'
    return value


def _login_page(error='', status=200, next_path='/'):
    response = make_response(render_template('login.html', error=error,
                                             next_path=_safe_next(next_path)), status)
    response.headers['Cache-Control'] = 'no-store'
    return response


def _set_session_cookie(response, value):
    response.set_cookie(SESSION_COOKIE, value, max_age=SESSION_MAX_AGE,
                        httponly=True, secure=request.is_secure, samesite='Lax', path='/')


def install_auth_routes(app, state):
    """Install software-only login endpoints; no engine/config access is needed."""
    @app.route('/login', methods=['GET', 'POST'])
    def password_login():
        token = deployment_token(state)
        next_path = _safe_next(request.values.get('next', '/'))
        if not token:
            return redirect(next_path, code=303)
        if _trusted_lan_request():
            if request.method == 'POST' and not _same_origin():
                return _login_page('登录请求来源无效', 403, next_path)
            return redirect(next_path, code=303)
        if request.method in ('GET', 'HEAD'):
            return _login_page(next_path=next_path)
        if not _same_origin():
            return _login_page('登录请求来源无效', 403, next_path)
        hashed = _password_hash(state)
        if not hashed:
            return _login_page('登录密码尚未配置，请联系管理员', 503, next_path)
        password = request.form.get('password', '')
        try:
            valid = bool(password and len(password) <= 1024 and check_password_hash(hashed, password))
        except (ValueError, TypeError):
            valid = False
        if not valid:
            return _login_page('密码错误，请重试', 401, next_path)
        response = redirect(next_path, code=303)
        _set_session_cookie(response, _session_serializer(token).dumps({
            'version': 1, 'credential': _credential_version(token, hashed)}))
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.post('/logout')
    def password_logout():
        response = redirect('/login', code=303)
        response.delete_cookie(SESSION_COOKIE, path='/', httponly=True,
                               secure=request.is_secure, samesite='Lax')
        response.headers['Cache-Control'] = 'no-store'
        return response


def deployment_token(state):
    token = os.environ.get('POWERTEST_AUTH_TOKEN', '')
    if token:
        return token
    if env_enabled('POWERTEST_REQUIRE_AUTH', default=True):
        return state.ensure_server_auth_token(required=True)
    return ''


def equal(value, expected):
    return hmac.compare_digest(value.encode('utf-8'), expected.encode('utf-8'))


def _contains_nonfinite(value):
    if isinstance(value, float):
        return not math.isfinite(value)
    if isinstance(value, list):
        return any(_contains_nonfinite(item) for item in value)
    if isinstance(value, dict):
        return any(_contains_nonfinite(item) for item in value.values())
    return False


def authorize(state):
    g.pop('_powertest_session_cookie', None)
    g.pop('_powertest_meeting_cookie', None)
    token = deployment_token(state)
    if request.path == '/meeting/login' and request.method in ('GET', 'HEAD', 'POST'):
        return None
    if request.path == '/login' and request.method in ('GET', 'HEAD', 'POST'):
        if get_meeting_identity(state) and not (_trusted_lan_request() or (token and _session_valid(state, token)) or (token and request.headers.get('Authorization', '').startswith('Bearer ') and equal(request.headers['Authorization'][7:], token))):
            return _meeting_page('此会话仅可访问会议记录', 403, True)
        return None
    lan = _trusted_lan_request()
    bearer = session = meeting = False
    if token:
        header = request.headers.get('Authorization', '')
        bearer = header.startswith('Bearer ') and equal(header[7:], token)
        session = _session_valid(state, token) if not (bearer or lan) else False
        meeting = bool(get_meeting_identity(state)) if not (bearer or session or lan) else False
        if meeting and not _meeting_allowed(request.path):
            return _meeting_page('此会话仅可访问会议记录', 403, True) if request.method in ('GET', 'HEAD') and not request.path.startswith(('/api/', '/assets/', '/js/')) else (jsonify({'ok': False, 'error': '此会话仅可访问会议记录'}), 403)
        if not (bearer or session or lan or meeting):
            if request.path == '/meeting':
                return redirect('/meeting/login', code=303)
            if request.method in ('GET', 'HEAD') and not request.path.startswith(('/api/', '/ws', '/assets/', '/js/')):
                return _login_page(status=401, next_path=request.full_path.rstrip('?'))
            login_url = '/meeting/login' if (request.path == '/api/ai-tools/meetings' or request.path.startswith('/api/ai-tools/meetings/')) else '/login'
            return jsonify({'ok': False, 'error': '请先输入密码登录', 'login_url': login_url}), 401
    if ((session or meeting or (lan and not bearer))
            and (request.method in WRITE_METHODS or request.path == '/ws') and not _same_origin()):
        return jsonify({'ok': False, 'error': '请求来源无效'}), 403
    if session:
        g._powertest_session_cookie = request.cookies[SESSION_COOKIE]
    if meeting:
        g._powertest_meeting_cookie = request.cookies[MEETING_COOKIE]
    if request.path == '/meeting/logout' and request.method == 'POST':
        return None
    if request.path == '/logout' and request.method == 'POST':
        if not _same_origin():
            return jsonify({'ok': False, 'error': '请求来源无效'}), 403
        return None
    if request.method not in WRITE_METHODS:
        return None
    attachment = (request.method == 'POST' and request.path in (
                      '/api/waveform-lab/upload', '/api/ai-tools/bom/convert', '/api/ai-tools/bom/revise',
                      '/api/ai-tools/transformer/analyze', '/api/ai-tools/meetings')
                  and request.mimetype == 'multipart/form-data'
                  and request.headers.get('X-PowerTest-Upload') == '1')
    if not request.is_json and not attachment:
        return jsonify({'ok': False, 'error': '需要 JSON 请求'}), 400
    if request.is_json:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({'ok': False, 'error': '请求参数必须为 JSON 对象'}), 400
        if _contains_nonfinite(data):
            return jsonify({'ok': False, 'error': '数值参数必须为有限数值'}), 400
    if (state.headless_server_mode and not token and not lan
            and request.path != '/api/stop' and not state._saved_config.get('server_auth_disabled')):
        cookie = state.get_server_auth_token()
        if not (cookie and equal(request.cookies.get('pt_auth', ''), cookie)):
            return jsonify({'ok': False, 'error': '访问被拒绝: 请在浏览器打开工具首页获取会话后重试'}), 401
    return None


def issue_cookie(response, state):
    meeting_value = g.get('_powertest_meeting_cookie')
    if (meeting_value and 200 <= response.status_code < 400
            and request.path != '/meeting/logout' and not request.path.startswith(('/assets/', '/js/'))):
        _set_meeting_cookie(response, meeting_value)
    value = g.get('_powertest_session_cookie')
    explicit_session_cookie = any(header.split('=', 1)[0].strip() == SESSION_COOKIE
                                  for header in response.headers.getlist('Set-Cookie'))
    # policy.after_request makes JavaScript/CSS public-cacheable. Keep private
    # session headers off those responses and built assets; pages/API/SSE renew.
    content_type = response.content_type or ''
    static_response = (request.path.startswith(('/assets/', '/js/'))
                       or 'javascript' in content_type or 'text/css' in content_type)
    if (value and 200 <= response.status_code < 400 and request.path != '/logout'
            and not explicit_session_cookie and not static_response):
        # Keep the signed value: parallel HTTP/SSE requests renew retention
        # without racing to replace one another's login credentials.
        _set_session_cookie(response, value)
    if (state.headless_server_mode and not deployment_token(state)
            and not state._saved_config.get('server_auth_disabled')
            and response.mimetype == 'text/html'
            and not any('pt_auth=' in header for header in response.headers.getlist('Set-Cookie'))):
        token = state.get_server_auth_token()
        if token:
            response.set_cookie('pt_auth', token, httponly=True, samesite='Lax')
    return response
