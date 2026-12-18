"""Linux HTTP/WebSocket server with exactly one instrument-owning worker.

Gunicorn's threaded worker exposes the socket required by Flask-Sock without
monkey-patching the threading/serial primitives used by instrument drivers.
"""
import os


def _server_binds(host, port, environment):
    """Keep the public tunnel on an optional loopback-only socket."""
    primary = "[%s]:%d" % (host, port) if ":" in host else "%s:%d" % (host, port)
    proxy_port = environment.get('POWERTEST_AUTH_PROXY_PORT', '')
    if not proxy_port:
        return primary
    if (not proxy_port.isascii() or not proxy_port.isdecimal()
            or not 1 <= int(proxy_port) <= 65535):
        raise ValueError('POWERTEST_AUTH_PROXY_PORT must be a port from 1 to 65535')
    tunnel = '127.0.0.1:%d' % int(proxy_port)
    if tunnel == primary:
        raise ValueError('Public tunnel listener must be distinct from the primary listener')
    if host in ('0.0.0.0', '::') and int(proxy_port) == port:
        raise ValueError('Public tunnel listener conflicts with the primary listener')
    return [primary, tunnel]


def run_server(app, host, port, on_start, on_shutdown, on_stop_accepting=None):
    """Serve until SIGTERM; lifecycle callbacks run only inside the worker.

    Do not start background tasks before entering this function: Gunicorn forks
    the serving worker. In particular, the master must never own instruments or
    persist its initial copy of application configuration. on_stop_accepting
    must only notify active streams/tests to stop; device teardown belongs to
    on_shutdown after Gunicorn has drained its request threads.
    """
    if os.name == "nt":
        raise RuntimeError("Gunicorn server backend is available only on Unix")
    from gunicorn.app.base import BaseApplication
    from gunicorn.workers.gthread import ThreadWorker

    class InstrumentWorker(ThreadWorker):
        def handle_exit(self, sig, frame):
            super().handle_exit(sig, frame)
            # gthread waits for active requests before worker_exit. SSE/WS must
            # be notified now, or that wait consumes the master's entire grace
            # period and SIGKILL prevents final device/config cleanup.
            if on_stop_accepting is not None and not getattr(self, '_stop_notified', False):
                self._stop_notified = True
                try:
                    on_stop_accepting()
                except Exception:
                    self.log.exception('PowerTest stop notification failed')

    def worker_ready(worker):
        # SIGTERM can arrive after init_signals, before post_worker_init. A
        # worker that has already stopped must not acquire devices or restart
        # background producers while Gunicorn is trying to drain it.
        if not worker.alive:
            return
        on_start()

    def worker_exiting(server, worker):
        # Gunicorn also calls worker_exit in the master if a worker fails to
        # boot. Only the actual worker may release devices/save its settings.
        if os.getpid() == worker.pid:
            on_shutdown()

    def master_starting(server):
        # Gunicorn's hot reload/scale controls can overlap workers even when
        # workers=1. Instrument ownership requires a stop-before-start restart.
        def refuse_hot_change():
            server.log.warning("Live worker scaling/reload disabled; use systemctl restart powertest")

        for handler in ("handle_ttin", "handle_ttou", "handle_hup", "handle_usr2"):
            setattr(server, handler, refuse_hot_change)

    class InstrumentApplication(BaseApplication):
        def load_config(self):
            bind = _server_binds(host, port, os.environ)
            settings = {
                "bind": bind,
                "workers": 1,
                "worker_class": InstrumentWorker,
                "threads": 32,
                "preload_app": False,
                "timeout": 120,
                "graceful_timeout": 60,
                "keepalive": 5,
                "accesslog": None,
                "errorlog": "-",
                "forwarded_allow_ips": "",
                "proxy_protocol": False,
                "on_starting": master_starting,
                "post_worker_init": worker_ready,
                "worker_exit": worker_exiting,
            }
            # Gunicorn 26 adds a control API that can scale/reload workers
            # independently of the signal handlers above. Older versions have
            # no such setting. Neither path may create overlapping owners.
            if 'control_socket_disable' in getattr(self.cfg, 'settings', {}):
                settings['control_socket_disable'] = True
            # Ignore GUNICORN_CMD_ARGS: increasing worker count would create
            # competing owners of the same USB/serial devices and test state.
            for name, value in settings.items():
                self.cfg.set(name, value)

        def load(self):
            return app

    InstrumentApplication().run()
