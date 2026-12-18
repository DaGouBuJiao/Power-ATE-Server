"""Aging facade preserving run identity and canonical lifecycle ownership."""
import datetime
import inspect
import os

from src.runtime_paths import state_path, ensure_parent
from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from .aging_run import AgingRun, verify_loaded
from .commands import _TestStopped
from .failures import ReportedFailure
from .artifacts import _PROJECT_ROOT
from .single_io import check_running


class AgingFlow:
    def _configure_aging_meter(self, cfg):
        """Apply requested serial settings before the task's first connection."""
        from .aging_run import AgingOptions
        options = AgingOptions.from_config(cfg)
        meter = self.temp_meter
        requested = cfg.get('port') or None
        previous = getattr(self, '_aging_meter_settings',
                           (getattr(meter, 'port', None) if requested else None,
                            getattr(meter, 'baud', options.baud),
                            getattr(meter, 'num_channels', len(options.names))))
        desired = (requested, options.baud, len(options.names))
        changed = previous != desired
        # Auto-discovery stores a real port in the driver. Preserve it when the
        # user's selection remains Auto; an explicit port change forces reopen.
        if requested or previous[0] or not getattr(meter, '_connected', False):
            meter.port = requested
        meter.baud, meter.num_channels = options.baud, len(options.names)
        self._aging_meter_settings = desired
        return changed

    def _aging_connect_meter(self, force=False):
        """Connect synchronously in the owning worker; cancellation closes late success."""
        check_running(self)
        manager = getattr(self, 'conn_mgr', None)
        connect = (getattr(manager, 'connect_one')
                   if inspect.getattr_static(manager, 'connect_one', None) is not None else None)
        if callable(connect):
            ok, info = connect('SHX', force=force)
        else:
            if force:
                self.temp_meter.disconnect()
            ok, info = self.temp_meter.connect()
        try:
            check_running(self)
        except (_TestStopped, TimeoutError):
            self._aging_disconnect_meter()
            raise
        return ok, info

    def _aging_disconnect_meter(self):
        manager = getattr(self, 'conn_mgr', None)
        close = (getattr(manager, 'disconnect_one')
                 if inspect.getattr_static(manager, 'disconnect_one', None) is not None else None)
        if callable(close):
            return close('SHX')
        meter = getattr(self, 'temp_meter', None)
        return meter.disconnect() is not False if meter is not None else True

    def _aging_test_loop(self, cfg):
        owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'aging-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            owns_run_id = True
            try:
                path = state_path('.aging_run_id', legacy=os.path.join(_PROJECT_ROOT, '.aging_run_id'))
                with open(ensure_parent(path), 'w', encoding='utf-8') as stream:
                    stream.write(self._run_id)
            except OSError as exc:
                _elog('[老化] 运行标识文件写入失败: %s' % exc)
        _elog('[老化] 本次运行关联 id: %s' % get_run_id())
        runner, errors = None, 0
        try:
            runner = AgingRun(self, cfg)
            runner.run()
        except _TestStopped:
            self._emit('status', '[老化温度] 测试已停止')
        except ReportedFailure as exc:
            self._emit('status', '[老化温度] %s' % exc)
        except Exception as exc:
            errors += 1
            self._emit('error', '老化测试失败', str(exc))
            _elog('[老化] 测试失败: %s' % exc)
        finally:
            errors += runner.errors if runner is not None else 0
            samples = runner.sample_count if runner is not None else 0
            if not getattr(self, '_task_active', False):
                try:
                    if self._aging_disconnect_meter() is False:
                        raise RuntimeError('温度仪断开未确认')
                except Exception as exc:
                    errors += 1
                    self._emit('error', '老化温度仪断开失败', str(exc))
            self._emit('status', '[老化温度] 测试结束，共采样%d次，失败%d次' % (samples, errors))
            _elog('[老化] 测试结束: 采样%d次, 失败%d次' % (samples, errors))
            self.running = False
            # Active sessions own all OFF/disconnect/done work. A direct legacy
            # temperature observer has no source/load workload to clean up.
            try:
                workload_configured = isinstance(cfg, dict) and bool(cfg.get('vf_groups'))
                if getattr(self, '_task_active', False) or workload_configured:
                    self._test_cleanup(bool(cfg.get('use_pd')) if isinstance(cfg, dict) else False, errors)
                else:
                    self._resume_all_health_checks()
                    self._emit('done', {'errors': errors})
            finally:
                if owns_run_id:
                    clear_run_id()

    def _aging_verify_loaded(self, sel_cur, timeout=10.0):
        """Require two fresh finite V/I readings near the requested current."""
        return verify_loaded(self, sel_cur, timeout,
                             tolerance_pct=getattr(self, '_aging_load_tolerance_pct', 10))
