"""Public efficiency-flow compatibility boundary and a single cleanup request."""
import datetime

from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from .commands import _TestStopped
from .efficiency_plan import build_efficiency_plan
from .efficiency_run import EfficiencyRun
from .efficiency_setup import is_protected, ramp_current, read_protection_voltage, recover_pd
from .artifacts import _perf


class EfficiencyFlow:
    def _test_loop(self, cfg):
        owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'eff-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            owns_run_id = True
            _elog('[效率] 本次运行关联 id: %s' % self._run_id)
        run = None
        errors = 0
        cancelled = False
        previous = {name: getattr(self, name, None) for name in
                    ('_meas_paused', '_thd_pf_flag', '_skip_thd_pf', '_skip_no_load_chk', '_meas_interval')}
        try:
            points = () if cfg.get('energy_multiport') else build_efficiency_plan(cfg)
            self._meas_paused = True
            self._thd_pf_flag = bool(cfg.get('use_thd_pf', True))
            self._skip_thd_pf = bool(cfg.get('fast_mode', False))
            self._skip_no_load_chk = bool(cfg.get('fast_mode', False))
            if cfg.get('energy_multiport'):
                from .energy_multiport import MultiportEnergyRun
                run = MultiportEnergyRun(self, cfg)
            elif cfg.get('test_profile') == 'energy_efficiency':
                from .energy_no_load import EnergyEfficiencyRun, build_no_load_points
                run = EnergyEfficiencyRun(self, cfg, points, build_no_load_points(cfg, len(points)))
            else:
                run = EfficiencyRun(self, cfg, points)
            if cfg.get('test_profile') == 'energy_efficiency' and cfg.get('energy_no_load_only') is True:
                continuation = dict(cfg['energy_continuation'], task_id=get_run_id(),
                                    started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))
                run.config['energy_continuation'] = continuation
                run.processed.update(cfg['energy_completed_points'])
                run.execution_order = cfg['energy_execution_order']
                self._emit('progress', len(run.processed), run.total_points)
                self._emit('status', '保留已完成的带载记录，仅补测剩余空载工况')
                run.execute_no_load()
            else:
                run.execute()
        except _TestStopped:
            cancelled = True
        except Exception as error:
            errors += 1
            self._emit('error', '效率流程终止', '%s: %s' % (type(error).__name__, error))
        finally:
            try:
                if run is not None and (not cancelled or cfg.get('energy_multiport')):
                    errors += run.finalize_failures()
                if run is not None:
                    try:
                        path = _perf.save()
                        if path:
                            self._emit('status', '[性能分析] 已保存: %s' % path)
                    except Exception as error:
                        self._emit('status', '[诊断提示] 性能日志保存失败: %s' % error)
            finally:
                try:
                    # Active RunSession: request once; lifecycle owns actual OFF/zero.
                    self._test_cleanup(bool(cfg.get('use_pd')), errors)
                finally:
                    for name, value in previous.items():
                        session = getattr(self, '_task', None)
                        if (name == '_meas_paused' and getattr(self, '_task_active', False)
                                and getattr(session, 'output_detached', False)):
                            self._meas_paused = True
                            continue
                        if value is not None:
                            setattr(self, name, value)
                    if owns_run_id:
                        clear_run_id()

    def _eff_read_vout_safe(self):
        return read_protection_voltage(self)

    def _eff_is_protected(self, target_v):
        return is_protected(self, target_v)

    def _eff_ramp_current(self, target):
        return ramp_current(self, target)

    def _eff_recover_pd(self, pd_v, ac_v, ac_f):
        return recover_pd(self, pd_v, ac_v, ac_f)

    @staticmethod
    def export_csv(path, headers, data):
        from src.utils.file_helper import export_csv as _export_csv
        _export_csv(path, headers, data)
