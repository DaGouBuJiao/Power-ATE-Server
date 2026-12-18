"""Pure statistics for efficiency points; valid burst samples are never trimmed."""
import math
import statistics


# A bounded screening window, not a guarantee against arbitrarily long/short
# bursts. Keep every observation in this window, including transient peaks.
STEADY_OBSERVATION_SECONDS = 6.0
STEADY_MAX_SAMPLE_GAP_SECONDS = 2.0
STEADY_MAX_MEAN_INTERVAL_SECONDS = 1.25
MAX_SEQUENTIAL_SAMPLE_SECONDS = 1.0


def sample_timing_valid(sample):
    """Legacy callers have instantaneous samples; live reads carry their span."""
    keys = ('sample_started_at', 'sample_finished_at', 'sample_duration_s')
    if not any(key in sample for key in keys):
        return True
    if not all(finite(sample.get(key)) for key in keys):
        return False
    duration = sample['sample_finished_at'] - sample['sample_started_at']
    return (0 <= duration <= MAX_SEQUENTIAL_SAMPLE_SECONDS
            and abs(duration - sample['sample_duration_s']) < 1e-6)


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def sample_valid(sample, target_current=None, target_voltage=None):
    if not sample_timing_valid(sample):
        return False
    if not all(finite(sample.get(key)) for key in ('t', 'pin', 'vout', 'iout')):
        return False
    if sample['pin'] <= 0 or sample['vout'] <= 0 or sample['iout'] < 0:
        return False
    if target_current is not None and abs(sample['iout'] - target_current) > max(0.02, abs(target_current) * 0.03):
        return False
    if target_voltage:
        tolerance = target_voltage * 0.20
        if not target_voltage - tolerance <= sample['vout'] <= target_voltage + tolerance:
            return False
    return True


def time_mean(samples, key):
    """Trapezoidal time mean, with one observation used only for diagnostics."""
    if not samples:
        raise ValueError('没有有效样本')
    values = [row[key] for row in samples]
    if not all(finite(value) for value in values):
        raise ValueError('样本包含非有限数值')
    if len(samples) == 1:
        return values[0]
    duration = samples[-1]['t'] - samples[0]['t']
    if duration <= 0 or any(b['t'] <= a['t'] for a, b in zip(samples, samples[1:])):
        raise ValueError('采样时间必须严格递增')
    return sum((a[key] + b[key]) * 0.5 * (b['t'] - a['t'])
               for a, b in zip(samples, samples[1:])) / duration


def summarize(samples, *, output_key=None):
    if output_key is None:
        rows = [dict(row, pout=row['vout'] * row['iout']) for row in samples]
        keys = ('pin', 'vout', 'iout', 'pout')
    else:
        rows = [dict(row, pout=row[output_key]) for row in samples]
        keys = ('pin', 'pout')
    result = {key: time_mean(rows, key) for key in keys}
    result['eff'] = 100 * result['pout'] / result['pin']
    result['samples'] = len(rows)
    result['measurement_duration_s'] = rows[-1]['t'] - rows[0]['t']
    for key in ('pin', 'pout'):
        result[key + '_std_w'] = statistics.pstdev(row[key] for row in rows)
    result['eff_std_pct'] = statistics.pstdev(100 * row['pout'] / row['pin'] for row in rows)
    spans = [row['sample_duration_s'] for row in rows if finite(row.get('sample_duration_s'))]
    if spans:
        result['sampling_mode'] = 'sequential'
        result['sample_duration_max_s'] = max(spans)
    return result


def robust_slope(rows, key):
    """Theil-Sen trend tolerates an isolated spike without hiding its energy."""
    return statistics.median((b[key] - a[key]) / (b['t'] - a['t'])
                             for i, a in enumerate(rows) for b in rows[i + 1:]
                             if b['t'] > a['t']) if len(rows) > 1 else 0.0


def assess_steady(samples, cfg, *, output_key=None):
    if (any(not finite(row.get('t')) for row in samples)
            or any(b['t'] <= a['t'] for a, b in zip(samples, samples[1:]))):
        return False, '采样时间必须有效且严格递增', None
    if any(not sample_timing_valid(row) for row in samples):
        return False, '顺序读取时间跨度超过1秒或时间信息无效，测量时序不确定', None
    size = max(6, min(20, int(cfg.get('window_size', 6))))
    rows = samples[-size:]
    if len(rows) < size:
        return False, '有效样本不足(%d/%d)' % (len(rows), size), None
    # The sample count alone can describe a quiet gap between bursts. Faster
    # polling must retain the full observation span, never just its quiet tail.
    if rows[-1]['t'] - rows[0]['t'] < STEADY_OBSERVATION_SECONDS:
        for count in range(size + 1, len(samples) + 1):
            rows = samples[-count:]
            if rows[-1]['t'] - rows[0]['t'] >= STEADY_OBSERVATION_SECONDS:
                break
    stats = summarize(rows, output_key=output_key)
    duration = stats['measurement_duration_s']
    if duration < STEADY_OBSERVATION_SECONDS:
        return False, '独立采样时间窗不足6秒', stats
    gaps = [b['t'] - a['t'] for a, b in zip(rows, rows[1:])]
    if max(gaps) > STEADY_MAX_SAMPLE_GAP_SECONDS:
        return False, '有效采样时间窗存在超过2秒的采样空缺', stats
    if duration / (len(rows) - 1) > STEADY_MAX_MEAN_INTERVAL_SECONDS:
        return False, '有效采样覆盖密度不足(平均间隔超过1.25秒)', stats
    if not 0 <= stats['eff'] <= 100:
        return False, '平均效率超出0~100%，检查输入与输出采样一致性', stats
    tolerance = float(cfg.get('pin_pout_std', 0.08))
    eff_tolerance = float(cfg.get('stability_threshold', 0.05))
    if stats['eff_std_pct'] > eff_tolerance:
        return False, '效率波动%.4f%%超过%.4f%%' % (stats['eff_std_pct'], eff_tolerance), stats
    if output_key is None:
        rows = [dict(row, pout=row['vout'] * row['iout']) for row in rows]
    else:
        rows = [dict(row, pout=row[output_key]) for row in rows]
    midpoint = max(2, len(rows) // 2)
    left_eff = statistics.mean(100 * row['pout'] / row['pin'] for row in rows[:midpoint])
    right_eff = statistics.mean(100 * row['pout'] / row['pin'] for row in rows[midpoint:])
    if abs(left_eff - right_eff) > float(cfg.get('convergence_threshold', 0.05)):
        return False, '前后半窗平均效率尚未收敛', stats
    for key in ('pin', 'pout'):
        limit = max(tolerance, abs(stats[key]) * 0.0015)
        if stats[key + '_std_w'] > limit:
            return False, '%s波动%.4fW超过%.4fW' % (key, stats[key + '_std_w'], limit), stats
        if cfg.get('check_trend', True):
            # A narrow standard deviation alone can accept a monotonic transient.
            span = abs(robust_slope(rows, key)) * duration
            drift_limit = max(0.01, abs(stats[key]) * 0.002)
            if span > drift_limit:
                return False, '%s仍在漂移(时间窗变化%.4fW)' % (key, span), stats
            left = statistics.mean(row[key] for row in rows[:midpoint])
            right = statistics.mean(row[key] for row in rows[midpoint:])
            if abs(left - right) > max(0.02, abs(stats[key]) * 0.002):
                return False, '%s前后半窗均值尚未收敛' % key, stats
    return True, '有效样本、波动与时间趋势均收敛', stats


def integration_agrees(previous, current):
    """Compare independent energy windows using absolute and relative limits."""
    limit = max(0.005, max(abs(previous), abs(current)) * 0.005)
    return abs(previous - current) <= limit


def persistent_noise_requires_integration(samples, cfg):
    """Recognize stationary noise, never accept it as a steady measurement.

    Two disjoint full windows must both fail the existing efficiency-noise
    limit, with stable means, negligible trends and no rapidly falling noise.
    A transient, missing data or a single spike must keep the normal deadline.
    The caller may only defer this point for later *complete* energy windows.
    """
    size = max(6, min(20, int(cfg.get('window_size', 6))))
    if len(samples) < size * 2 or samples[-1]['t'] - samples[0]['t'] < 10:
        return False
    windows = (samples[-size * 2:-size], samples[-size:])
    threshold = float(cfg.get('stability_threshold', 0.05))
    summaries = []
    for window in windows:
        if not all(sample_valid(row) for row in window):
            return False
        rows = [dict(row, pout=row['vout'] * row['iout']) for row in window]
        stats = summarize(rows)
        duration = stats['measurement_duration_s']
        if duration < 1.5 or not 0 <= stats['eff'] <= 100 or stats['eff_std_pct'] <= threshold:
            return False
        for key in ('pin', 'pout'):
            if abs(robust_slope(rows, key)) * duration > max(0.01, abs(stats[key]) * 0.002):
                return False
        summaries.append(stats)
    before, after = summaries
    # Noise that is shrinking is a settling transient, not stationary input.
    if min(before['eff_std_pct'], after['eff_std_pct']) < max(before['eff_std_pct'], after['eff_std_pct']) * 0.5:
        return False
    if abs(before['eff'] - after['eff']) > float(cfg.get('convergence_threshold', 0.05)):
        return False
    return all(abs(before[key] - after[key]) <= max(0.02, abs(after[key]) * 0.002)
               for key in ('pin', 'pout'))


def invalid_sample_reason(sample, target_current=None, target_voltage=None):
    """Explain the actual failing observation without weakening the gates."""
    reasons = []
    if not sample_timing_valid(sample):
        reasons.append('顺序读取时间跨度超过1秒或时间信息无效，测量时序不确定')
    for key, label in (('t', '采样时间'), ('pin', '输入功率Pin'), ('vout', '输出电压Vout'), ('iout', '输出电流Iout')):
        if not finite(sample.get(key)):
            reasons.append('%s无有效读数(%r)' % (label, sample.get(key)))
    pin, voltage, current = (sample.get(key) for key in ('pin', 'vout', 'iout'))
    if finite(pin) and pin <= 0:
        reasons.append('输入功率Pin=%.6gW，不能计算瞬时效率' % pin)
    if finite(voltage):
        if voltage <= 0:
            reasons.append('输出电压Vout=%.6gV' % voltage)
        elif target_voltage and abs(voltage - target_voltage) > abs(target_voltage) * .20:
            reasons.append('输出电压Vout=%.6gV，目标%.6gV±20%%' % (voltage, target_voltage))
    if finite(current):
        if current < 0:
            reasons.append('输出电流Iout=%.6gA' % current)
        elif target_current is not None and abs(current - target_current) > max(.02, abs(target_current) * .03):
            reasons.append('输出电流Iout=%.6gA，目标%.6gA，允许偏差%.6gA' % (
                current, target_current, max(.02, abs(target_current) * .03)))
    return '；'.join(reasons) or '读数未满足有效采样条件'
