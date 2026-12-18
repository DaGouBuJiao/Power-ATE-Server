"""Shared admission for existing connection/control HTTP adapters."""
import re

from flask import current_app, g, jsonify, request

from src.services.manual_instruments import ManualInstrumentService, ManualOperationBusy
from src.services.runtime import get_services


_ID = re.compile(r'[0-9a-f]{32}\Z')
_CONNECT_READER_WAIT_S = 12.0


def install_manual_access(blueprint, *, serial_gets=(), excluded_paths=()):
    """Reserve through response construction; no PD flag changes for generic I/O."""
    key = '_manual_access_' + blueprint.name

    @blueprint.before_request
    def reserve_access():
        if request.path in excluded_paths:
            return None
        if request.method != 'POST' and request.path not in serial_gets:
            return None
        data = request.get_json(silent=True) if request.method == 'POST' else {}
        if request.method == 'POST':
            if data is None:
                if request.get_data(cache=True).strip():
                    return jsonify({'ok': False, 'error': '请求参数必须为有效 JSON 对象'}), 400
                data = {}
            if not isinstance(data, dict):
                return jsonify({'ok': False, 'error': '请求参数必须为 JSON 对象'}), 400
        operation_id = request.headers.get('X-Operation-ID', data.get('operation_id'))
        if operation_id is not None and (not isinstance(operation_id, str) or not _ID.fullmatch(operation_id)):
            return jsonify({'ok': False, 'error': 'operation_id 必须为 32 位小写十六进制字符串'}), 400
        services = get_services()
        manual = getattr(services, 'manual', None) or ManualInstrumentService(services.state)
        try:
            options = {'cancellable': False}
            if request.method == 'POST' and request.path == '/api/connect':
                options['wait_for_readers_s'] = _CONNECT_READER_WAIT_S
            reservation = manual.reserve(request.path, operation_id, **options)
        except ManualOperationBusy as exc:
            return jsonify({'ok': False, 'error': str(exc)}), 409
        setattr(g, key, (manual, reservation['id']))
        return None

    @blueprint.after_request
    def release_access(response):
        entry = g.pop(key, None)
        if entry is None:
            return response
        manual, operation_id = entry
        body = response.get_json(silent=True)
        body = body if isinstance(body, dict) else {'ok': response.status_code < 400}
        if response.status_code >= 400:
            body['ok'] = False
            body.setdefault('error', '仪器操作失败 (HTTP %s)' % response.status_code)
        snapshot, body, _ = manual.finish(operation_id, body, response.status_code)
        if response.is_json:
            body.update(operation_id=operation_id, state=snapshot['state'])
            response.set_data(current_app.json.dumps(body))
        return response

    @blueprint.teardown_request
    def release_after_exception(error):
        entry = g.pop(key, None)
        if entry is not None:
            manual, operation_id = entry
            manual.finish(operation_id, {'ok': False, 'error': '仪器操作异常: %s' % error}, 500)
