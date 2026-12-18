"""Common HTTP adapter."""
from flask import g, jsonify
from src.services.runtime import state as st, get_services
from flask import Blueprint
bp = Blueprint("test", __name__)


def _try_begin_test(clear_lock=None, clear_records=None):
    if st.check_test_busy():
        return _abort_begin(), None
    return None, None


def _abort_begin(result=None):
    if result is None:
        result = g.pop('_test_start_rejection', None)
    reason = getattr(result, 'message', '') or getattr(result, 'reason', '')
    if not reason or reason == 'busy':
        reason = '另一个测试正在运行或收尾，请等待完成后再启动'
    return jsonify({'ok': False, 'code': 'busy', 'error': reason,
                    'task': get_services().task_snapshot()}), 409


def _launch_test(kind, config):
    result, _ = get_services().tasks.start(kind, config)
    if not result.accepted:
        g._test_start_rejection = result
    return result.accepted


def _launch_recipe(kind, config, steps):
    result, actual_steps = get_services().tasks.start(kind, config, recipe=True, steps=steps)
    if not result.accepted:
        g._test_start_rejection = result
    return actual_steps if result.accepted else False


@bp.errorhandler(ValueError)
@bp.errorhandler(TypeError)
@bp.errorhandler(OverflowError)
def invalid_test_parameters(error):
    return jsonify({'ok': False, 'error': str(error)}), 400

