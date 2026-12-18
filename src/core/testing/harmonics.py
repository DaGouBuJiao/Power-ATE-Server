"""Acquire the AC input current spectrum at one established load point."""
from src.instruments.protocols.km003c import find_fixed_pdo

from .commands import _TestStopped
from .failures import report_failure
from .single_io import SupplySetup, clock, command, measure, outcome_fields, owned_measurements, point_deadline, wait
from .single_plan import SinglePoint, number


def _check_load(engine, point):
    volts, amps, _ = measure(engine, engine.load.read_vi)
    volts = number(volts, '实测输出电压', positive=True)
    amps = number(amps, '实测负载电流', positive=True)
    if abs(amps - point.current) > max(0.01, 0.05 * point.current):
        raise ValueError('实测负载电流 %.3f A 未达到设定 %.3f A' % (amps, point.current))
    if point.pd_v is not None and abs(volts - point.pd_v) > 0.20 * point.pd_v:
        raise ValueError('带载输出 %.3f V 超出 PD %.3f V 的 ±20%% 范围' % (volts, point.pd_v))
    return volts, amps


class HarmonicsFlow:
    def _harmonics_test_loop(self, cfg):
        use_pd = cfg['use_pd']
        point = SinglePoint(1, 1, cfg['ac_v'], cfg['ac_f'], cfg['voltage'], current=cfg['current_a'])
        started = clock(self).monotonic()
        record = dict(current_a=point.current, vout_v=None, iout_a=None, input_rms_v=None,
                      input_rms_a=None, pin_w=None, pf=None, thdi_pct=None, harmonics=[],
                      valid=False, quality_reason='')
        errors = 0
        try:
            with owned_measurements(self), point_deadline(self, 120):
                self._emit('status', '[谐波] %s，设置输入与负载' % point.context)
                supply = SupplySetup(self, cfg)
                command(self, self.load.set_output, False, energize=False)
                command(self, self.load.set_short, False, energize=False)
                command(self, self.load.set_mode, 'CC')
                supply.connect_protocol()
                supply.prepare(point)
                if use_pd:
                    pdos, reason, _ = measure(self, self.pd.read_pd_capabilities)
                    pdo = find_fixed_pdo(pdos, point.pd_v) if not reason and pdos else None
                    if pdo is None:
                        raise ValueError('无法确认 PD %.0f V 固定档位: %s' % (point.pd_v, reason or '未发布该档位'))
                    if point.current > pdo['imax']:
                        raise ValueError('设定 %.3f A 超过 PD %.0f V 档的 %.3f A' % (point.current, point.pd_v, pdo['imax']))
                command(self, self.load.set_current, point.current)
                command(self, self.load.set_output, True)
                wait(self, 1.0)
                _check_load(self, point)
                self._emit('status', '[谐波] 读取输入电流基波及 2–40 次谐波')
                spectrum = measure(self, self.pwr.read_current_harmonics)
                record['vout_v'], record['iout_a'] = _check_load(self, point)
                record.update(spectrum, valid=True)
        except _TestStopped:
            record.update(quality_reason='测试已取消', measurement_status='cancelled')
        except Exception as exc:
            errors = 1
            record['quality_reason'] = str(exc)
            report_failure(self, '谐波测试异常', str(exc))
        finally:
            try:
                record.update(outcome_fields(point, [], started, self))
                self._emit('harmonics_data', record)
                if record.get('measurement_status') != 'cancelled':
                    self._emit('progress', 1, 1)
            finally:
                self._test_cleanup(use_pd, errors)
