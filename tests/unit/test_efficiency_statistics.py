import math

import pytest

from src.core.testing.efficiency_statistics import (
    assess_steady, integration_agrees, persistent_noise_requires_integration,
    sample_valid, summarize, time_mean,
)


def row(t, pin=10, pout=9):
    return {'t': t, 'pin': pin, 'vout': 5.0, 'iout': pout / 5}


def test_stable_dc_requires_time_coverage_then_returns_ratio_of_power_means():
    samples = [row(i * 1.2) for i in range(6)]
    good, _, stats = assess_steady(samples, {})
    assert good and stats['samples'] == 6 and stats['eff'] == pytest.approx(90)
    assert not assess_steady(samples[:5], {})[0]
    assert not assess_steady([row(i * 0.1) for i in range(6)], {})[0]


def test_constant_efficiency_ratio_does_not_hide_monotonic_power_transient():
    samples = [row(i * 1.2, 10 + i * 0.01, 9 + i * 0.009) for i in range(6)]
    good, reason, stats = assess_steady(samples, {})
    assert stats['eff_std_pct'] < 1e-9
    assert not good and '漂移' in reason


def test_valid_intermitent_power_is_preserved_and_not_median_trimmed():
    samples = [row(i, pin) for i, pin in enumerate([1, 1, 1, 17, 1, 1])]
    # All the pulse energy remains in the time mean, even though the median is 1W.
    assert time_mean(samples, 'pin') == pytest.approx(4.2)
    assert not assess_steady(samples, {})[0]


def test_irregular_sampling_uses_elapsed_time_and_mean_of_instantaneous_products():
    samples = [row(0, 10, 9), row(1, 20, 8), row(4, 20, 8)]
    stats = summarize(samples)
    assert stats['pin'] == 18.75 and stats['pout'] == 8.125
    assert stats['eff'] == pytest.approx(8.125 / 18.75 * 100)
    assert stats['eff'] != pytest.approx(sum(100 * x['vout'] * x['iout'] / x['pin'] for x in samples) / 3)


@pytest.mark.parametrize('value', [None, math.nan, math.inf, True, '1.5'])
def test_bad_or_missing_power_is_never_a_valid_zero_sample(value):
    assert not sample_valid(row(0, value), 1.8, 5)


def test_output_target_gate_and_time_ordering():
    assert sample_valid(row(0), 1.8, 5)
    assert not sample_valid(row(0), 0.3, 5)
    assert not sample_valid(row(0), 1.8, 20)
    with pytest.raises(ValueError):
        time_mean([row(1), row(1)], 'pin')


@pytest.mark.parametrize('voltage, valid', [
    (math.nextafter(4.0, -math.inf), False), (4.0, True),
    (5.4, True), (5.456, True), (5.8, True),
    (6.0, True), (math.nextafter(6.0, math.inf), False),
    (None, False), (math.nan, False), (math.inf, False),
])
def test_five_volt_efficiency_window_accepts_four_through_six_volts(voltage, valid):
    sample = dict(row(0), vout=voltage, iout=3.0)
    assert sample_valid(sample, 3.0, 5.0) is valid


@pytest.mark.parametrize('target', [3.3, 5, 9, 12, 15, 20, 28, 36, 48])
def test_all_voltage_windows_accept_twenty_percent_inclusive_boundaries(target):
    low, high = target - target * 0.20, target + target * 0.20
    for voltage in (low, target, high):
        assert sample_valid(dict(row(0), vout=voltage), 1.8, target)
    for voltage in (math.nextafter(low, -math.inf), math.nextafter(high, math.inf)):
        assert not sample_valid(dict(row(0), vout=voltage), 1.8, target)


def test_five_volt_compensation_does_not_bypass_current_or_input_power_checks():
    sample = dict(row(0), vout=5.456, iout=3.0)
    assert not sample_valid(dict(sample, iout=2.8), 3.0, 5)
    assert not sample_valid(dict(sample, pin=0), 3.0, 5)


def test_measured_noise_requires_two_independent_stable_mean_windows():
    powers = [10, 10.04, 10.04, 10, 10, 10.04] * 2
    samples = [row(index, power) for index, power in enumerate(powers)]
    assert persistent_noise_requires_integration(samples, {})
    assert not assess_steady(samples, {})[0]  # Noise never masquerades as steady.
    assert not persistent_noise_requires_integration(samples[:6], {})
    assert not persistent_noise_requires_integration(
        [dict(sample, t=sample['t'] / 2) for sample in samples], {})


@pytest.mark.parametrize('powers', [
    [10] * 12,
    [10 + index * .1 for index in range(12)],
    [10] * 11 + [12],
    [10, 10.04, 10.04, 10, 10, 10.04] + [10] * 6,
])
def test_stable_samples_transients_and_isolated_spikes_do_not_authorize_noise_integration(powers):
    samples = [row(index, power) for index, power in enumerate(powers)]
    assert not persistent_noise_requires_integration(samples, {})


def test_independent_integration_windows_compare_relative_and_noise_floor():
    assert integration_agrees(1.70, 1.707)
    assert not integration_agrees(1.70, 1.75)
    assert integration_agrees(0.01, 0.013)
