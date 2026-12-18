"""Observed falling 9V knee must not be accepted as a nontrip bracket."""
import pytest

from src.core.testing.ocp_scan import ScanFailure, ScanOptions, voltage_batch
from tests.unit.test_single_ocp_contracts import FakeEngine


def batch(values, *, fallback=0):
    engine = FakeEngine()
    iterator = iter(values)
    engine._read_vout_load = lambda retries=0: next(iterator, fallback)
    return engine, voltage_batch


def test_observed_9v_trace_waits_at_same_current_until_real_collapse():
    engine, read = batch([6.877, 6.472, 4.391, .562, 0, 0, 0])
    result = read(engine, ScanOptions(measurement_timeout_s=2), threshold=1.8226)
    assert result['triggered'] is True and result['value'] == 0
    assert result['samples'] == [.562, 0, 0] or result['samples'] == [0, 0, 0]
    assert result['rejected'] >= 3
    assert engine._single_clock.now == pytest.approx(1)
    assert not any(event[0] == 'current' for event in engine.events)


def test_foldback_that_settles_above_threshold_remains_a_real_nontrip():
    engine, read = batch([9, 7, 5.1, 5.02, 5.01, 5.0], fallback=5)
    result = read(engine, ScanOptions(measurement_timeout_s=2), threshold=1.8)
    assert result['triggered'] is False and result['value'] == pytest.approx(5)
    assert result['samples'] == [5.01, 5.0, 5]


def test_oscillating_nontrip_is_bounded_and_cannot_advance_current():
    engine = FakeEngine()
    engine._read_vout_load = lambda retries=0: 4 if int(round(engine._single_clock.now * 5)) % 2 else 7
    with pytest.raises(ScanFailure, match='仍在变化'):
        voltage_batch(engine, ScanOptions(measurement_timeout_s=2), threshold=1.8)
    assert not any(event[0] == 'current' for event in engine.events)
    assert engine._single_clock.now <= 2.1


def test_observed_20v_slow_decline_inside_two_percent_is_not_a_nontrip():
    engine, read = batch([19.024, 18.882, 18.771, 18.70, 18.60, 2, 0, 0])
    result = read(engine, ScanOptions(measurement_timeout_s=3), threshold=4)
    assert result['triggered'] and result['value'] == 0
    assert result['rejected'] >= 3
    assert engine._single_clock.now > .4


def test_small_adc_noise_and_steady_foldback_are_still_accepted():
    engine, read = batch([19.548, 19.547, 19.547], fallback=19.547)
    result = read(engine, ScanOptions(), threshold=4)
    assert result['triggered'] is False and result['rejected'] == 0
