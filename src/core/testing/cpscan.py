"""Constant-power scan, also usable as an owned FreeCombo case."""
import datetime
import time
from decimal import Decimal

from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from .commands import _TestStopped, _run_test_command, _run_test_measure
from .failures import report_failure
from .test_cases import (case_sleep, check_case_stop, finish_case_flow,
                         finite_measurement, emit_native_record, emit_point_failure)


def _group_off(engine):
    """A failed OFF must not permit switching to the next AC group."""
    ok = True
    for label, operation, args in (
        ('负载电流归零', engine.load.set_current, (0,)),
        ('负载输出关闭', engine.load.set_output, (False,)),
        ('AC 输出关闭', engine.ac.set_output, (False,)),
    ):
        try:
            _run_test_command(engine, operation, *args, energize=False)
        except Exception as error:
            ok = False
            report_failure(engine, '恒功率扫描 ' + label + '失败',
                           '%s: %s' % (type(error).__name__, error), phase='cleanup')
    return ok


def _read_pair(engine):
    last = None
    for attempt in range(3):
        check_case_stop(engine)
        try:
            vi = _run_test_measure(engine, engine.load.read_vi)
            if not isinstance(vi, (tuple, list)) or len(vi) < 2:
                raise ValueError('read_vi 未返回电压、电流对')
            voltage = finite_measurement(vi[0], '负载电压')
            current = finite_measurement(vi[1], '负载电流')
            return voltage, current
        except _TestStopped:
            raise
        except Exception as error:
            last = error
            if attempt < 2:
                case_sleep(engine, 0.05)
    raise ValueError('负载配对回读重试3次仍失败: %s' % last)


class CpScanFlow:
    def _cpscan_test_loop(self, cfg):
        """Each AC group scans independently to its first voltage dropout."""
        owns_run_id = get_run_id() is None
        if owns_run_id:
            self._run_id = 'cpscan-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            set_run_id(self._run_id)
        errors = 0
        n = 0
        self._meas_paused = True
        groups = cfg.get('vf_groups', [])
        maximum = float(cfg.get('max_current', 5))
        increment = float(cfg.get('step_current', 0.1))
        wait = float(cfg.get('step_wait', 3))
        threshold = float(cfg.get('dropout_threshold', 1))
        if increment <= 0:
            raise ValueError('恒功率扫描步进电流必须大于0')
        try:
            scan_step = Decimal(str(increment))
            point_count = int(Decimal(str(maximum)) // scan_step) + 1
            total = len(groups) * point_count
            self._emit('progress', 0, total)
            for slot, voltage, frequency in groups:
                check_case_stop(self)
                if not self.running:
                    break
                if not _group_off(self):
                    errors += 1
                    break
                self._check_instrument_connections()
                self._emit('status', '恒功率扫描: %gV/%gHz（第%s组）' % (voltage, frequency, slot))
                _run_test_command(self, self.ac.set_vf, voltage, frequency)
                _run_test_command(self, self.ac.set_output, True)
                case_sleep(self, 0.5)
                _run_test_command(self, self.load.set_current, 0)
                _run_test_command(self, self.load.set_output, True)
                case_sleep(self, 0.3)
                for point in range(point_count):
                    if not self.running:
                        break
                    current = float(point * scan_step)
                    n += 1
                    self._emit('progress', n, total)
                    base = dict(n=n, ac_v=voltage, ac_f=frequency, ac_group=slot,
                                vf_group='%gV_%gHz' % (voltage, frequency),
                                cur=round(current, 3), timestamp=time.strftime('%Y-%m-%d %H:%M:%S'))
                    try:
                        _run_test_command(self, self.load.set_current, current)
                        case_sleep(self, wait)
                        vout, iout = _read_pair(self)
                        check_case_stop(self)
                        power = finite_measurement(vout * iout, '输出功率')
                        record = dict(base, vout=round(vout, 4), iout=round(iout, 4),
                                      power=round(power, 4), dropout=vout < threshold, valid=True)
                        emit_native_record(self, 'cpscan_data', record, cfg)
                        if record['dropout']:
                            break
                    except _TestStopped:
                        raise
                    except Exception as error:
                        errors += 1
                        self._emit('error', '恒功率扫描测试点失败',
                                   '%gV/%gHz %.3fA: %s' % (voltage, frequency, current, error))
                        emit_point_failure(self, 'cpscan_data', base, cfg, error)
                        break
                if not _group_off(self):
                    errors += 1
                    break
                case_sleep(self, 0.5)
                if errors:
                    break
        except _TestStopped:
            raise
        except Exception as error:
            errors += 1
            _elog('恒功率扫描异常: %s' % error)
            self._emit('error', '恒功率扫描异常终止', '%s: %s' % (type(error).__name__, error))
        finally:
            finish_case_flow(self, False, errors)
            if owns_run_id:
                clear_run_id()
