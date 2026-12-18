"""Ripple HTTP adapter; all measurement parameters use the pure contract."""
from flask import request, jsonify
from src.domain.single_test_parameters import parse_ripple_parameters
from src.services.runtime import state as st
from .common import bp, _try_begin_test, _abort_begin, _launch_test


@bp.route('/api/run/ripple', methods=['POST'])
def api_run_ripple():
    err, _ = _try_begin_test()
    if err:
        return err
    config = parse_ripple_parameters(request.get_json(silent=True))
    groups = config['vf_groups']
    total = len(groups) * (sum(len(row['currents']) for row in config['pd_groups']) if config['pd_groups']
                           else sum(map(len, config['test_currents'].values())))
    st._log_access('RUN_RIPPLE', 'vf=%d points=%d' % (len(groups), total))
    if _launch_test('ripple', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'total': total, 'vf_count': len(groups)})

