"""Stop HTTP adapter."""
from flask import jsonify
from src.services.runtime import state as st, get_services
from .common import bp


@bp.route('/api/stop', methods=['POST'])
def api_stop():
    # stop_test only requests cancellation. The worker owns the final OFF /
    # health-check cleanup and resets status through _on_done when it finishes.
    st._log_access('STOP_TEST')
    result = get_services().tasks.stop()
    return jsonify({'ok': True, 'task': result.task})

