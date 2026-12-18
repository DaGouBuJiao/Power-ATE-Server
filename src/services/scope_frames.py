"""Application-owned scope frames; a worker captures its state before starting."""
import threading
import time


class ScopeFrameService:
    _app_scoped = True

    def __init__(self, state, encode, *, target_interval=1.5, test_interval=3.0):
        self.state = state
        self.encode = encode
        self.target_interval = target_interval
        self.test_interval = test_interval
        self._stream_lock = threading.RLock()
        self._screenshot_lock = threading.Lock()
        self._producer_thread = None
        self._producer_stop = threading.Event()
        self._closed = False
        self._active_conns = 0
        self._sse_viewers = 0
        self._broadcast_frame = None
        self._broadcast_mime = 'image/jpeg'
        self._broadcast_seq = 0

    def _ensure_producer(self):
        with self._stream_lock:
            if self._closed:
                return False
            if self._producer_thread is not None and self._producer_thread.is_alive():
                return True
            self._producer_thread = threading.Thread(target=self._run, daemon=True, name='scope-frames')
            try:
                self._producer_thread.start()
            except Exception:
                self._producer_thread = None
                raise
            return True

    def _run(self):
        while not self._producer_stop.is_set():
            with self._stream_lock:
                watching = self._active_conns > 0 or self._sse_viewers > 0
            if not watching or not self.state.scope_connected:
                self._producer_stop.wait(0.1)
                continue
            interval = self.test_interval if self.state.test_running else self.target_interval
            started = time.monotonic()
            try:
                with self._screenshot_lock:
                    if self._producer_stop.is_set():
                        break
                    data = self.state.engine.scope.get_screenshot()
                if data and len(data) > 100:
                    frame, mime = self.encode(data)
                    with self._stream_lock:
                        if not self._producer_stop.is_set():
                            self._broadcast_frame, self._broadcast_mime = frame, mime
                            self._broadcast_seq += 1
            except Exception:
                pass  # One failed capture does not terminate the service.
            self._producer_stop.wait(max(0, interval - (time.monotonic() - started)))

    def begin_shutdown(self):
        with self._stream_lock:
            self._closed = True
            self._sse_viewers = 0
            self._producer_stop.set()

    def stop_producer(self):
        self.begin_shutdown()
        thread = self._producer_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=6)
        return thread is None or not thread.is_alive()
