"""Dynamic HTTP adapter; validation never silently drops a requested point."""
from flask import request, jsonify
from src.domain.single_test_parameters import parse_dynamic_parameters
from src.services.runtime import state as st
from .common import bp, _try_begin_test, _abort_begin, _launch_test


@bp.route('/api/run/dynamic', methods=['POST'])
def api_run_dynamic():
    err, _ = _try_begin_test()
    if err:
        return err
    config = parse_dynamic_parameters(request.get_json(silent=True))
    groups = config['vf_groups']
    total = len(groups) * len(config['pd_v_list'])
    st._log_access('RUN_DYNAMIC', 'vf=%d points=%d freq=%.1fHz' % (len(groups), total, config['freq_hz']))
    if _launch_test('dynamic', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'total': total, 'vf_count': len(groups)})

