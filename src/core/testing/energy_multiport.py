"""Owned multi-output acquisition. Never substitute the single-output drivers."""
from copy import deepcopy
import time
import sys

from src.utils.record_time import record_time_fields
from src.domain.energy_multiport import OUTPUT_IDENTITY_TOLERANCE
from .brown import discharge_wait_seconds
from .commands import _TestStopped, _run_test_command, _run_test_measure
from .efficiency_no_load import ordinary_no_load_seconds
from .energy_method import INTEGRATION_SECONDS, NO_LOAD_SETTLE_SECONDS, is_cn_energy, skipped_stability_observation
from .energy_no_load import acquire_input_power
from .efficiency_statistics import (
    STEADY_MAX_MEAN_INTERVAL_SECONDS, STEADY_MAX_SAMPLE_GAP_SECONDS,
    STEADY_OBSERVATION_SECONDS, assess_steady, finite, integration_agrees, sample_timing_valid, time_mean,
)
from .failures import report_failure


SHORT_SAMPLE_INTERVAL_SECONDS = .75
SHORT_SAMPLE_TIMEOUT_SECONDS = 10
SHORT_INTEGRATION_SECONDS = 10


def window_mean(rows, key, begin, end):
    """Trapezoidal mean with interpolated window edges; no extrapolation."""
    if end <= begin or len(rows) < 2 or rows[0]['t'] > begin or rows[-1]['t'] < end:
        raise ValueError('端口采样没有覆盖完整功率计积分窗口')
    energy = 0.0
    covered = 0.0
    for left, right in zip(rows, rows[1:]):
        a, b = max(begin, left['t']), min(end, right['t'])
        if b <= a:
            continue
        dt = right['t'] - left['t']
        if dt <= 0 or not finite(left.get(key)) or not finite(right.get(key)):
            raise ValueError('端口时间序列无效')
        va = left[key] + (right[key] - left[key]) * (a - left['t']) / dt
        vb = left[key] + (right[key] - left[key]) * (b - left['t']) / dt
        energy += (va + vb) * (b - a) / 2
        covered += b - a
    if abs(covered - (end - begin)) > 1e-5:
        raise ValueError('端口时间序列存在未覆盖区间')
    return energy / (end - begin)


class MultiportEnergyRun:
    def __init__(self, engine, config):
        self.engine, self.config = engine, config
        self.points = deepcopy(config['energy_efficiency_plan']['points'])
        self.product = config['energy_efficiency_plan']['product']
        self.channels = {p['id']: engine.output_channels[p['id']] for p in self.product['ports']}
        self.types = {p['id']: p.get('output_type', 'adjustable') for p in self.product['ports']}
        if not self.channels or len(self.channels) != len(self.product['ports']):
            raise ValueError('多口产品端口为空或重复')
        if any(kind not in ('fixed', 'adjustable') for kind in self.types.values()):
            raise ValueError('多口产品输出类型无效')
        for point in self.points:
            kind = point.get('measurement_kind')
            ports = point.get('ports')
            if kind not in ('active', 'no_load') or not isinstance(ports, list):
                raise ValueError('多口计划测点类型或端口无效')
            if (not point.get('point_id') or any(not finite(point.get(k)) or isinstance(point.get(k), bool)
                                                or point[k] <= 0 for k in ('ac_v', 'ac_f'))):
                raise ValueError('多口测点标识或AC条件无效')
            if kind == 'no_load':
                if ports and (len(ports) != len(self.channels)
                              or {port.get('port_id') for port in ports} != set(self.channels)
                              or any(isinstance(port.get('current'), bool) or port.get('current') != 0
                                     for port in ports)):
                    raise ValueError('多口空载测点必须覆盖全部端口且电流为零')
                continue
            if not ports:
                raise ValueError('多口带载测点缺少端口')
            if not finite(point.get('derating_factor')) or point['derating_factor'] <= 0:
                raise ValueError('多口测点降额系数无效')
            seen = set()
            for port in ports:
                pid = port.get('port_id')
                v, i, ref = port.get('voltage'), port.get('current'), port.get('reference_current')
                if pid not in self.channels or pid in seen:
                    raise ValueError('多口测点端口不存在或重复')
                seen.add(pid)
                if not all(finite(x) and not isinstance(x, bool) for x in (v, i, ref)) or v <= 0 or i <= 0 or ref <= 0:
                    raise ValueError('%s 测点电压或电流无效' % pid)
                if self.types[pid] == 'adjustable' and not 5 <= v <= 48:
                    raise ValueError('%s PD电压超出5至48V' % pid)
                if self.types[pid] == 'fixed' and v > 60:
                    raise ValueError('%s 固定输出超过60V适用范围' % pid)
                if pid != 'port1' and (v > 600 or i > 15 or v * i > 300):
                    raise ValueError('%s 超过负载600V/15A/300W限制' % pid)
        self.total_points = len(self.points)
        self.processed, self.execution_order, self.errors = set(), 0, 0
        self.warmed = set()
        self.detachment = None
        self.use_long_no_load = config.get('use_long_no_load_integration') is not False
        self.no_load_seconds = (config.get('no_load_integration_s', INTEGRATION_SECONDS) if self.use_long_no_load
                                else ordinary_no_load_seconds(config))
        if is_cn_energy(config) and config.get('use_warmup') is not False and (
                config.get('use_warmup') is not True
                or not finite(config.get('warmup_min_time')) or config['warmup_min_time'] < 1800):
            raise ValueError('国内标准执行必须预热至少1800秒')
        if config.get('energy_no_load_only'):
            raise ValueError('多口补测须使用同一完整冻结计划，不能使用旧单口续测参数')

    def check(self):
        if not self.engine.running:
            raise _TestStopped('多口测试已停止')

    def command(self, fn, *args, energize=True, **kwargs):
        return _run_test_command(self.engine, fn, *args, energize=energize, **kwargs)

    def off(self, release=True):
        errors = []
        # Remove every load before any port renegotiates a shared charger.
        for pid, channel in self.channels.items():
            for name, args in (('set_output', (False,)), ('set_current', (0,))):
                try:
                    ack = self.command(getattr(channel['load'], name), *args, energize=False)
                    if not self.use_long_no_load and ack is None:
                        raise RuntimeError('未返回明确命令确认')
                except Exception as error:
                    errors.append('%s %s: %s' % (pid, name, error))
        if release:
            for pid, channel in self.channels.items():
                if self.types[pid] == 'adjustable':
                    for name in ('clear_abort', 'release_cc_for_no_load'):
                        try:
                            self.command(getattr(channel['pd'], name), energize=False)
                        except Exception as error:
                            errors.append('%s %s: %s' % (pid, name, error))
        if errors:
            raise RuntimeError('多口撤载未确认: ' + '；'.join(errors))

    def ac(self, point):
        self.command(self.engine.ac.set_vf, point['ac_v'], point['ac_f'])
        self.command(self.engine.ac.set_output, True)
        ok, _voltage, reason = self.engine._ac_voltage_gate(point['ac_v'], point['ac_f'])
        if not ok:
            raise ValueError(reason)

    def prepare(self, point, *, with_input=True):
        self.check()
        self.off()
        self.ac(point)
        for port in point['ports']:
            channel = self.channels[port['port_id']]
            load = channel['load']
            # Limits are rechecked here even if a caller bypassed HTTP validation.
            if port['port_id'] != 'port1' and (port['current'] > 15 or port['current'] * port['voltage'] > 300):
                raise ValueError('IT8512BG+ 电流/功率超过15A/300W')
            self.command(load.stop_dynamic_mode)
            self.command(load.set_short, False)
            self.command(load.set_mode, 'cc')
            if self.types[port['port_id']] == 'adjustable':
                self.command(channel['pd'].prepare_cc_for_startup, 'pd')
                self.command(channel['pd'].set_voltage, port['voltage'], required_current=port['current'], pd_voltage=True)
        # A shared supply can renegotiate an earlier port when a later one attaches.
        for port in point['ports']:
            if self.types[port['port_id']] == 'adjustable':
                adc = _run_test_measure(self.engine, self.channels[port['port_id']]['pd'].read_live_measurement)
                v = adc.get('voltage_v') if isinstance(adc, dict) else None
                if not finite(v) or abs(v - port['voltage']) > OUTPUT_IDENTITY_TOLERANCE * port['voltage']:
                    raise ValueError('%s 协商后电压不符' % port['port_id'])
        # All ports are attached before the final load allocation is applied.
        for fraction in (.5, 1.0):
            for port in point['ports']:
                load = self.channels[port['port_id']]['load']
                self.command(load.set_current, port['current'] * fraction)
                self.command(load.set_output, True)
            self.engine._eff_wait(.5)
        return self.sample(point, with_input=with_input)

    def sample(self, point, *, with_input=True):
        self.check()
        started = time.monotonic()
        row = {'ports': []}
        for port in point['ports']:
            self.check()
            channel = self.channels[port['port_id']]
            values = _run_test_measure(self.engine, channel['load'].read_vi)
            if not isinstance(values, (list, tuple)) or len(values) < 2:
                raise ValueError('%s 负载读数缺失' % port['port_id'])
            voltage, current = values[:2]
            if self.types[port['port_id']] == 'adjustable':
                adc = _run_test_measure(self.engine, channel['pd'].read_live_measurement)
                voltage = adc.get('voltage_v') if isinstance(adc, dict) else None
            if (not finite(voltage) or not finite(current) or voltage <= 0 or current < 0
                    or abs(voltage - port['voltage']) > OUTPUT_IDENTITY_TOLERANCE * port['voltage']
                    or abs(current - port['current']) > point.get('current_tolerance_fraction', .02) * port['reference_current'] * point['derating_factor'] + 1e-9):
                raise ValueError('%s 输出读数无效或偏离计划: %r V / %r A' % (port['port_id'], voltage, current))
            measured = dict(port_id=port['port_id'], voltage=voltage, current=current, power=voltage * current)
            row['ports'].append(measured)
            row[port['port_id'] + ':v'] = voltage
            row[port['port_id'] + ':i'] = current
            row[port['port_id'] + ':p'] = voltage * current
        if with_input:
            row['pin'] = _run_test_measure(self.engine, self.engine.pwr.read_power)
            row['pf'] = _run_test_measure(self.engine, self.engine.pwr.read_pf)
            if not finite(row['pin']) or row['pin'] <= 0 or not finite(row['pf']) or not 0 <= row['pf'] <= 1:
                raise ValueError('整机输入功率或PF无效')
        row['pout'] = sum(p['power'] for p in row['ports'])
        finished = time.monotonic()
        row.update(t=(started + finished) / 2, sample_started_at=started,
                   sample_finished_at=finished, sample_duration_s=finished - started)
        self.check()
        return row

    def observe(self, point):
        rows = []
        begin = time.monotonic()
        while True:
            row = self.sample(point)
            rows.append(row)
            elapsed = time.monotonic() - begin
            if elapsed >= 300:
                end = row['t']
                if (rows[0]['t'] <= end - 120 and all(integration_agrees(
                        window_mean(rows, key, end - 120, end - 60),
                        window_mean(rows, key, end - 60, end)) for key in ('pin', 'pout'))):
                    return {'duration_s': elapsed, 'samples': len(rows), 'method': 'adjacent_60s_time_weighted_power_means'}
            if elapsed >= 1800:
                raise TimeoutError('多口整机稳态观察1800秒仍未收敛')
            self.engine._emit('status', '多口稳态观察 %s · %.0f秒/至少300秒' % (point.get('combination_id', ''), elapsed))
            self.engine._eff_wait(5)

    def active(self, point):
        self.prepare(point)
        ac = (point['ac_v'], point['ac_f'])
        if ac not in self.warmed and self.config.get('use_warmup', True):
            # Warm at the maximum-power combination, not an arbitrary first 25% point.
            candidates = [p for p in self.points if p['measurement_kind'] == 'active' and (p['ac_v'], p['ac_f']) == ac]
            warm = max(candidates, key=lambda p: sum(c['voltage'] * c['current'] for c in p['ports']))
            if warm != point:
                self.prepare(warm)
            begin = time.monotonic()
            while time.monotonic() - begin < self.config.get('warmup_min_time', 1800):
                self.sample(warm)
                self.engine._emit('status', '多口满载预热 %.0f秒' % (time.monotonic() - begin))
                self.engine._eff_wait(min(5, max(0, self.config.get('warmup_min_time', 1800) - (time.monotonic() - begin))))
            self.warmed.add(ac)
            if warm != point:
                self.prepare(point)
        skip_observation = is_cn_energy(self.config) and self.config.get('use_stability_observation') is False
        if skip_observation:
            observation = skipped_stability_observation(self.engine)
        else:
            observation = self.observe(point)
        use_long = self.config.get('use_long_integration') is not False
        result = self.integrated_active(point) if use_long else self.sampled_active(point)
        method = result['standard_method']
        method.update(observation=observation, use_long_integration=use_long)
        if self.config.get('use_warmup') is False:
            method['warmup'] = {'status': 'skipped', 'duration_s': 0}
        return result

    def sampled_active(self, point):
        rows = []
        started = time.monotonic()
        deadline = started + SHORT_SAMPLE_TIMEOUT_SECONDS
        self.engine._emit('status', '多口带载稳态采样 · 校验整机与各端口功率')
        while time.monotonic() < deadline:
            row = self.sample(point)
            if not sample_timing_valid(row):
                raise ValueError('多口快测顺序读取时间跨度超过1秒或时序无效')
            if not finite(row['pout']) or not 0 < row['pout'] <= row['pin']:
                raise ValueError('多口快测总输出功率或输入功率无效')
            rows.append(row)
            if row['t'] - rows[0]['t'] >= STEADY_OBSERVATION_SECONDS:
                break
            # Offset the sampling phase so periodic input bursts do not always
            # land between polls. Count time spent reading against the interval.
            phase = (len(rows) * .6180339887498949) % 1
            next_sample = started + SHORT_SAMPLE_INTERVAL_SECONDS * (len(rows) + phase)
            self.engine._eff_wait(max(0, min(next_sample, deadline) - time.monotonic()))
        if len(rows) < 6 or time.monotonic() > deadline or rows[-1]['t'] - rows[0]['t'] < STEADY_OBSERVATION_SECONDS:
            raise TimeoutError('多口快测未在10秒内取得完整采样窗口')
        gaps = [right['t'] - left['t'] for left, right in zip(rows, rows[1:])]
        if (min(gaps) <= 0 or max(gaps) > STEADY_MAX_SAMPLE_GAP_SECONDS
                or (rows[-1]['t'] - rows[0]['t']) / len(gaps) > STEADY_MAX_MEAN_INTERVAL_SECONDS):
            raise ValueError('多口快测采样时间顺序或覆盖密度无效')

        # Keep the entire acquisition window, including any transient peaks.
        cfg = {'window_size': len(rows)}
        stable, reason, stats = assess_steady(rows, cfg, output_key='pout')
        if not stable:
            return self.short_integrated_active(point, '整机功率不稳定: ' + reason)
        ports = []
        for port in point['ports']:
            pid = port['port_id']
            stable, reason, port_stats = assess_steady(rows, cfg, output_key=pid + ':p')
            if not stable:
                return self.short_integrated_active(point, '%s功率不稳定: %s' % (pid, reason))
            ports.append(dict(port_id=pid, voltage=time_mean(rows, pid + ':v'),
                              current=time_mean(rows, pid + ':i'), power=port_stats['pout']))
        return dict(stats, ports=ports, pf=time_mean(rows, 'pf'),
                    measurement_status='valid', measurement_method='steady',
                    integration_s=0, integration_windows=0, converged=True,
                    measurement_source='multiport_load_and_km003c',
                    standard_method={'integration_s': 0, 'active_acquisition_policy': 'steady_sampling',
                                     'measurement_duration_s': stats['measurement_duration_s'],
                                     'pf_measurement_phase': 'sample_window'},
                    output_window={'begin': rows[0]['t'], 'end': rows[-1]['t'], 'samples': len(rows)},
                    quality_reason='整机输入与逐端口V×I使用同一采样窗口，整机与各端口功率波动及趋势均收敛')

    def short_integrated_active(self, point, reason):
        self.engine._emit('status', '多口快测%s，采集两个完整10秒积分窗口' % reason)
        seconds = SHORT_INTEGRATION_SECONDS
        first = self.integrated_active(point, seconds)
        second = self.integrated_active(point, seconds)
        if (not all(integration_agrees(first[key], second[key]) for key in ('pin', 'pout'))
                or not all(integration_agrees(a['power'], b['power']) for a, b in zip(first['ports'], second['ports']))):
            raise ValueError('多口快测两个完整10秒积分窗口的整机或端口功率未收敛')
        windows = [first['output_window'], second['output_window']]
        result = dict(second, output_windows=windows)
        del result['output_window']
        result.update({key: (first[key] + second[key]) / 2 for key in ('pin', 'pout', 'pf')})
        ports = []
        for a, b in zip(first['ports'], second['ports']):
            ports.append(dict(port_id=a['port_id'], **{key: (a[key] + b[key]) / 2
                                                       for key in ('voltage', 'current', 'power')}))
        duration = seconds * 2
        result.update(ports=ports, eff=result['pout'] / result['pin'] * 100,
                      integration_s=duration, integration_windows=2, measurement_duration_s=duration,
                      samples=sum(window['samples'] for window in windows),
                      pin_integration_windows=[first['pin'], second['pin']], converged=True,
                      standard_method={'integration_s': duration, 'measurement_duration_s': duration,
                                       'active_acquisition_policy': 'short_integration',
                                       'pf_measurement_phase': 'after_each_stop'},
                      quality_reason='稳态快测%s；两个完整10秒窗口整机与逐端口平均功率均收敛' % reason)
        return result

    def integrated_active(self, point, seconds=300):
        rows, bounds = [self.sample(point, with_input=False)], []

        def started(begin, end):
            bounds.extend((begin, end))

        def monitor(_elapsed):
            rows.append(self.sample(point, with_input=False))

        result = acquire_input_power(self.engine, seconds, monitor, minimum_seconds=seconds, on_start=started)
        rows.append(self.sample(point, with_input=False))
        pf = _run_test_measure(self.engine, self.engine.pwr.read_pf)
        self.check()
        if not finite(pf) or not 0 <= pf <= 1:
            raise ValueError('积分结束后整机PF无效')
        ports = []
        for port in point['ports']:
            pid = port['port_id']
            ports.append(dict(port_id=pid, voltage=window_mean(rows, pid + ':v', *bounds),
                              current=window_mean(rows, pid + ':i', *bounds),
                              power=window_mean(rows, pid + ':p', *bounds)))
        pout = sum(p['power'] for p in ports)
        if result['pin'] <= 0 or pout > result['pin']:
            raise ValueError('完整窗口总输出功率大于输入功率或输入功率无效')
        result.update(ports=ports, pout=pout, eff=pout / result['pin'] * 100,
                      pf=pf, measurement_source='multiport_load_and_km003c',
                      standard_method={'integration_s': seconds, 'active_acquisition_policy': 'fixed_integration',
                                       'pf_measurement_phase': 'after_stop'},
                      output_window={'begin': bounds[0], 'end': bounds[1], 'samples': len(rows)},
                      quality_reason='逐端口V×I按同一%d秒积分窗口加权，Pin整机一次积分' % seconds)
        return result

    def condition_no_load(self, point):
        policy = 'efficiency_every_zero_5percent'
        if self.detachment is not None:
            return dict(status='skipped', policy=policy, reason='output_connections_already_detached')
        candidates = [p for p in self.points if p['measurement_kind'] == 'active'
                      and (p['ac_v'], p['ac_f']) == (point['ac_v'], point['ac_f'])]
        if not candidates:
            return dict(status='skipped', policy=policy, reason='no_declared_combination_at_input')

        # Use one declared simultaneous allocation; maxima from different
        # combinations cannot safely be negotiated together on a shared DUT.
        def power(candidate):
            return sum(port['voltage'] * port['current'] for port in candidate['ports'])

        rated = self.product.get('rated_power_w')
        if isinstance(rated, bool) or not finite(rated) or rated <= 0:
            raise ValueError('多口空载预处理缺少有效整机额定功率')
        candidate = max(candidates, key=power)
        capacity = power(candidate)
        target_power = min(.05 * rated, capacity)
        ports = [dict(port, current=port['current'] * target_power / capacity)
                 for port in candidate['ports']]
        pulse = dict(candidate, ports=ports, current_tolerance_fraction=.1 * min(
            port['current'] / port['reference_current'] / candidate['derating_factor'] for port in ports))
        self.engine._emit('status', '多口空载预处理 · 按声明组合施加最多5%整机额定功率')
        sample = self.prepare(pulse, with_input=False)
        ratio = sample['pout'] / rated
        duration = discharge_wait_seconds(rated, point['ac_v']) * (.5 / ratio)
        started = time.monotonic()
        self.engine._eff_wait(duration)
        self.check()
        elapsed = time.monotonic() - started
        self.off(release=False)
        return dict(status='completed', policy=policy, rated_power_w=rated, capacitance_uf=rated,
                    bus_voltage_v=400, rated_power_source='frozen_product_and_simultaneous_combination',
                    combination_id=candidate['combination_id'], target_power_w=target_power,
                    measured_power_w=sample['pout'], load_ratio=ratio, requested_duration_s=duration,
                    duration_s=elapsed,
                    ports=[dict(port, protocol='pd' if self.types[port['port_id']] == 'adjustable' else 'fixed')
                           for port in sample['ports']])

    def no_load(self, point):
        conditioning = None if self.use_long_no_load else self.condition_no_load(point)
        self.off()
        if conditioning is None or conditioning['status'] != 'completed':
            self.ac(point)
        evidence = {}
        fixed = [pid for pid in self.channels if self.types[pid] == 'fixed']
        if fixed:
            from .energy_no_load_checkpoint import wait_for_detachment
            if self.detachment is None:
                groups = [dict(ac_v=p['ac_v'], ac_f=p['ac_f']) for p in self.points if p['measurement_kind'] == 'no_load']
                self.detachment = wait_for_detachment(self.engine, groups)
            checkpoint = self.detachment
            evidence.update({pid: dict(verified=True, source='run_bound_operator_checkpoint', evidence=checkpoint) for pid in fixed})
        for pid, channel in self.channels.items():
            if self.types[pid] == 'adjustable':
                release = self.command(channel['pd'].release_cc_for_no_load)
                if (not isinstance(release, tuple) or len(release) < 3
                        or not isinstance(release[2], dict) or release[2].get('status') != 'verified'):
                    raise ValueError('%s CC释放缺少核验证据' % pid)
                adc = _run_test_measure(self.engine, channel['pd'].read_live_measurement)
                if not isinstance(adc, dict) or not finite(adc.get('voltage_v')) or abs(adc['voltage_v']) > .8:
                    raise ValueError('%s 空载CC释放后VBUS未归零' % pid)
                evidence[pid] = dict(verified=True, source='km003c_cc_release_vbus_verified',
                                     release=deepcopy(release[2]), voltage_v=adc['voltage_v'], during=[])

        def verify_vbus(phase=None, elapsed=None):
            self.check()
            for pid, channel in self.channels.items():
                if self.types[pid] == 'adjustable':
                    adc = _run_test_measure(self.engine, channel['pd'].read_live_measurement)
                    if not isinstance(adc, dict) or not finite(adc.get('voltage_v')) or abs(adc['voltage_v']) > .8:
                        raise ValueError('%s 空载窗口中VBUS状态改变' % pid)
                    observation = {'voltage_v': adc['voltage_v']}
                    if phase == 'during':
                        evidence[pid][phase].append(dict(observation, elapsed_s=elapsed))
                    elif phase is not None:
                        evidence[pid][phase] = observation

        settle_s = 0
        if self.use_long_no_load and is_cn_energy(self.config):
            begin = time.monotonic()
            while time.monotonic() - begin < NO_LOAD_SETTLE_SECONDS:
                self.engine._eff_wait(min(5, NO_LOAD_SETTLE_SECONDS - (time.monotonic() - begin)))
                verify_vbus()
            settle_s = time.monotonic() - begin

        def monitor(elapsed):
            verify_vbus('during', elapsed)

        verify_vbus('before')
        result = acquire_input_power(self.engine, self.no_load_seconds, monitor,
                                     minimum_seconds=300 if self.use_long_no_load else 1)
        verify_vbus('after')
        result['no_load_connection'] = {'ports': evidence}
        result['standard_method'] = {
            'use_long_no_load_integration': self.use_long_no_load,
            'no_load_acquisition_policy': ('standard_long_integration' if self.use_long_no_load
                                           else 'ordinary_efficiency'),
            'integration_s': self.no_load_seconds, 'no_load_settle_s': settle_s,
        }
        if conditioning is not None:
            result['no_load_preconditioning'] = conditioning
        return result

    def execute(self):
        try:
            with self.engine._eff_owned_acquisition():
                for n, point in enumerate(self.points, 1):
                    self.check()
                    self.engine._emit('status', '多口能效 %d/%d · AC%gV/%gHz · %s' % (
                        n, self.total_points, point['ac_v'], point['ac_f'],
                        '全端口空载' if point['measurement_kind'] == 'no_load' else '%s · %g%%负载' % (point['combination_id'], point['load_percent'])))
                    try:
                        result = self.no_load(point) if point['measurement_kind'] == 'no_load' else self.active(point)
                    except _TestStopped:
                        raise
                    except Exception as error:
                        self.emit(n, point, dict(measurement_status='invalid', error=[str(error)], error_reason=str(error)))
                        raise
                    self.emit(n, point, result)
        finally:
            # The outer lifecycle still owns one final cleanup. Attempt every port here
            # without letting one failed OFF prevent the remaining OFF/zero commands.
            pending = sys.exc_info()[0] is not None
            try:
                self.off()
            except Exception as error:
                if not pending:
                    raise
                self.errors += 1
                report_failure(self.engine, '多口收尾失败', str(error), phase='cleanup')

    def emit(self, n, point, result):
        self.execution_order += 1
        record = dict(result)
        record.update(record_time_fields())
        record.update(n=n, planned_n=n, execution_order=self.execution_order,
                      ac_v=point['ac_v'], ac_f=point['ac_f'], point_id=point['point_id'], multiport=True)
        self.engine._emit('data', record)
        self.processed.add(n)
        self.engine._emit('progress', len(self.processed), self.total_points)

    def finalize_failures(self):
        return self.errors
