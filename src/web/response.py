"""Response caching and compression shared by every application instance."""
import gzip
from flask import request


def compress(response, min_size=500, level=6):
    mime = (response.content_type or '').split(';')[0]
    opt_in = response.headers.get('X-Gzip-Ok') == '1'
    if (mime == 'text/event-stream' or not 200 <= response.status_code < 300
            or response.headers.get('Content-Encoding')
            or 'gzip' not in request.headers.get('Accept-Encoding', '')
            or request.headers.get('Range')
            or not (opt_in or mime.startswith('text/') or 'json' in mime or 'javascript' in mime)):
        return response
    try:
        data = response.get_data()
    except RuntimeError:
        data = b''.join(response.response)
        response.direct_passthrough = False
        response.set_data(data)
    if len(data) < min_size:
        return response
    encoded = gzip.compress(data, compresslevel=5 if opt_in else level)
    if len(encoded) >= len(data):
        return response
    response.set_data(encoded)
    response.headers['Content-Encoding'] = 'gzip'
    response.headers['X-Payload-Length'] = str(len(data))
    response.headers.pop('X-Gzip-Ok', None)
    response.vary.add('Accept-Encoding')
    for header in ('ETag', 'Last-Modified', 'Accept-Ranges'):
        response.headers.pop(header, None)
    return response


def cache_policy(response):
    if response.mimetype == 'text/html':
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    elif response.is_json:
        response.headers['Cache-Control'] = 'no-cache, no-store'
    elif 'javascript' in response.mimetype or response.mimetype == 'text/css':
        response.headers['Cache-Control'] = 'public, max-age=60'
    return response
