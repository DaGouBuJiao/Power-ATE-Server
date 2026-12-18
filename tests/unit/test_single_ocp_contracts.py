"""OCP contracts using a latched fake DUT and a deterministic virtual clock."""
import math
import threading
from types import SimpleNamespace

import pytest

from src.core.ocp_logic import current_grid, finite_voltage
from src.core.testing.commands import _TestStopped
from src.core.testing.ocp import OcpFlow
from src.core.testing.ocp_scan import OcpScanner, ScanFailure, ScanOptions, voltage_batch
from src.core.testing.single_plan import build_single_plan


class VirtualClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeLoad:
    def __init__(self, engine):
        self.engine, self._connected = engine, True
        self.current, self.on, self.latched = 0, False, False
        self.trip = 1.06
        self.missing = False
        self.noise = []
        self.recovery_failed = False
        self.failed_commands = 0

    def set_current(self, value):
        self.engine.events.append(('current', value))
        if value > 0 and self.failed_commands:
            self.failed_commands -= 1
            raise RuntimeError('CURRENT write timeout')
        self.current = value
        return True

    def set_output(self, on):
        self.engine.events.append(('load', on, self.current))
        self.on = on
        if not on and not self.recovery_failed:
            self.latched = False
        return True

    def read_vi(self):
        self.engine.reads += 1
        if self.engine.cancel_at == self.engine.reads:
            self.engine.running = False
        if self.on and self.current >= self.trip:
            self.latched = True
        voltage = 0.3 if self.latched else self.engine.voltage
        if self.on and self.missing:
            voltage = None
        elif self.on and self.noise:
            voltage = self.noise.pop(0)
        self.engine.events.append(('voltage', self.current, voltage))
        return voltage, self.current if self.on else 0


class FakeEngine(OcpFlow):
    def __init__(self):
        self._single_clock = VirtualClock()
        self.running = True
        self.events, self.reads, self.cancel_at = [], 0, None
        self._measurement_cycle_lock = threading.RLock()
        self.voltage = 5.0
        self.load = FakeLoad(self)
        self.ac = SimpleNamespace(_connected=True, set_vf=self.ac_vf, set_output=self.ac_output)
        self.pd = SimpleNamespace(_connected=True, _current_protocol='pd',
                                  set_voltage=self.pd_voltage, set_protocol=self.pd_protocol)
        self._meas_paused = False
        self.cleanup_count = 0

    def ac_vf(self, voltage, frequency):
        self.events.append(('ac_vf', voltage, frequency))
        return True

    def ac_output(self, on):
        self.events.append(('ac', on))
        return True

    def pd_protocol(self, value):
        self.events.append(('protocol', value))
        self.pd._current_protocol = value
        return True, None

    def pd_voltage(self, voltage, force=False, required_current=None, request_retries=3):
        if required_current is not None or request_retries == 0:
            self.events.append(('pd_contract', voltage, required_current, request_retries))
        else:
            self.events.append(('pd_voltage', voltage, force))
        self.voltage = voltage
        return voltage * 1000, None

    def _set_pd_voltage_with_em_switch(self, voltage, ac_v, ac_f, force=False):
        return self.pd_voltage(voltage, force)

    def _ensure_pd_connected(self):
        return True, None

    def _reconnect_test_device(self, name, device):
        self.events.append(('reconnect', name))
        return True, None

    def _ac_voltage_gate(self, voltage, frequency, tag=''):
        return True, voltage, None

    def _emit(self, kind, *values):
        self.events.append((kind, *values))

    def _test_cleanup(self, use_pd, errors, reset_ocp=False):
        self.cleanup_count += 1
        self.load.set_output(False)
        self.load.set_current(0)
        self.ac_output(False)
        self.events.append(('done', errors))
        self.running = False
        self._meas_paused = False


@pytest.fixture
def engine():
    return FakeEngine()


def config(**overrides):
    return {'vf_groups': [(0, 230, 50)], 'use_pd': False, 'rated_current': 1,
            'step_wait': 0.05, 'settle_time': 0, 'recover_timeout': 1,
            'measurement_timeout_s': 2, 'sample_interval_s': 0.05, **overrides}


def records(engine):
    return [event[1] for event in engine.events if event[0] == 'ocp_data']


def test_real_bracket_trip_and_independent_confirmations(engine):
    engine._ocp_test_loop(config())
    record, = records(engine)
    assert record['valid'] and record['confirmed'] and record['recover_ok']
    assert record['ocp_current'] == 1.06
    assert record['bracket'] == {'nontrip_current': 1.05, 'trip_current': 1.06}
    assert record['confirmations'] == 2
    assert record['ocp_voltage'] == 0.3
    assert all(len(batch['samples']) == 3 for batch in record['voltage_diagnostics'])
    assert record['scan_phase'] == 'completed'
    assert ('done', 0) in engine.events
    assert engine.cleanup_count == 1


def test_current_is_set_before_every_output_enable(engine):
    engine._ocp_test_loop(config())
    for index, event in enumerate(engine.events):
        if event[:2] == ('load', True):
            assert engine.events[index - 1][0] == 'current'
    assert not engine.load.on and engine.load.current == 0


def test_missing_voltage_never_advances_current_and_final_failure_once(engine):
    engine.load.missing = True
    engine._ocp_test_loop(config())
    record, = records(engine)
    assert not record['valid'] and not record['confirmed']
    assert '电压采集 2.0s 超时' in record['failure_reason']
    assert record['attempt'] == 3 and len(record['attempt_errors']) == 2
    assert {event[1] for event in engine.events if event[0] == 'current' and event[1] > 0} == {1}
    assert len([event for event in engine.events if event[0] == 'error']) == 1
    assert ('done', 1) in engine.events


def test_transient_command_failure_retries_same_point_without_failed_task(engine):
    engine.load.failed_commands = 1
    engine._ocp_test_loop(config())
    record, = records(engine)
    assert record['n'] == 1 and record['attempt'] == 2 and record['retry']
    assert record['valid'] and len(record['attempt_errors']) == 1
    assert 'CURRENT write timeout' in record['attempt_errors'][0]
    assert not any(event[0] == 'error' for event in engine.events)
    assert ('done', 0) in engine.events


def test_recovery_failure_never_reloads_or_starts_next_point(engine):
    engine.load.recovery_failed = True
    engine._ocp_test_loop(config(vf_groups=[(0, 230, 50), (1, 115, 60)]))
    record, = records(engine)
    assert record['recover_ok'] is False and record['confirmed'] is False
    assert record['ocp_voltage'] is None
    assert '恢复等待' in record['failure_reason']
    first_trip_read = next(i for i, e in enumerate(engine.events) if e[0] == 'voltage' and e[2] == 0.3)
    # No output-enable after the failed recovery; shutdown commands are allowed.
    assert not any(e[:2] == ('load', True) for e in engine.events[first_trip_read + 3:])
    assert not any(e[0] == 'ac_vf' and e[1] == 115 for e in engine.events)
    assert ('done', 1) in engine.events


def test_failed_output_off_ack_blocks_retry_and_next_point(engine):
    original = engine.load.set_output
    def refuse_off(on):
        if not on and engine.load.latched:
            engine.events.append(('off_ack_failed',))
            return False
        return original(on)
    engine.load.set_output = refuse_off
    engine._ocp_test_loop(config(vf_groups=[(0, 230, 50), (1, 115, 60)]))
    record, = records(engine)
    assert not record['valid'] and record['attempt'] == 1
    assert '关断/归零失败' in record['failure_reason']
    failed = next(i for i, e in enumerate(engine.events) if e[0] == 'off_ack_failed')
    assert not any(e[:2] == ('load', True) for e in engine.events[failed:])
    assert not any(e[0] == 'ac_vf' and e[1] == 115 for e in engine.events)


def test_no_trip_has_explicit_failure_with_bounded_limit(engine):
    engine.load.trip = math.inf
    engine._ocp_test_loop(config())
    record, = records(engine)
    assert record['scan_steps'] == 11
    assert record['ocp_current'] is None
    assert record['confirmed'] is False and '2.0A仍未触发' in record['failure_reason']
    assert max(e[1] for e in engine.events if e[0] == 'current') == 2.0


def test_scan_step_budget_is_checked_before_currents(engine):
    engine._ocp_test_loop(config(max_scan_steps=10))
    record, = records(engine)
    assert '超过剩余步数上限10' in record['failure_reason']
    assert not any(e[0] == 'current' and e[1] > 0 for e in engine.events)


def test_thirty_amp_rating_has_no_unsafe_scan_headroom(engine):
    engine.load.trip = math.inf
    engine._ocp_test_loop(config(rated_current=30))
    record, = records(engine)
    assert '没有继续上扫余量' in record['failure_reason']
    assert record['max_current'] == 30
    assert max(e[1] for e in engine.events if e[0] == 'current') == 30


def test_first_rated_step_trip_establishes_lower_bracket(engine):
    engine.load.trip = 0.87
    engine._ocp_test_loop(config())
    record, = records(engine)
    assert record['confirmed'] and record['ocp_current'] == 0.87
    assert record['bracket'] == {'nontrip_current': 0.86, 'trip_current': 0.87}
    assert any(batch['phase'] == 'backoff' for batch in record['voltage_diagnostics'])


def test_cancellation_discards_partial_acquisition_and_runs_cleanup(engine):
    engine.cancel_at = 5  # Baseline complete; second sample of first loaded batch.
    engine._ocp_test_loop(config())
    assert not records(engine)
    assert engine.cleanup_count == 1
    assert not engine.load.on and engine.load.current == 0
    assert not any(e[0] == 'error' for e in engine.events)


def test_decimal_fractional_pd_keys_and_stable_order(engine):
    engine.load.trip = 0.41
    engine._ocp_test_loop(config(use_pd=True, pd_v_list=[5.5, 9],
                                 rated_map={'5.5': 0.35, 9.0: 0.35}))
    result = records(engine)
    assert [(r['n'], r['pd_v'], r['rated_current']) for r in result] == [(1, 5.5, 0.35), (2, 9, 0.35)]
    assert all(r['ocp_current'] == 0.41 and r['confirmed'] for r in result)
    assert any(e[0] == 'pd_voltage' for e in engine.events)
    assert all(r['recovery_diagnostics'] for r in result)


def test_one_spike_does_not_trigger_without_consistent_fresh_samples(engine):
    engine.load.noise = [0.3, 5, None, 5, 5, 5]
    engine._ocp_test_loop(config())
    record, = records(engine)
    assert record['ocp_current'] == 1.06
    first = next(d for d in record['voltage_diagnostics'] if d['phase'] == 'coarse')
    assert first['samples'] == [5, 5, 5] and first['rejected'] >= 2


@pytest.mark.parametrize('value', [None, float('nan'), float('inf'), -1, True, '5'])
def test_invalid_voltage_values_are_never_decisions(value, engine):
    engine.load.read_vi = lambda: (value, 0)
    assert engine._read_vout_load(retries=0) is None
    assert finite_voltage(value) is None


def test_zero_voltage_is_real_reading_and_missing_baseline_does_not_recover(engine):
    engine.load.read_vi = lambda: (0, 0)
    assert engine._read_vout_load(retries=0) == 0
    assert engine._ocp_poll_vout_recover(None) is False
    assert engine._ocp_poll_vout_recover(float('nan')) is False


def test_facade_output_established_requires_two_consecutive_readings(engine):
    values = iter([5, None, 5, 5])
    engine.load.read_vi = lambda: (next(values), 0)
    ok, last, elapsed = engine._wait_output_established(1, 5)
    assert ok and last == 5 and elapsed >= 0.3


def test_voltage_batch_deadline_does_not_cover_whole_scan(engine):
    engine._ocp_test_loop(config(step_wait=1, measurement_timeout_s=2))
    record, = records(engine)
    assert record['confirmed'] and record['duration'] > 2
    assert getattr(engine, '_single_point_deadline', None) is None


def test_read_returned_after_deadline_is_not_accepted(engine):
    original = engine.load.read_vi
    def late_read():
        if engine.load.on:
            engine._single_clock.sleep(2.1)
        return original()
    engine.load.read_vi = late_read
    engine._ocp_test_loop(config(max_retries=1))
    record, = records(engine)
    assert not record['confirmed'] and '采集 2.0s 超时' in record['failure_reason']
    assert {e[1] for e in engine.events if e[0] == 'current' and e[1] > 0} == {1}


def test_confirmation_must_reproduce_trip_after_independent_recovery(engine):
    cfg = config()
    original = engine.load.read_vi
    def unstable_trip():
        if scanner.phase == 'confirm_trip':
            engine.load.trip = math.inf  # A valid search is not a confirmation.
        return original()
    engine.load.read_vi = unstable_trip
    scanner = OcpScanner(engine, build_single_plan('ocp', cfg)[0], ScanOptions.from_config(cfg), cfg)
    with pytest.raises(ScanFailure, match='未再次触发保护'):
        scanner.run()
    assert scanner.confirmations == 0


def test_mixed_threshold_batch_times_out_without_advancing(engine):
    counter = [0]
    def alternating(retries=0):
        counter[0] += 1
        return 0.2 if counter[0] % 2 else 5
    engine._read_vout_load = alternating
    with pytest.raises(ScanFailure, match='跨越掉电阈值'):
        voltage_batch(engine, ScanOptions(measurement_timeout_s=2, sample_interval_s=0.05), threshold=1)
    assert engine._single_clock.now <= 2.1


@pytest.mark.parametrize('kwargs', [dict(voltage_samples=0), dict(confirm_count=6), dict(max_scan_steps=9),
                                   dict(measurement_timeout_s=61), dict(sample_interval_s=0.01),
                                   dict(max_retries=True), dict(coarse_step=float('nan'))])
def test_invalid_options_fail_before_output(kwargs, engine):
    engine._ocp_test_loop(config(**kwargs))
    assert not records(engine)
    assert not any(e[0] == 'ac' and e[1] is True for e in engine.events)
    assert ('done', 1) in engine.events


def test_decimal_grid_exact_endpoint_and_clipped_last_step():
    assert current_grid(0.3, 0.6, 0.1) == (0.3, 0.4, 0.5, 0.6)
    assert current_grid(1, 1.1, 0.03) == (1.0, 1.03, 1.06, 1.09, 1.1)
    with pytest.raises(ValueError, match='超过'):
        current_grid(0, 30, 1e-9, 5000)
    with pytest.raises(ValueError, match='区间'):
        current_grid(29, 31, 0.1)


def test_pd_restart_is_not_mislabelled_as_trip(engine):
    cfg = config(use_pd=True, pd_v_list=[9], rated_map={'9': 1})
    engine.voltage = 9
    engine.load.noise = [5, 5, 5]
    scanner = OcpScanner(engine, build_single_plan('ocp', cfg)[0], ScanOptions.from_config(cfg), cfg)
    with pytest.raises(ScanFailure, match='输出电压异常跳变.*原因未确认'):
        scanner.run()
    assert scanner.confirmations == 0


def test_cancelled_facade_recovery_propagates_stop(engine):
    engine.running = False
    with pytest.raises(_TestStopped):
        engine._ocp_recover_pd(9)
    assert not any(e[0] == 'reconnect' for e in engine.events)
