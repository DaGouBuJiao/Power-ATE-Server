"""Pure IT8500+ continuous-transition timing, without instrument I/O.

Programming guide section 3.11 encodes each dwell as an unsigned 16-bit
count of 0.1ms. Values are rounded to the nearest count, as in the existing
driver, but never clamped. Actual values describe those encoded counts;
they are programmed values, not a measured waveform frequency or duty.
"""
from .test_parameter_values import number


def quantize_dynamic_timing(freq_hz, duty_pct):
    frequency = number(freq_hz, '动态频率', 0.1, 1000)
    duty = number(duty_pct, '动态占空比', 0, 100)
    if not 0 < duty < 100:
        raise ValueError('动态占空比必须大于0且小于100%')
    first = int(round(duty * 100.0 / frequency))
    second = int(round((100.0 - duty) * 100.0 / frequency))
    for label, ticks in (('T1', first), ('T2', second)):
        if not 1 <= ticks <= 65535:
            raise ValueError('%s量化后需在1~65535个0.1ms tick内；请调整频率或占空比' % label)
    return {
        't1_ticks': first,
        't2_ticks': second,
        'freq_hz_actual': 10000.0 / (first + second),
        'duty_pct_actual': 100.0 * first / (first + second),
    }
