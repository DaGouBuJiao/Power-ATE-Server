"""Independent energy-efficiency routes sharing the established task lifecycle."""
import copy

from flask import jsonify, request

from src.services.runtime import get_services
from src.services.energy_efficiency import KIND, prepare_energy_efficiency, assess_saved_records
from .common import bp, _abort_begin


@bp.route('/api/energy_efficiency/standards', methods=['GET'])
def energy_efficiency_standards():
    from src.domain.energy_efficiency import list_energy_efficiency_standards
    return jsonify({'ok': True, 'standards': list_energy_efficiency_standards()})


@bp.route('/api/energy_efficiency/plan', methods=['POST'])
def energy_efficiency_plan():
    config, plan = prepare_energy_efficiency(request.get_json(silent=True))
    return jsonify({'ok': True, 'plan': plan, 'total': config['total'],
                    'vf_count': len(config['vf_groups'])})


@bp.route('/api/run/energy_efficiency', methods=['POST'])
def run_energy_efficiency():
    config, plan = prepare_energy_efficiency(request.get_json(silent=True))
    result, _ = get_services().tasks.start(KIND, config)
    if not result.accepted:
        return _abort_begin(result)
    return jsonify({'ok': True, 'test_type': KIND, 'total': config['total'],
                    'vf_count': len(config['vf_groups']), 'plan': plan, 'task': result.task})


@bp.route('/api/energy_efficiency/continue_no_load', methods=['POST'])
def continue_energy_no_load():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {'source_run_id'}:
        raise ValueError('补测空载只接受服务器现有记录的 source_run_id')
    result, _ = get_services().tasks.continue_energy_no_load(data['source_run_id'])
    if not result.accepted:
        return _abort_begin(result)
    return jsonify({'ok': True, 'test_type': KIND, 'source_run_id': data['source_run_id'],
                    'task': result.task})


@bp.route('/api/energy_efficiency/records', methods=['GET'])
def energy_efficiency_records():
    services = get_services()
    records = services.records.snapshot(KIND)
    getter = getattr(services.state, 'get_last_params', None)
    params = copy.deepcopy(getter(KIND)) if callable(getter) else {}
    return jsonify({'ok': True, 'test_type': KIND, 'records': records,
                    'count': len(records), 'total': len(records), 'params': params})


@bp.route('/api/energy_efficiency/clear', methods=['POST'])
def clear_energy_efficiency():
    from src.api.bp_new_tests import _clear_records
    return _clear_records(KIND)


@bp.route('/api/energy_efficiency/assessment', methods=['GET'])
def energy_efficiency_assessment():
    records = get_services().records.snapshot(KIND)
    return jsonify({'ok': True, 'assessment': assess_saved_records(records)})


@bp.route('/api/energy_efficiency/no_load_checkpoint', methods=['GET'])
def energy_no_load_checkpoint():
    from src.services.energy_efficiency import no_load_checkpoint_snapshot
    return jsonify({'ok': True, **no_load_checkpoint_snapshot(get_services().engine)})


@bp.route('/api/energy_efficiency/no_load_checkpoint/confirm', methods=['POST'])
def confirm_energy_no_load_checkpoint():
    from src.services.energy_efficiency import confirm_no_load_checkpoint, NoLoadCheckpointRejected
    data = request.get_json(silent=True)
    if (not isinstance(data, dict) or set(data) != {'run_id', 'checkpoint_id', 'disconnected'}
            or data.get('disconnected') is not True
            or any(not isinstance(data.get(key), str) or not data[key].strip() or len(data[key]) > 128
                   for key in ('run_id', 'checkpoint_id'))):
        raise ValueError('必须提交当前run_id、checkpoint_id并明确确认disconnected=true')
    try:
        checkpoint = confirm_no_load_checkpoint(get_services().engine, data['run_id'], data['checkpoint_id'])
    except NoLoadCheckpointRejected as error:
        return jsonify({'ok': False, 'code': error.code, 'error': str(error)}), 409
    return jsonify({'ok': True, 'accepted': True, 'checkpoint': checkpoint})
