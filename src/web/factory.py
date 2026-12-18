"""Application factory: dependency injection, adapters and HTTP policy only."""
import importlib
import os
from urllib.parse import urlsplit

from flask import Flask, Request, jsonify
from src.domain.test_types import TEST_TYPES
from src.services.runtime import ApplicationServices


BLUEPRINTS = ('new_tests', 'records', 'export', 'config', 'pd', 'scope',
              'connect', 'control', 'test', 'camera', 'ui', 'freecombo', 'plug')


PowerTestRequest = Request

def create_app(services=None, *, template_folder=None, include_builtin_routes=True, runtime=None):
    """Create an HTTP app without discovery, worker threads or native device I/O."""
    if services is None:
        from src.core import app_state
        services = ApplicationServices(app_state)
    folder = template_folder or os.path.join(services.state._RES_DIR, 'templates')
    app = Flask(__name__, template_folder=folder)
    app.extensions['powertest.services'] = services
    app.request_class = PowerTestRequest
    app.config.update(MAX_CONTENT_LENGTH=1024 * 1024, SOCK_SERVER_OPTIONS={'ping_interval': 25})
    proxy_count = int(os.environ.get('POWERTEST_TRUSTED_PROXY_COUNT', '0'))
    if proxy_count < 0:
        raise ValueError('POWERTEST_TRUSTED_PROXY_COUNT must be nonnegative')
    if proxy_count:
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxy_count, x_proto=proxy_count,
                               x_host=proxy_count, x_prefix=proxy_count)
    external_url = os.environ.get('POWERTEST_EXTERNAL_URL', '').rstrip('/')
    if external_url:
        external = urlsplit(external_url)
        if (external.scheme not in ('http', 'https') or not external.netloc
                or external.username or external.password or external.query or external.fragment):
            raise ValueError('POWERTEST_EXTERNAL_URL must be HTTP(S) without credentials/query/fragment')
        app.config['PREFERRED_URL_SCHEME'] = external.scheme
    for name in BLUEPRINTS:
        module = importlib.import_module('src.api.bp_' + name)
        app.register_blueprint(module.bp)

    @app.get('/api/capabilities')
    def capabilities():
        return jsonify({'ok': True, 'schema_version': 1, 'tests': [
            {'id': item.id, 'label': item.label, 'run_path': item.run_path,
             'records_path': item.records_path, 'event': item.event,
             'export_path': '/api/export/xlsx?test_type=' + item.id}
            for item in TEST_TYPES if item.id != 'waveform']})

    if include_builtin_routes:
        from src.web.composition import install_routes
        install_routes(app, runtime)
    return app


