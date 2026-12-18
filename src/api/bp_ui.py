# -*- coding: utf-8 -*-
"""共享 UI 状态和参数快照；旧控制权端点仅供覆盖升级兼容。"""
from flask import Blueprint, request, jsonify

from src.services.runtime import state as st

bp = Blueprint('ui', __name__)

@bp.route('/api/ui/state', methods=['GET', 'POST'])
def api_ui_state():
    if request.method == 'GET':
        return jsonify({'ok': True, 'state': st.get_ui_state()})
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({'ok': False, 'error': '请求参数必须为 JSON 对象'}), 400
    key = data.get('key')
    if not isinstance(key, str) or not key:
        return jsonify({'ok': False, 'error': 'key 为空'}), 400
    if len(key) > 128:
        return jsonify({'ok': False, 'error': 'key 超长(<=128)'}), 400
    if 'value' not in data:
        return jsonify({'ok': False, 'error': '缺少 value'}), 400
    client_id = str(data.get('client_id') or '')[:64]
    st.set_ui_state(key, data['value'], client_id)
    return jsonify({'ok': True})


@bp.route('/api/ui/owner', methods=['GET', 'POST'])
def api_ui_owner():
    # Authentication and same-origin admission still run globally. No lease,
    # implicit acquisition or ui_owner event is created for legacy clients.
    return jsonify({'ok': True, 'owner': None, 'ownership_required': False, 'deprecated': True})


@bp.route('/api/ui/owner/release', methods=['POST'])
def api_ui_owner_release():
    return jsonify({'ok': True, 'owner': None, 'ownership_required': False, 'deprecated': True})


@bp.route('/api/ui/params', methods=['GET'])
def api_ui_params():
    test_type = request.args.get('test_type', '')
    params = st.get_last_params(test_type) if test_type else None
    if params is None:
        return jsonify({'ok': False, 'error': '无参数快照'}), 404
    return jsonify({'ok': True, 'params': params})
