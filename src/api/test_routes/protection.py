"""Protection routes adapt validated contracts to the shared task transaction."""
from flask import request, jsonify
from src.domain.single_test_parameters import parse_ocp_parameters
from src.domain.test_case_configs import parse_test_case_config
from src.domain.protection_parameters import parse_short_power_parameters, parse_brown_parameters
from src.services.runtime import get_services
from src.services.runtime import state as st
from .common import bp, _try_begin_test, _abort_begin, _launch_test


@bp.route('/api/run/ocp', methods=['POST'])
def api_run_ocp():
    err, _ = _try_begin_test()
    if err:
        return err
    config = parse_ocp_parameters(request.get_json(silent=True))
    total = len(config['vf_groups']) * len(config['pd_v_list'])
    st._log_access('RUN_OCP', 'mode=%s proto=%s points=%d' % (
        config['test_mode'], config['fast_charge_protocol'], total))
    if _launch_test('ocp', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'total': total, 'vf_count': len(config['vf_groups'])})


@bp.route('/api/run/cpscan', methods=['POST'])
def api_run_cpscan():
    err, _ = _try_begin_test()
    if err:
        return err
    config = parse_test_case_config('cpscan', request.get_json(silent=True))
    st._log_access('RUN_CPSCAN', 'vf=%d max=%.1f step=%.4f' % (
        len(config['vf_groups']), config['max_current'], config['step_current']))
    if _launch_test('cpscan', config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'vf_count': len(config['vf_groups'])})


def _start_protection(kind, parser):
    config = parser(request.get_json(silent=True))
    result, _ = get_services().tasks.start(kind, config)
    if not result.accepted:
        return _abort_begin(result)
    return jsonify({'ok': True, 'test_type': kind, 'total': config['total'],
                    'task': result.task})


@bp.route('/api/run/short_power', methods=['POST'])
def api_run_short_power():
    return _start_protection('short_power', parse_short_power_parameters)


@bp.route('/api/run/brown', methods=['POST'])
def api_run_brown():
    return _start_protection('brown', parse_brown_parameters)


def _protection_records(kind):
    services = get_services()
    records = services.records.snapshot(kind)
    return jsonify({'ok': True, 'test_type': kind, 'records': records,
                    'count': len(records), 'total': len(records),
                    'params': services.state.get_last_params(kind)})


@bp.route('/api/short_power/records', methods=['GET'])
def short_power_records():
    return _protection_records('short_power')


@bp.route('/api/brown/records', methods=['GET'])
def brown_records():
    return _protection_records('brown')


@bp.route('/api/short_power/clear', methods=['POST'])
def clear_short_power():
    from src.api.bp_new_tests import _clear_records
    return _clear_records('short_power')


@bp.route('/api/brown/clear', methods=['POST'])
def clear_brown():
    from src.api.bp_new_tests import _clear_records
    return _clear_records('brown')

