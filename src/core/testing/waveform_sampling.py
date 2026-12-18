"""Fresh waveform windows and frozen, traceable extrema without cached readings."""
from dataclasses import dataclass
import math
import statistics

from .single_io import check_running, clock, command, measure, wait
from .single_plan import count, number


OUTPUT_VOLTAGE_TOLERANCE_PCT = 20.0


def finite(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def offset_limit(vdiv):
    return 2.0 if vdiv <= .1 else (20.0 if vdiv <= 1 else 200.0)


@dataclass(frozen=True)
class SamplingPolicy:
    interval: float = 0.2
    timeout: float = 12.0
    count: int = 1
    retries: int = 3

    @classmethod
    def from_config(cls, cfg):
        policy = cls(number(cfg.get('sample_interval_s', .2), '采样间隔', .05, 2),
                     number(cfg.get('measurement_timeout_s', 12), '采集时限', 2, 60),
                     count(cfg.get('sample_count', 1), '有效样本数', 1, 25),
                     count(cfg.get('max_retries', 3), '最大尝试次数', 1, 5))
        if (policy.count - 1) * policy.interval >= policy.timeout:
            raise ValueError('采集时限不足以完成要求的独立样本间隔')
        return policy


class WaveformQualityError(ValueError):
    def __init__(self, reason, diagnostics=None):
        super().__init__(reason)
        self.diagnostics = dict(diagnostics or {})


def normalize_waveform(raw, kind, bounds):
    if not isinstance(raw, dict):
        raise WaveformQualityError('示波器未返回新鲜测量值')
    result = {}
    required = ('vpp', 'vmin', 'vmax') if kind == 'ripple' else ('vmin', 'vmax')
    for key in required:
        value = raw.get(key)
        if not finite(value):
            raise WaveformQualityError('示波器%s读数缺失或非有限数值' % key)
        result[key] = float(value)
    if result['vmax'] < result['vmin']:
        raise WaveformQualityError('示波器最大/最小值倒挂')
    span = result['vmax'] - result['vmin']
    if kind == 'ripple' and result['vpp'] < 0:
        raise WaveformQualityError('纹波峰峰值为负数')
    if kind == 'dynamic':
        result['vpp'] = span
    # A missing or clipped screen is a data-quality failure, not a DUT judgment.
    vdiv, offset = bounds
    if not finite(vdiv) or vdiv <= 0 or not finite(offset):
        raise WaveformQualityError('示波器档位/偏置回读无效，不能确认削波状态')
    half = 4.0 * vdiv
    center = -offset
    margin = .1 * vdiv
    clipped = result['vmin'] <= center - half + margin or result['vmax'] >= center + half - margin
    result['clipped'] = clipped
    if clipped:
        raise WaveformQualityError('波形触及屏幕边界，峰峰值可能被削小', result)
    if kind == 'ripple' and abs(result['vpp'] - span) > max(.002, span * .1):
        raise WaveformQualityError(
            '同帧纹波峰峰值与最大/最小值不一致: PKPK %.6gV，MAX−MIN %.6gV' %
            (result['vpp'], span), {'clipped': False, 'waveform_inconsistent': True})
    result.update({'vdiv': float(vdiv), 'offset': float(offset)})
    return result


def load_sample(engine, target_current, *, target_voltage=None, tolerance_pct=10):
    raw = measure(engine, engine.load.read_vi)
    if not isinstance(raw, (tuple, list)) or len(raw) < 2:
        raise WaveformQualityError('电子负载未返回有效V/I回读')
    voltage, current = raw[:2]
    if not finite(voltage) or voltage <= 0 or not finite(current) or current < 0:
        raise WaveformQualityError('电子负载V/I读数缺失或无效')
    if isinstance(target_current, tuple):
        low, high = target_current
        tolerance = max(.03, high * tolerance_pct / 100)
        if not low - tolerance <= current <= high + tolerance:
            raise WaveformQualityError('动态负载电流超出设置范围: %.3f~%.3fA 实际%.3fA' % (low, high, current))
    else:
        tolerance = max(.03, target_current * tolerance_pct / 100)
        if abs(current - target_current) > tolerance:
            raise WaveformQualityError('负载电流未达到设定值: 请求%.3fA 实际%.3fA' % (target_current, current))
    if target_voltage is not None:
        tolerance = target_voltage * OUTPUT_VOLTAGE_TOLERANCE_PCT / 100
        difference = abs(voltage - target_voltage)
        if difference > tolerance and not math.isclose(difference, tolerance, rel_tol=1e-12, abs_tol=1e-12):
            raise WaveformQualityError('输出电压超出±20%%范围: 请求%.3fV，允许%.3f~%.3fV，实际%.3fV' % (
                target_voltage, target_voltage - tolerance, target_voltage + tolerance, voltage))
    return {'vout': float(voltage), 'iout': float(current)}


def assess_steady(rows, kind):
    """Require bounded dispersion and trend; retain the measured worst envelope."""
    if len(rows) < 3:
        return False, '有效样本不足'
    keys = ('vpp', 'vout', 'iout') if kind == 'ripple' else ('vmin', 'vmax', 'vout')
    for key in keys:
        values = [row[key] for row in rows]
        median = statistics.median(values)
        floor = .001 if key == 'vpp' else (.03 if key == 'iout' else .05)
        relative = .2 if key == 'vpp' else (.02 if key in ('vout', 'iout') else .01)
        tolerance = max(floor, abs(median) * relative)
        spread = max(values) - min(values)
        # Compare early/late robust halves, so one outlier cannot invent a trend.
        split = max(1, len(values) // 2)
        trend = abs(statistics.median(values[-split:]) - statistics.median(values[:split]))
        if spread > 2 * tolerance or trend > tolerance:
            return False, '%s尚未稳定: 极差%.6g，前后变化%.6g' % (key, spread, trend)
    return True, '有效窗口的波形、输出电压及负载回读均稳定'


def confirm_frozen_window(rows, kind, values, loaded):
    """A new frozen frame must still satisfy the window used to claim stability."""
    frozen = {**values, **loaded}
    stable, reason = assess_steady([*rows, frozen], kind)
    if not stable:
        raise WaveformQualityError('冻结帧偏离稳态窗口: %s' % reason,
                                   {'steady': False, 'steady_reason': reason,
                                    'frozen_consistent': False, 'samples': len(rows)})
    return True


def fresh_window(engine, kind, policy, channel, target_current, target_voltage=None, trigger='AUTO'):
    """No worker/Future can outlive a point: each typed query completes in order."""
    started = clock(engine).monotonic()
    rows, rejected = [], []
    last_reason = '有效样本不足'
    next_sample = started
    while clock(engine).monotonic() - started < policy.timeout:
        check_running(engine)
        wait(engine, max(0, next_sample - clock(engine).monotonic()))
        sample_started = clock(engine).monotonic()
        try:
            if trigger in ('SINGLE', 'NORM'):
                if trigger == 'SINGLE':
                    command(engine, engine.scope.set_trigger_mode, 'SINGLE')
                while True:
                    state = measure(engine, engine.scope.get_trigger_status)
                    if state is True:
                        break
                    if state is None:
                        raise WaveformQualityError('示波器无法回读新周期触发状态')
                    if clock(engine).monotonic() - started >= policy.timeout:
                        raise WaveformQualityError('示波器新周期未触发')
                    wait(engine, min(.1, policy.interval))
            raw = measure(engine, engine.scope.get_measurements, channel)
            bounds = measure(engine, engine.scope.get_vdiv_ofst, channel)
            row = normalize_waveform(raw, kind, bounds)
            row.update(load_sample(engine, target_current, target_voltage=target_voltage))
            row['t'] = clock(engine).monotonic() - started
            rows.append(row)
            rows = rows[-policy.count:]
            if len(rows) == policy.count:
                steady, last_reason = assess_steady(rows, kind)
                if steady:
                    return rows, {'steady': True, 'steady_reason': last_reason,
                                  'samples': len(rows), 'rejected_samples': len(rejected),
                                  'sample_reasons': rejected[-5:],
                                  'measurement_duration_s': round(clock(engine).monotonic() - started, 3)}
        except WaveformQualityError as error:
            last_reason = str(error)
            rejected.append(last_reason)
            rows.clear()  # Never combine an old point/window with recovery readings.
            if error.diagnostics.get('clipped'):
                raise
        if kind == 'dynamic':
            # Each sample still rearms and verifies its own acquisition. Slow
            # synchronous I/O already supplies the minimum start-to-start gap;
            # anchor to the actual start so missed slots cannot cause bursts.
            next_sample = max(sample_started + policy.interval, clock(engine).monotonic())
        else:
            # Preserve the existing ripple interval after completed I/O.
            next_sample = max(next_sample + policy.interval, clock(engine).monotonic() + policy.interval)
    raise WaveformQualityError('采集超时: %s' % last_reason,
                               {'steady': False, 'steady_reason': last_reason, 'samples': len(rows),
                                'rejected_samples': len(rejected), 'sample_reasons': rejected[-5:],
                                'measurement_duration_s': round(clock(engine).monotonic() - started, 3)})


def freeze_measurement(engine, kind, channel):
    """Read extrema from the stopped acquisition that the PNG will contain."""
    command(engine, engine.scope.write, 'STOP', energize=False)
    check_running(engine)
    wait(engine, .1)
    return normalize_waveform(measure(engine, engine.scope.get_measurements, channel), kind,
                              measure(engine, engine.scope.get_vdiv_ofst, channel))


def envelope(cycles):
    if not cycles:
        raise WaveformQualityError('动态采集没有有效周期')
    low = min(cycles, key=lambda row: (row['vmin'], row['cycle']))
    high = max(cycles, key=lambda row: (row['vmax'], -row['cycle']))
    return {'vmin': low['vmin'], 'vmax': high['vmax'],
            'vpp': high['vmax'] - low['vmin'], 'min_cycle': low['cycle'],
            'max_cycle': high['cycle']}
