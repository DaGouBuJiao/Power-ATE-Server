"""Efficiency HTTP adapter; validation precedes the shared start transaction."""
from flask import request, jsonify
from src.services.runtime import state as st
from .common import bp, _abort_begin, _launch_test
from .efficiency_parameters import parse_efficiency_parameters


@bp.route('/api/run', methods=['POST'])
def api_run():
    if st.test_running:
        return _abort_begin()
    config = parse_efficiency_parameters(request.get_json(silent=True))
    if _launch_test('efficiency', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'total': config['total'], 'vf_count': len(config['vf_groups'])})
