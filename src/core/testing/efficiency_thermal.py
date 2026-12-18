"""Thermal settling of independent full-load electrical summary windows.

This checks drift over time; short electrical sample convergence alone cannot
establish thermal stability. Limits are 0.5% or 0.02 W for input/output power,
and 0.15 percentage points for efficiency, over at least 20 seconds.
"""
import math
import statistics


def assess_thermal_window(windows):
    """Return (stable, reason), without changing caller-owned summaries."""
    rows = list(windows)[-6:]
    if len(rows) < 3:
        return False, '独立热稳定窗口不足3个'
    for row in rows:
        for field in ('t', 'pin', 'pout', 'eff'):
            value = row.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                return False, '热稳定窗口%s不是有限有效数值' % field
        if row['pin'] <= 0 or row['pout'] < 0 or not 0 <= row['eff'] <= 100:
            return False, '热稳定窗口功率或效率超出有效范围'
    if any(b['t'] <= a['t'] for a, b in zip(rows, rows[1:])):
        return False, '热稳定窗口时间未严格递增'
    span = rows[-1]['t'] - rows[0]['t']
    if span < 20:
        return False, '热稳定时间跨度%.1fs不足20s' % span
    half = len(rows) // 2
    for field, name in (('pin', 'Pin'), ('pout', 'Pout'), ('eff', '效率')):
        values = [row[field] for row in rows]
        center = statistics.median(values)
        limit = .15 if field == 'eff' else max(abs(center) * .005, .02)
        slopes = [(b[field] - a[field]) / (b['t'] - a['t'])
                  for index, a in enumerate(rows) for b in rows[index + 1:]]
        drift = abs(statistics.median(slopes)) * span
        shift = abs(statistics.fmean(values[-half:]) - statistics.fmean(values[:half]))
        scatter = statistics.median(abs(value - center) for value in values) * 1.4826
        peak = max(abs(value - center) for value in values)
        # A robust trend resists a single transient. Front/back means and MAD
        # additionally reject noisy or oscillating windows with no net slope.
        # With only three windows an isolated excursion has zero MAD and can
        # also have zero net slope. Do not declare it thermally settled merely
        # because both endpoints match; allow at most a bounded 3x transient.
        if max(drift, shift, scatter) > limit or peak > 3 * limit:
            unit = '百分点' if field == 'eff' else 'W'
            return False, '%s热漂移/均值变化/波动 %.4g/%.4g/%.4g%s (限%.4g%s)，单窗偏离%.4g%s(限%.4g%s)' % (
                name, drift, shift, scatter, unit, limit, unit, peak, unit, 3 * limit, unit)
    return True, '连续%d个独立窗口、%.1fs跨度，Pin/Pout与效率热漂移均收敛' % (len(rows), span)
