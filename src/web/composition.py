"""The single HTTP/WebSocket composition shared by desktop and Linux entrypoints."""
import importlib
from functools import partial, update_wrapper

from src.web.route_table import ROUTES
from src.web.runtime import WebRuntime


def install_routes(app, runtime=None):
    from src.web.auth import install_auth_routes
    install_auth_routes(app, app.extensions['powertest.services'].state)
    runtime = runtime or WebRuntime(app.extensions['powertest.services'], app.template_folder)
    app.extensions['powertest.web_runtime'] = runtime
    aliases = {}
    for module, name, endpoints, error_code, hook in ROUTES:
        function = getattr(importlib.import_module('src.web.' + module), name)
        callback = update_wrapper(partial(function, runtime), function)
        aliases[name] = callback
        setattr(runtime, name, callback)
        for path, methods in endpoints:
            app.add_url_rule(path, name, callback, methods=methods)
        if error_code is not None:
            app.register_error_handler(error_code, callback)
        if hook:
            getattr(app, hook)(callback)
    app.extensions['powertest.routes'] = aliases

    from flask_sock import Sock
    from src.realtime.ws_server import handle_ws
    sock = Sock(app)
    sock.route('/ws')(handle_ws)
    app.extensions['powertest.sock'] = sock
