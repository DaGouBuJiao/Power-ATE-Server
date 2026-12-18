"""Legacy waveform URLs share the complete native test-case configuration."""
from flask import request, jsonify
from src.services.runtime import state as st
from src.domain.test_case_configs import parse_test_case_config
from src.domain.test_types import BY_ID
from .common import bp, _try_begin_test, _abort_begin, _launch_test


def _parse_load_points(data, rated_current):
    """Compatibility export with the same strict native-case parser."""
    return parse_test_case_config('short', dict(data, rated_current=rated_current))['load_points']


def _run_case_route(kind):
    if st.test_running:
        return jsonify({'ok': False, 'error': '测试已在运行中'}), 409
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({'ok': False, 'error': '缺少测试参数（必须为对象）'}), 400
    try:
        config = parse_test_case_config(kind, data)
    except (TypeError, ValueError, OverflowError) as error:
        return jsonify({'ok': False, 'error': str(error)}), 400
    spec = BY_ID[kind]
    error, _commit = _try_begin_test(getattr(st, spec.lock), getattr(st, spec.records))
    if error:
        return error
    st._log_access('RUN_' + kind.upper(), 'points=%d mode=%s' % (
        config['total'], 'PD' if config.get('use_pd') else '适配器'))
    if _launch_test(kind, config) is False:
        return _abort_begin()
    return jsonify({'ok': True, 'total': config['total']})


@bp.route('/api/run/short', methods=['POST'])
def api_run_short():
    return _run_case_route('short')


@bp.route('/api/run/primary_vds', methods=['POST'])
def api_run_primary_vds():
    return _run_vds_route('primary')


@bp.route('/api/run/secondary_vds', methods=['POST'])
def api_run_secondary_vds():
    return _run_vds_route('secondary')


def _run_vds_route(kind):
    return _run_case_route('vds_' + kind)


@bp.route('/api/run/zvs', methods=['POST'])
def api_run_zvs():
    return _run_case_route('zvs')


@bp.route('/api/run/cs', methods=['POST'])
def api_run_cs():
    return _run_case_route('cs')
