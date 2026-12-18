"""Ripple workflow facade; acquisition and point retries have one execution path."""
import datetime
from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from .waveform_run import run_waveform_test


class RippleFlow:
    def _ripple_test_loop(self, cfg):
        owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'rip-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            set_run_id(self._run_id)
            owns_run_id = True
            _elog('[纹波] 本次运行关联 id: %s' % self._run_id)
        try:
            run_waveform_test(self, 'ripple', cfg)
        finally:
            if owns_run_id:
                clear_run_id()
