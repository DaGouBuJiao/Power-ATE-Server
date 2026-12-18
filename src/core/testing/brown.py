"""Brown-in and brown-out acquisition with fresh measurements."""
import math
import time
from datetime import datetime, timezone, timedelta

from .commands import _TestStopped, _run_pd_negotiation
from .failures import report_failure
from .single_io import check_running, clock, command, measure, owned_measurements, wait
from .single_plan import number
from src.domain.ufcs_contract import select_ufcs_contract
from .protection_rating import resolve_protection_rating


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def discharge_wait_seconds(power_w, ac_v):
    power = number(power_w, '额定功率', maximum=1000000, positive=True)
    voltage = number(ac_v, 'AC电压', maximum=1000)
    return max(0.0, power * 1e-6 * (400 ** 2 - 2 * voltage ** 2) / power)


def _stable(engine, predicate, timeout=8):
    deadline = clock(engine).monotonic() + timeout
    previous = None
    while clock(engine).monotonic() < deadline:
        vi = measure(engine, engine.load.read_vi)
        if not isinstance(vi, (tuple, list)) or len(vi) < 2 or not all(_finite(x) for x in vi[:2]):
            raise RuntimeError('负载电压或电流读数无效')
        v, current = vi[:2]
        if predicate(v, current) and previous is not None and abs(v - previous[0]) <= .3 and abs(current - previous[1]) <= .15:
            return v, current
        previous = (v, current) if predicate(v, current) else None
        wait(engine, .2)
    return None


def _ac_set(engine, v, f, *, gate=False):
    command(engine, engine.ac.set_vf, v, f)
    if gate:
        ok, actual, info = engine._ac_voltage_gate(v, f, tag='[Brown] ')
        check_running(engine)
        if not ok or not _finite(actual):
            raise RuntimeError('AC回读失败: %s' % info)
        return actual
    deadline = clock(engine).monotonic() + 5
    actual = None
    while clock(engine).monotonic() < deadline:
        reading = measure(engine, engine.ac.measure_vi)
        actual = reading[0] if isinstance(reading, (tuple, list)) and reading else None
        if _finite(actual) and abs(actual - v) <= max(.5, v * .01):
            return actual
        wait(engine, .2)
    raise RuntimeError('AC回读无效或未达到设定值: %s' % actual)


def _discharge(engine, frequency, rated_current, rated_power):
    command(engine, engine.ac.set_vf, 0, frequency, energize=False)
    command(engine, engine.ac.set_output, False, energize=False)
    command(engine, engine.load.set_output, False, energize=False)
    vi = measure(engine, engine.load.read_vi)
    if not isinstance(vi, (tuple, list)) or len(vi) < 2 or not all(_finite(x) for x in vi[:2]):
        raise RuntimeError('放电前电压或电流读数无效')
    if vi[0] > .5:
        command(engine, engine.load.set_current, min(rated_current * .5, rated_power / vi[0]))
        command(engine, engine.load.set_output, True)
    if _stable(engine, lambda v, i: v <= .5, timeout=30) is None:
        raise RuntimeError('AC归零后输出未完全掉电')
    command(engine, engine.load.set_output, False, energize=False)
    command(engine, engine.load.set_current, 0, energize=False)


class BrownFlow:
    def _brown_test_loop(self, cfg):
        errors = 0
        use_pd = bool(cfg.get('use_pd'))
        trace = []
        started = clock(self).monotonic()
        epoch = time.time()
        result = {'n': 1, 'valid': False, 'brown_in_v': None, 'brown_out_v': None, 'startup_v': None, 'contract_verified': False, 'trace': trace, 'timestamp_epoch': epoch, 'timestamp': datetime.fromtimestamp(epoch, timezone(timedelta(hours=8))).strftime('%H:%M:%S')}
        try:
            cfg = resolve_protection_rating(self, cfg)
            rated_v = number(cfg.get('rated_voltage'), '额定电压', positive=True)
            rated_i = number(cfg.get('rated_current'), '额定电流', positive=True)
            power = number(cfg.get('rated_power_w'), '额定功率', positive=True)
            freq = number(cfg.get('frequency', 50), '频率', positive=True)
            maximum = number(cfg.get('max_voltage', 90), '扫描上限', positive=True)
            coarse = number(cfg.get('coarse_step_voltage', 5), '粗扫描步长', positive=True)
            step = number(cfg.get('step_voltage', 1), '细扫描步长', positive=True)
            in_limit = number(cfg.get('brown_in_limit', 85), 'Brown-in 限值')
            out_limit = number(cfg.get('brown_out_limit', 75), 'Brown-out 限值')
            if maximum / min(step, coarse) > 1000:
                raise ValueError('扫描步数过多')
            protocol = str(cfg.get('protocol', 'adapter')).lower()
            if protocol not in ('adapter', 'pd', 'qc', 'ufcs') or use_pd != (protocol != 'adapter'):
                raise ValueError('协议和 use_pd 不一致')
            result.update(protocol=protocol, rated_voltage=rated_v, rated_current=rated_i, rated_power_w=power, brown_in_limit=in_limit, brown_out_limit=out_limit, bus_voltage_v=400, capacitance_uf=power, load_ratio=.5)
            result['rating_source'] = cfg.get('rating_source', 'manual')
            result['rating_capability'] = cfg.get('rating_capability')
            self._emit('progress', 0, 3)
            with owned_measurements(self):
                command(self, self.load.set_output, False, energize=False)
                command(self, self.load.set_short, False, energize=False)
                command(self, self.load.set_current, 0, energize=False)
                command(self, self.load.set_mode, 'CC')
                command(self, self.ac.set_vf, 0, freq, energize=False)
                command(self, self.ac.set_output, False, energize=False)
                if use_pd:
                    ok, info = self._ensure_pd_connected()
                    if not ok:
                        raise RuntimeError('协议设备连接失败: %s' % info)
                    if protocol == 'pd':
                        command(self, self.pd.set_protocol, protocol)
                def scan(start, stop, stride, phase):
                    v = start
                    last_unstarted = 0.0
                    misses = 0
                    while v <= stop + 1e-8:
                        check_running(self)
                        label = {'brown_in_coarse': 'Brown-in 粗扫',
                                 'brown_in_bracket': 'Brown-in 缩小起机区间'}.get(phase, 'Brown-in 精扫')
                        self._emit('status', '%s：AC %.2f V，等待启动与输出稳定' % (label, v))
                        actual = _ac_set(self, v, freq)
                        wait(self, 2)
                        threshold = 4.0 if use_pd else rated_v * .8
                        observed = _stable(self, lambda voltage, current: voltage >= threshold, timeout=3)
                        trace.append({'phase': phase, 'set_ac_v': v, 'actual_ac_v': actual, 'vout_v': observed[0] if observed else None})
                        if observed:
                            return v, actual, observed[0], last_unstarted
                        last_unstarted = v
                        misses += 1
                        # Keep the startup/handshake observation window intact. Fewer
                        # intermediate AC settings speed up a long run of misses.
                        increment = stride * min(4, 1 + misses // 3) if phase == 'brown_in_coarse' else stride
                        v = min(stop, v + increment) if v < stop else stop + increment
                    return None
                def reset():
                    self._emit('status', 'Brown-in：AC归零，带载放电并确认输出完全掉电')
                    _discharge(self, freq, rated_i, power)
                    if protocol in ('pd', 'ufcs'):
                        command(self, self.pd.prepare_cc_for_startup, protocol)
                    command(self, self.ac.set_output, True)
                reset()
                coarse_hit = scan(min(60.0, maximum), maximum, coarse, 'brown_in_coarse')
                if coarse_hit is None:
                    raise RuntimeError('粗扫描至上限未检测到输出')
                self._emit('progress', 1, 3)
                result['coarse_bracket_set_v'] = [coarse_hit[3], coarse_hit[0]]
                lower, upper = coarse_hit[3], coarse_hit[0]
                # A large coarse jump must not become a long 1 V rescan.
                # Cold probes reduce the bracket first; every probe starts
                # after discharge, so a running DUT cannot bias brown-in low.
                while upper - lower > max(coarse, step) + 1e-8:
                    middle = math.floor((lower + upper) / (2 * step)) * step
                    if not lower < middle < upper:
                        break
                    reset()
                    if scan(middle, middle, step, 'brown_in_bracket'):
                        upper = middle
                    else:
                        lower = middle
                result['fine_scan_bracket_set_v'] = [lower, upper]
                reset()
                hit = scan(lower, upper, step, 'brown_in_fine')
                if hit is None:
                    raise RuntimeError('细扫描未检测到输出')
                result['brown_in_v'] = hit[1]
                result['brown_in_set_v'] = hit[0]
                result['startup_v'] = hit[2]
                result['brown_in_resolution_v'] = step
                result['brown_in_bracket_set_v'] = [max(0, hit[0] - step), hit[0]]
                if use_pd:
                    if protocol != 'pd':
                        command(self, self.pd.set_protocol, protocol)
                    if protocol == 'ufcs':
                        rows, error, total = measure(self, self.pd.get_ufcs_pdo)
                        if error or not rows:
                            raise RuntimeError('UFCS能力读取失败: %s' % error)
                        contract = select_ufcs_contract(rows, rated_v, rated_i, total)
                        actual_mv, error = command(self, self.pd.set_voltage_ufcs, *contract)
                    else:
                        actual_mv, error = _run_pd_negotiation(self, self.pd.set_voltage, rated_v, force=True)
                    if error or not _finite(actual_mv) or abs(actual_mv / 1000 - rated_v) > rated_v * .2:
                        raise RuntimeError('额定协议协商失败: %s' % error)
                    if _stable(self, lambda v, i: abs(v - rated_v) <= rated_v * .2, timeout=15) is None:
                        raise RuntimeError('额定输出未稳定')
                result['contract_verified'] = True
                command(self, self.load.set_current, rated_i * .5)
                command(self, self.load.set_output, True)
                if _stable(self, lambda v, i: v >= rated_v * .8 and abs(i - rated_i * .5) <= max(.1, rated_i * .05), timeout=15) is None:
                    raise RuntimeError('半载输出或电流未稳定')
                self._emit('progress', 2, 3)
                voltage = hit[0]
                while voltage > 0:
                    voltage = max(0, voltage - step)
                    self._emit('status', 'Brown-out 半载降压：AC %.2f V，等待输出稳定或掉电' % voltage)
                    actual = _ac_set(self, voltage, freq)
                    hold = discharge_wait_seconds(power, voltage)
                    wait(self, hold)
                    stable = _stable(self, lambda v, i: v <= .5 or (v >= rated_v * .8 and abs(i - rated_i * .5) <= max(.1, rated_i * .05)), timeout=8)
                    trace.append({'phase': 'brown_out', 'set_ac_v': voltage, 'actual_ac_v': actual, 'hold_s': hold, 'vout_v': stable[0] if stable else None, 'load_current_a': stable[1] if stable else None})
                    if stable is None:
                        raise RuntimeError('降压后输出未稳定，结果无效')
                    if stable[0] <= .5:
                        result['brown_out_v'] = actual
                        break
                if result['brown_out_v'] is None:
                    raise RuntimeError('降至零仍未确认输出掉电')
                result.update(valid=True, brown_in_limit=in_limit, brown_out_limit=out_limit,
                              brown_in_pass=result['brown_in_v'] < in_limit,
                              brown_out_pass=result['brown_out_v'] < out_limit,
                              bus_voltage_v=400, capacitance_uf=power, load_ratio=.5)
                result['passed'] = result['brown_in_pass'] and result['brown_out_pass']
                self._emit('progress', 3, 3)
        except _TestStopped:
            result['quality_reason'] = '测试已取消'
        except Exception as exc:
            errors += 1
            result['failure_reason'] = str(exc)
            result['quality_reason'] = str(exc)
            report_failure(self, 'Brown 测试失败', '%s: %s' % (type(exc).__name__, exc))
        finally:
            result['duration'] = round(clock(self).monotonic() - started, 3)
            for row in trace:
                row['ac_set_v'] = row.get('set_ac_v')
                row['ac_measured_v'] = row.get('actual_ac_v')
                row['vout'] = row.get('vout_v')
                row['wait_s'] = row.get('hold_s', 2)
            self._emit('brown_data', result)
            try:
                self._test_cleanup(use_pd, errors)
            except Exception as exc:
                report_failure(self, 'Brown 收尾失败', str(exc), phase='cleanup')
