"""Hardware-integrated output short-circuit input-power measurement."""
from .commands import _TestStopped
from .single_io import (SupplySetup, command, measure, wait, clock,
                        owned_measurements, point_deadline, outcome_fields)
from .single_plan import SinglePoint, number
from .failures import failure_reason, report_failure, screenshot_file
from .protection_rating import resolve_protection_rating
from .test_cases import case_shot_path
from datetime import datetime, timezone, timedelta
import time


_VOUT_CHANNEL = 3
_PRIMARY_VDS_CHANNEL = 4
_TRANSITION_TIMEBASE = .2
_TRANSITION_SAMPLE_RATE = 50_000_000
_MIN_TRANSITION_POINTS = 10_000_000


def _arm_vds_capture(engine, baseline):
    scope = engine.scope
    command(engine, scope.setup_channel, _VOUT_CHANNEL, scale=baseline / 4,
            offset=-baseline / 2, coupling='DC', bandwidth='20M', invert=False)
    number(measure(engine, scope.get_attenuation, _PRIMARY_VDS_CHANNEL), 'CH4探头倍率', positive=True)
    command(engine, scope.setup_channel, _PRIMARY_VDS_CHANNEL, scale=200, offset=-300,
            coupling='DC', bandwidth='FULL', invert=False)
    command(engine, scope.set_memory_management, 'FSR')
    command(engine, scope.set_sample_rate, _TRANSITION_SAMPLE_RATE)
    # Selecting a fixed sample rate can change the scope's horizontal scale.
    command(engine, scope.set_timebase, _TRANSITION_TIMEBASE)
    command(engine, scope.set_acquisition_mode, 'YT')
    timebase = number(measure(engine, scope.get_timebase), '短路波形时基', positive=True)
    rate = number(measure(engine, scope.get_sample_rate), '短路波形采样率', positive=True)
    if (abs(timebase - _TRANSITION_TIMEBASE) > .001
            or abs(rate - _TRANSITION_SAMPLE_RATE) > _TRANSITION_SAMPLE_RATE * .01):
        raise ValueError('示波器无法同时建立短路时基和采样率：%g s/div，%g Sa/s' % (timebase, rate))
    command(engine, scope.set_persistence, False)
    command(engine, scope.setup_max_display, _PRIMARY_VDS_CHANNEL)
    command(engine, scope.configure_transition_capture, _VOUT_CHANNEL, _PRIMARY_VDS_CHANNEL)
    level = baseline / 2
    command(engine, scope.setup_trigger, _VOUT_CHANNEL, edge='fall', level=level)
    trigger = measure(engine, scope.get_trigger_setup)
    if (not trigger or trigger.get('source') != _VOUT_CHANNEL or trigger.get('edge') != 'fall'
            or abs(number(trigger.get('level'), 'CH3触发电平', positive=True) - level) > level * .05):
        raise ValueError('CH3下降沿触发设置回读不符')
    command(engine, scope.arm_single_capture)
    armed_by = clock(engine).monotonic() + 5
    state = None
    while clock(engine).monotonic() < armed_by:
        state = measure(engine, scope.get_trigger_state, timeout=1)
        if state == 'READY':
            return
        if state == 'STOP' or state == "TRIG'D":
            raise ValueError('示波器在切入SHORT前已触发，请检查CH3输出电压探头')
        wait(engine, .1)
    raise TimeoutError('示波器未完成单次布防，触发状态 %s，请检查CH3输出电压探头' % (state or '未知'))


def _read_vds_capture(engine, point, record):
    scope = engine.scope
    destination = case_shot_path(engine, 'short_power', 'short_%02d_%gV.png' % (point.n, point.ac_v))
    path, message = screenshot_file(engine.scope_get_screenshot(destination, report_errors=False))
    record['screenshot'] = path
    record['screenshot_status'] = 'ready' if path else 'failed'
    if not path:
        record['screenshot_error'] = failure_reason(engine, 'screenshot', message)
    points = number(measure(engine, scope.get_acquisition_points), '短路波形实际采集点数', positive=True)
    rate = number(measure(engine, scope.get_sample_rate), '短路波形实际采样率', positive=True)
    record['vds_scope_points'] = int(points)
    record['vds_scope_sample_rate_sps'] = rate
    if points < _MIN_TRANSITION_POINTS or abs(rate - _TRANSITION_SAMPLE_RATE) > _TRANSITION_SAMPLE_RATE * .01:
        raise ValueError('短路波形采集不足：%g 点，%g Sa/s' % (points, rate))
    clipped, detail = measure(engine, scope.check_clipping, _PRIMARY_VDS_CHANNEL)
    if clipped is not False:
        raise ValueError('CH4 Vds波形%s：%s' % ('削顶' if clipped else '无法确认量程', detail))
    record['vds_peak_v'] = number(measure(engine, scope.get_measurement, _PRIMARY_VDS_CHANNEL, 'vmax'),
                                 'CH4 Vds峰值', positive=True)


class ShortPowerFlow:
    def _short_power_test_loop(self, cfg):
        errors = 0
        use_pd = bool(cfg.get('use_pd'))
        emitted = False

        def partial(reason):
            epoch = time.time()
            self._emit('short_power_data', {
                'n': 1, 'protocol': cfg.get('protocol'), 'rated_voltage': cfg.get('rated_voltage'),
                'rated_current': cfg.get('rated_current'), 'rated_power_w': cfg.get('rated_power_w'),
                'pin_avg_w': None, 'vds_peak_v': None, 'integration_s': 60, 'protected': None, 'recovered': None,
                'valid': False, 'passed': False, 'quality_reason': reason,
                'timestamp_epoch': epoch,
                'timestamp': datetime.fromtimestamp(epoch, timezone(timedelta(hours=8))).strftime('%H:%M:%S')})
        try:
            cfg = resolve_protection_rating(self, cfg)
            voltage = number(cfg['rated_voltage'], '额定电压', positive=True)
            current = number(cfg['rated_current'], '额定电流', positive=True)
            power = number(cfg['rated_power_w'], '额定功率', positive=True)
            if cfg.get('integration_seconds', 60) != 60:
                raise ValueError('输出短路必须使用完整60秒硬件积分')
            supply = SupplySetup(self, cfg)
            with owned_measurements(self):
                supply.connect_protocol()
                groups = cfg.get('vf_groups', [(90, 60), (264, 50)])
                cases = [(group, ac_v, ac_f, label, load_a) for group, (ac_v, ac_f) in enumerate(groups, 1)
                         for label, load_a in (('空载转短路', 0.0), ('满载转短路', current))]
                for n, (group, ac_v, ac_f, label, load_a) in enumerate(cases, 1):
                    point = SinglePoint(n, group, ac_v, ac_f, voltage if use_pd else None,
                                        current=load_a, rated_current=current,
                                        protocol=cfg.get('fast_charge_protocol', 'pd'))
                    started = clock(self).monotonic()
                    record = dict(protocol=cfg.get('protocol', 'adapter'), rated_voltage=voltage,
                                  rated_current=current, rated_power_w=power, pin_avg_w=None,
                                  pre_short_load=label, pre_short_current_a=load_a,
                                  vds_peak_v=None, integration_s=60, protected=None, recovered=None,
                                  passed=False, valid=False)
                    record['rating_source'] = cfg.get('rating_source', 'manual')
                    record['rating_capability'] = cfg.get('rating_capability')
                    snapshot = None
                    modified = False
                    reasons = []
                    cancelled = False
                    acquisition_type = None
                    acquisition_mode = None
                    memory_management = None
                    saved_rate = None
                    saved_timebase = None
                    short_attempted = False
                    short_active = False
                    capture_frozen = False
                    capture_error = ''
                    try:
                        with point_deadline(self, 180):
                            self._emit('status', '输出短路第%d点：AC %g V / %g Hz，%s' % (n, ac_v, ac_f, label))
                            command(self, self.load.set_short, False, energize=False)
                            command(self, self.load.set_output, False, energize=False)
                            command(self, self.load.set_current, 0, energize=False)
                            command(self, self.load.set_mode, "CC")
                            supply.prepare(point, force=label == '空载转短路')
                            command(self, self.load.set_current, load_a)
                            command(self, self.load.set_output, True)
                            wait(self, 1)
                            baseline = number(measure(self, self.dmm.read_voltage), '正常输出电压')
                            wait(self, .5)
                            second = number(measure(self, self.dmm.read_voltage), '正常输出复测电压')
                            if (abs(second - baseline) > .05 * voltage
                                    or not .8 * voltage <= second <= 1.2 * voltage
                                    or not .8 * voltage <= baseline <= 1.2 * voltage):
                                raise ValueError('短路前额定输出验证失败')
                            actual_current = number(measure(self, self.load.read_vi)[1], '短路前负载实测电流', -.05)
                            if abs(actual_current - load_a) > max(.02, .05 * load_a):
                                raise ValueError('短路前负载电流 %.3f A 未达到 %.3f A' % (actual_current, load_a))
                            snapshot = measure(self, self.pwr.read_integration_settings)
                            if (not snapshot or not isinstance(snapshot.get('enabled'), bool)
                                    or snapshot.get('trigger_state') not in ('STOP', 'FINISH')):
                                raise ValueError('功率计原状态不明或正在积分，未覆盖设置')
                            modified = True
                            command(self, self.pwr.configure_integration, 60)
                            acquisition_type = measure(self, self.scope.get_acquisition_type)
                            acquisition_mode = measure(self, self.scope.get_acquisition_mode)
                            memory_management = measure(self, self.scope.get_memory_management)
                            saved_timebase = number(measure(self, self.scope.get_timebase), '示波器原时基', positive=True)
                            if memory_management == 'FSR':
                                saved_rate = number(measure(self, self.scope.get_sample_rate), '示波器原采样率', positive=True)
                            if not acquisition_type or not acquisition_mode or not memory_management:
                                raise ValueError('示波器原采集模式无法确认')
                            command(self, self.scope.set_acquisition_mode, 'YT')
                            command(self, self.scope.set_acquisition_type, 'PEAK')
                            _arm_vds_capture(self, second)
                            short_attempted = True
                            command(self, self.load.set_short, True)
                            short_active = True
                            wait(self, .3)
                            threshold = min(1.0, voltage * .1)
                            record['protection_threshold_v'] = threshold
                            record['short_voltage_source'] = 'electronic_load'
                            record['short_voltage_samples'] = 0
                            record['short_voltage_min_v'] = None
                            record['short_voltage_max_v'] = None
                            record['protected'] = True
                            command(self, self.pwr.start_integration_window)
                            start = clock(self).monotonic()
                            integration_end = start + 60
                            last_second = -1
                            while clock(self).monotonic() < integration_end - 1e-9:
                                vi = measure(self, self.load.read_vi)
                                if not isinstance(vi, (tuple, list)) or not vi:
                                    raise ValueError('短路负载端电压读数缺失')
                                value = number(vi[0], '短路负载端电压')
                                record['short_voltage_samples'] += 1
                                low = record['short_voltage_min_v']
                                high = record['short_voltage_max_v']
                                record['short_voltage_min_v'] = value if low is None else min(low, value)
                                record['short_voltage_max_v'] = value if high is None else max(high, value)
                                record['protected'] = record['protected'] and value <= threshold
                                elapsed = int(clock(self).monotonic() - start)
                                if elapsed != last_second:
                                    self._emit('status', '输出短路第%d点：%s，硬件积分 %d / 60 s，输出 %.3f V' %
                                               (n, label, elapsed, value))
                                    last_second = elapsed
                                wait(self, min(.5, integration_end - clock(self).monotonic()))
                            deadline = clock(self).monotonic() + 5
                            while measure(self, self.pwr.read_integration_state) != 'FINISH':
                                if clock(self).monotonic() >= deadline:
                                    raise TimeoutError('60秒积分未返回FINISH')
                                wait(self, .1)
                            record['pin_avg_w'] = number(measure(self, self.pwr.read_power), '积分平均功率')
                    except _TestStopped as exc:
                        cancelled = True
                        reasons.append(str(exc))
                    except Exception as exc:
                        reasons.append(str(exc))
                    finally:
                        if short_active and not cancelled:
                            try:
                                capture_frozen = measure(self, self.scope.get_trigger_state, timeout=1) == 'STOP'
                                if not capture_frozen:
                                    capture_error = 'SHORT期间未取得单次冻结波形，请检查CH3下降沿触发'
                            except _TestStopped as exc:
                                cancelled = True
                                reasons.append(str(exc))
                            except Exception as exc:
                                capture_error = '示波器触发状态读取失败：%s' % exc
                        actions = [(self.load.set_short, (False,)), (self.load.set_output, (False,)),
                                   (self.load.set_current, (0,))]
                        if modified:
                            actions += [(self.pwr.stop_integration_window, ()),
                                        (self.pwr.restore_integration_settings, (snapshot,))]
                        released = True
                        for method, args in actions:
                            try:
                                command(self, method, *args, energize=False)
                            except Exception as exc:
                                released = False
                                reasons.append('清理失败: %s' % exc)
                                report_failure(self, '输出短路清理失败', str(exc), phase='cleanup')
                        if not cancelled and released and capture_frozen:
                            try:
                                _read_vds_capture(self, point, record)
                            except _TestStopped as exc:
                                cancelled = True
                                reasons.append(str(exc))
                            except Exception as exc:
                                capture_error = '原边 Vds采集失败：%s' % exc
                        if acquisition_type and acquisition_mode and memory_management and saved_timebase:
                            restore_scope = [(self.scope.set_trigger_mode, ('AUTO',)),
                                             (self.scope.run_acquisition, ()),
                                             (self.scope.set_acquisition_type, (acquisition_type,)),
                                             (self.scope.set_memory_management, (memory_management,))]
                            if saved_rate:
                                restore_scope.append((self.scope.set_sample_rate, (saved_rate,)))
                            restore_scope.extend(((self.scope.set_timebase, (saved_timebase,)),
                                                  (self.scope.set_acquisition_mode, (acquisition_mode,))))
                            for method, args in restore_scope:
                                try:
                                    command(self, method, *args, energize=False)
                                except Exception as exc:
                                    reasons.append('示波器清理失败: %s' % exc)
                        if short_attempted and not cancelled and released:
                            try:
                                self._emit('status', '输出短路第%d点：解除SHORT，验证额定输出恢复' % n)
                                with point_deadline(self, 15):
                                    if use_pd:
                                        supply.negotiate(point)
                                    stable = 0
                                    recovery_end = clock(self).monotonic() + 14
                                    record['recovered'] = False
                                    while clock(self).monotonic() < recovery_end:
                                        restored = number(measure(self, self.dmm.read_voltage), '恢复输出电压')
                                        stable = stable + 1 if .8 * voltage <= restored <= 1.2 * voltage else 0
                                        if stable >= 2:
                                            record['recovered'] = True
                                            break
                                        wait(self, .5)
                                    if not record['recovered']:
                                        reasons.append('解除短路后15秒内额定输出未恢复')
                            except Exception as exc:
                                reasons.append('恢复验证失败: %s' % exc)
                        record.update(outcome_fields(point, [], started, self))
                        record['protocol'] = cfg.get('protocol', 'adapter')
                        record['valid'] = (not reasons and record['vds_peak_v'] is not None
                                           and record['pin_avg_w'] is not None)
                        record['passed'] = (record['valid'] and record['protected'] is True
                                            and record['recovered'] is True and bool(record.get('screenshot')))
                        if record['protected'] is False:
                            reasons.append('SHORT期间输出未持续低于钳位阈值')
                        notes = reasons + [error for error in (capture_error, record.get('screenshot_error')) if error]
                        record['quality_reason'] = '；'.join(notes) or '完整60秒硬件积分，原边 Vds 为短路切入波形峰值'
                        if cancelled:
                            record['measurement_status'] = 'cancelled'
                        if notes:
                            report_failure(self, '输出短路测试未通过', record['quality_reason'])
                        self._emit('short_power_data', record)
                        emitted = True
                    if notes:
                        errors += 1
                    if reasons:
                        break
                    self._emit('progress', n, len(cases))
        except _TestStopped:
            if not emitted:
                partial('测试已取消')
        except Exception as exc:
            errors += 1
            report_failure(self, '输出短路测试异常', str(exc))
            if not emitted:
                partial(str(exc))
        finally:
            self._test_cleanup(use_pd, errors)
