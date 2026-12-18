"""Aging HTTP adapter with explicit sampling, watchdog and cooling settings."""
from flask import request, jsonify
from src.domain.single_test_parameters import parse_aging_parameters
from src.services.runtime import state as st
from .common import bp, _try_begin_test, _abort_begin, _launch_test


@bp.route('/api/run/aging', methods=['POST'])
def api_run_aging():
    err, _ = _try_begin_test()
    if err:
        return err
    data = request.get_json(silent=True)
    config = parse_aging_parameters({} if data is None else data)
    st._log_access('RUN_AGING', 'dur=%ds vf=%d use_pd=%s' % (
        config['duration_sec'], len(config['vf_groups']), config['use_pd']))
    if _launch_test('aging', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'duration_sec': config['duration_sec']})

