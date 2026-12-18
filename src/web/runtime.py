"""Web-only metrics, stream leases and shutdown state, without startup I/O."""
import os
import time
import threading


class WebRuntime:
    def __init__(self, services, template_folder):
        from src.api import bp_camera, bp_scope
        from src.utils.logger import log
        from src.web.auth import deployment_token
        from src.web.response import compress
        from src.services.scope_frames import ScopeFrameService

        self._BASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        self._VUE_DIST = os.path.join(template_folder, 'dist')
        self._start_time = time.time()
        self._request_count = 0
        self._request_count_lock = threading.Lock()
        self._slow_requests = []
        self._slow_lock = threading.Lock()
        self._SLOW_MAX = 50
        self._waitress_server_ref = [None]
        self._shutdown_event = threading.Event()
        self._runtime_started = False
        self._frame_viewers = {}
        self._frame_viewers_lock = threading.Lock()
        self._frame_last_sweep = 0.0
        self._FRAME_LEASE_TTL = 90.0
        self._FRAME_SWEEP_INTERVAL = 30.0
        self._SSE_MAX_CLIENTS = 24
        self._SSE_FRAME_POLL = 0.1
        self._SSE_FRAME_KEEPALIVE = 1.5
        self._cam_mod = bp_camera
        self._scope_mod = ScopeFrameService(services.state, bp_scope._process_scope_frame,
                                           target_interval=bp_scope.TARGET_INTERVAL,
                                           test_interval=bp_scope.TEST_INTERVAL)
        self._scope_diagnostics = getattr(services, 'scope_diagnostics', None)
        self._log = log
        self.dsh_sidecar = None
        self.DSH_ENABLED = False
        self._deployment_auth_token = lambda: deployment_token(services.state)
        self._gzip_if_supported = compress

    def begin_shutdown(self):
        self._shutdown_event.set()
        self._scope_mod.begin_shutdown()
        if self._scope_diagnostics is not None:
            self._scope_diagnostics.begin_shutdown()

    def close(self):
        self.begin_shutdown()
        with self._frame_viewers_lock:
            self._frame_viewers.clear()
        frames_stopped = self._scope_mod.stop_producer()
        diagnostics_stopped = (self._scope_diagnostics is None
                               or self._scope_diagnostics.stop_export())
        return frames_stopped and diagnostics_stopped
