"""HTTP adapter for standalone input-current harmonic measurements."""
from flask import jsonify, request

from src.api.bp_new_tests import _clear_records
from src.domain.harmonics import parse_harmonics_parameters
from src.services.runtime import get_services
from .common import bp, _abort_begin


@bp.route('/api/run/harmonics', methods=['POST'])
def api_run_harmonics():
    config = parse_harmonics_parameters(request.get_json(silent=True))
    result, _ = get_services().tasks.start('harmonics', config)
    if not result.accepted:
        return _abort_begin(result)
    return jsonify({'ok': True, 'test_type': 'harmonics', 'total': config['total'],
                    'task': result.task})


@bp.route('/api/harmonics/records', methods=['GET'])
def harmonics_records():
    services = get_services()
    records = services.records.snapshot('harmonics')
    return jsonify({'ok': True, 'test_type': 'harmonics', 'records': records,
                    'count': len(records), 'total': len(records),
                    'params': services.state.get_last_params('harmonics')})


@bp.route('/api/harmonics/clear', methods=['POST'])
def clear_harmonics():
    return _clear_records('harmonics')
