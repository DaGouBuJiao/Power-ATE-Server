"""Real workflow/lifecycle with explicit inert instruments; no native I/O."""
from collections import deque
from types import SimpleNamespace
import copy
import math

import pytest

from src.core.test_engine import TestEngine as Engine
from src.core.testing.commands import _TestStopped
from src.core.testing.efficiency_attempts import AttemptLedger
from src.core.testing.efficiency_plan import build_efficiency_plan
from src.core.testing.efficiency_setup import wait_running
from src.core.testing.efficiency_thermal import assess_thermal_window
from tests.business_support import patch_business_symbol


class Clock:
    def __init__(self):
        self.now = 100.0
        self.waits = []
        self.after_sleep = None

    def monotonic(self):
        return self.now

    time = monotonic

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds
        if self.after_sleep:
            self.after_sleep()


@pytest.fixture(autouse=True)
def dependencies(monkeypatch):
    clock = Clock()
    patch_business_symbol(monkeypatch, 'time', clock)
    patch_business_symbol(monkeypatch, '_elog', lambda *args, **kwargs: None)
    patch_business_symbol(monkeypatch, '_perf', SimpleNamespace(
        start=lambda: None, begin_point=lambda *args: None, end_point=lambda *args: None,
        log_phase=lambda *args: None, save=lambda: None))
    return clock


class Instrument:
    _connected = True

    def __init__(self, engine, name):
        self.engine = engine
        self.name = name
        self.on = False
        self.current = 7.0  # deliberately stale previous-test current
        self.voltage = 264.0
        self.failures = {}

    def command(self, name, *args):
        self.engine.operations.append((self.name, name, *args))
        result = self.failures.get(name, True)
        return result(*args) if callable(result) else result

    def set_current(self, value):
        ok = self.command('current', value)
        if ok:
            self.current = value
        return ok

    def set_output(self, on):
        ok = self.command('output', on)
        if ok:
            self.on = on
        return ok

    def set_vf(self, voltage, frequency):
        ok = self.command('vf', voltage, frequency)
        if ok:
            self.voltage = voltage
        return ok

    def measure_vi(self):
        return (self.voltage if self.on else 0, 0, 0)

    def read_vi(self):
        return (self.engine.dut_voltage if self.engine.ac.on else 0, self.current)

    def set_integration(self, on):
        return self.command('integration', on)


class ProtocolDevice:
    _connected = True
    _current_protocol = 'pd'
    _last_em = 1

    def __init__(self, engine):
        self.engine = engine
        self.replies = deque()
        self._drv = SimpleNamespace(pdm_opened=True)

    def set_protocol(self, protocol):
        self.engine.operations.append(('pd', 'protocol', protocol))
        self._current_protocol = protocol
        return True, None

    def set_voltage(self, voltage, force=False, required_current=None):
        self.engine.operations.append(('pd', 'voltage', voltage, force))
        value, reason = self.replies.popleft() if self.replies else (voltage * 1000, None)
        if not reason:
            self.engine.dut_voltage = value / 1000
            self._last_em = 2 if voltage > 20 else 1
        return value, reason

    def clear_abort(self):
        return None

    def get_ufcs_pdo(self):
        self.engine.operations.append(('pd', 'ufcs_pdo'))
        return [{'pos': 3, 'voltage_min': 3, 'voltage_max': 20, 'current': 5}], None, 100

    def set_voltage_ufcs(self, position, voltage_mv, current_ma):
        self.engine.operations.append(('pd', 'ufcs_request', position, voltage_mv, current_ma))
        return self.set_voltage(voltage_mv / 1000)

    def abort(self):
        return None


class WorkflowEngine(Engine):
    def __init__(self):
        self.operations = []
        self.events = []
        self.dut_voltage = 5.0
        self.ac = Instrument(self, 'ac')
        self.load = Instrument(self, 'load')
        self.pwr = Instrument(self, 'pwr')
        self.pd = ProtocolDevice(self)
        self.conn_mgr = SimpleNamespace(pause_health_check=lambda name: None,
                                        resume_health_check=lambda name: None)
        self._cb = {key: (lambda *args, key=key: self.events.append((key, *args)))
                    for key in ('data', 'error', 'status', 'progress', 'done')}
        self._ensure_lifecycle()
        self.running = True
        self._meas_paused = False
        self._thd_pf_flag = False
        self._skip_thd_pf = False
        self._skip_no_load_chk = False
        self._meas_interval = .5
        self.acquisitions = []
        self.responses = deque()
        self.after_acquisition = None
        self.reconnections = []

    def _ensure_pd_connected(self):
        self.operations.append(('pd', 'connect'))
        return True, None

    def _reconnect_test_device(self, name, driver):
        self.reconnections.append(name)
        return False, 'inert reconnect unavailable'

    def acquire_efficiency_point(self, config, **conditions):
        self.acquisitions.append((copy.deepcopy(config), dict(conditions)))
        assert self._meas_paused
        assert self.ac.on and self.load.on
        assert self.load.current == conditions['target_cur']
        result = self.responses.popleft() if self.responses else {
            'pin': 10.0, 'vout': self.dut_voltage, 'iout': self.load.current,
            'pout': 8.0, 'eff': 80.0, 'timestamp': '12:00:00', 'converged': True,
            'measurement_method': 'steady', 'samples': 6, 'measurement_duration_s': 1.0}
        if callable(result):
            result = result(config, conditions)
        if self.after_acquisition:
            self.after_acquisition()
        return result

    def run_direct(self, config):
        self._test_loop(config)
        return self

    def emitted(self, name):
        return [event[1:] for event in self.events if event[0] == name]


def config(**updates):
    result = {'vf_groups': [(1, 90, 60)], 'pd_v_list': [None], 'currents': [.3],
              'pd_currents': {}, 'use_pd': False, 'full_load_current': 3.0,
              'use_integ': True, 'integ_wait': 30, 'use_warmup': False}
    result.update(updates)
    return result


def test_initial_and_every_ac_change_unloads_before_vf_and_on():
    engine = WorkflowEngine().run_direct(config(vf_groups=[(2, 230, 50), (1, 90, 60)]))
    assert len(engine.emitted('data')) == 2
    for index, operation in enumerate(engine.operations):
        if operation[0:2] == ('ac', 'vf') and operation[2] > 0:
            assert engine.operations[index - 2:index] == [('load', 'output', False), ('load', 'current', 0)]
            assert engine.operations[index + 1] == ('ac', 'output', True)
    for index, operation in enumerate(engine.operations):
        if operation == ('load', 'output', True):
            assert engine.operations[index - 1] == ('load', 'current', .3)
    assert engine.ac.on is engine.load.on is False
    assert engine.ac.voltage == engine.load.current == 0
    assert engine.emitted('done') == [(0,)]
    assert not engine._meas_paused


def test_successful_retry_preserves_history_and_completes_without_task_error():
    engine = WorkflowEngine()
    engine.responses.append({'error': ['Chroma read timeout']})
    accepted = engine.start_test('efficiency', config(use_pm_integ=True, pm_integ_s=12))
    assert accepted.accepted
    engine._thread.join(2)
    assert not engine._thread.is_alive()
    task = engine.task_snapshot()
    assert task['state'] == 'completed' and task['errors'] == 0 and task['error_details'] == []
    record = engine.emitted('data')[-1][0]
    assert record['retry'] is True and record['attempts'] == 2
    assert record['attempt_errors'][0]['errors'] == ['Chroma read timeout']
    assert not engine.emitted('error')
    assert len(engine.acquisitions) == 2
    assert all(cfg['use_pm_integ'] and cfg['pm_integ_s'] == 12 for cfg, _conditions in engine.acquisitions)
    assert all(conditions['rated_current'] == 3 for _cfg, conditions in engine.acquisitions)


def test_final_point_failure_count_once_with_all_attempt_causes_and_conditions():
    engine = WorkflowEngine()
    engine.responses.extend([{'error': ['SDM timeout']}, {'error': ['load NACK']}])
    assert engine.start_test('efficiency', config()).accepted
    engine._thread.join(2)
    task = engine.task_snapshot()
    assert task['state'] == 'failed' and task['errors'] == 1
    assert len(task['error_details']) == 1
    message = task['error_details'][0]['message']
    assert all(text in message for text in ('第1点', 'AC90V/60Hz', '0.300A', 'SDM timeout', 'load NACK'))
    assert engine.emitted('data')[0][0]['measurement_status'] == 'failed'
    assert engine.ac.on is engine.load.on is False


def test_nonconverged_finite_result_is_quality_record_not_communication_failure():
    engine = WorkflowEngine()
    engine.responses.append(dict(pin=2., vout=5., iout=.3, pout=1.5, eff=75.,
                                 converged=False, quality_reason='Pin burst window variation'))
    engine.run_direct(config())
    assert engine.emitted('done') == [(0,)]
    assert engine.emitted('data')[0][0]['converged'] is False
    assert any('Pin burst' in args[0] for args in engine.emitted('status'))


@pytest.mark.parametrize('method', ['current', 'output'])
def test_failed_unload_ack_prevents_ac_or_load_energizing(method):
    engine = WorkflowEngine()
    engine.load.failures[method] = False
    engine.run_direct(config())
    assert not any(operation == ('ac', 'output', True) or operation == ('load', 'output', True)
                   for operation in engine.operations)
    assert not engine.acquisitions
    assert engine.emitted('error')


def test_warmup_failed_acquisition_aborts_without_formal_point_and_cleans_outputs():
    engine = WorkflowEngine()
    engine.responses.append({'error': ['warmup SDM disconnected']})
    engine.run_direct(config(use_warmup=True, warmup_min_time=0))
    assert len(engine.acquisitions) == 1 and not engine.emitted('data')
    assert 'warmup SDM disconnected' in engine.emitted('error')[0][1]
    assert engine.ac.on is engine.load.on is False


def test_warmup_minimum_and_convergence_are_both_required(dependencies):
    engine = WorkflowEngine()
    def sample(cfg, conditions):
        dependencies.now += .2
        return dict(pin=10., vout=5., iout=3., pout=8., eff=80., converged=True)
    engine.responses.extend([sample] * 3)
    engine.run_direct(config(use_warmup=True, warmup_min_time=.5))
    assert len(engine.acquisitions) == 4  # three independent thermal windows, then one formal point
    assert engine.acquisitions[0][1]['target_cur'] == 3
    assert engine.acquisitions[-1][1]['target_cur'] == .3
    assert all(cfg['use_integ'] and not cfg['use_pm_integ']
               for cfg, _condition in engine.acquisitions[:-1])
    assert dependencies.now >= 120


def test_cancel_after_sample_has_no_retry_or_error_and_actual_cleanup_once():
    engine = WorkflowEngine()
    engine.responses.append({'error': ['interrupted transport']})
    engine.after_acquisition = lambda: engine.stop_test()
    assert engine.start_test('efficiency', config()).accepted
    engine._thread.join(2)
    assert engine.task_snapshot()['state'] == 'cancelled'
    assert engine.task_snapshot()['errors'] == 0
    assert not engine.emitted('error') and len(engine.acquisitions) == 1
    zero_ac = [operation for operation in engine.operations if operation == ('ac', 'vf', 0.0, 50.0)]
    assert len(zero_ac) == 2  # one actual startup reset, one actual final cleanup
    assert engine.ac.on is engine.load.on is False


def test_short_wait_checks_cancellation_before_any_further_work(dependencies):
    engine = SimpleNamespace(running=True)
    dependencies.after_sleep = lambda: setattr(engine, 'running', False)
    with pytest.raises(_TestStopped):
        wait_running(engine, 30)
    assert dependencies.waits == [.1]


@pytest.mark.parametrize('protocol', ['pd', 'qc', 'ufcs'])
def test_protocol_failure_is_scoped_to_ac_group_and_later_group_can_succeed(protocol):
    engine = WorkflowEngine()
    engine.pd.replies.append((0, 'no CC at low input'))
    engine.run_direct(config(use_pd=True, pd_v_list=[5], currents=[1, .3],
                             pd_currents={5: [1, .3]}, full_load_current=None,
                             vf_groups=[(1, 90, 60), (2, 230, 50)], fast_charge_protocol=protocol))
    successful = [args[0] for args in engine.emitted('data') if args[0]['eff'] is not None]
    assert [row['ac_v'] for row in successful] == [230, 230]
    assert engine.emitted('done') == [(2,)]
    assert len(engine.emitted('error')) == 2
    assert all('no CC at low input' in args[1] for args in engine.emitted('error'))


def test_epr_cycle_and_first_negotiation_retries_keep_load_zero_and_no_invented_commands():
    engine = WorkflowEngine()
    engine.pd._last_em = 1
    engine.run_direct(config(use_pd=True, pd_v_list=[28], pd_currents={28: [.3]}))
    on_positions = [index for index, operation in enumerate(engine.operations) if operation == ('ac', 'output', True)]
    assert len(on_positions) == 2
    assert ('load', 'current', 0) in engine.operations[on_positions[0]:on_positions[1]]
    assert ('pd', 'voltage', 28, True) in engine.operations


def test_first_pd_negotiation_uses_one_delayed_retry_then_one_acknowledged_cycle():
    engine = WorkflowEngine()
    engine.pd._last_em = 0
    engine.pd.replies.extend([(0, 'first timeout'), (0, 'second timeout'), (5000, None)])
    engine.run_direct(config(use_pd=True, pd_v_list=[5]))
    assert len([call for call in engine.operations if call[:2] == ('pd', 'voltage')]) == 3
    assert len([call for call in engine.operations if call == ('ac', 'output', True)]) == 2
    assert engine.emitted('done') == [(0,)]
    assert not engine.emitted('error')


def test_cancellation_during_epr_off_wait_never_reenergizes(dependencies):
    engine = WorkflowEngine()
    dependencies.after_sleep = lambda: setattr(engine, 'running', False)
    engine.run_direct(config(use_pd=True, pd_v_list=[28]))
    assert len([call for call in engine.operations if call == ('ac', 'output', True)]) == 1
    assert not any(call[:2] == ('pd', 'voltage') for call in engine.operations)
    assert not engine.emitted('error') and engine.emitted('done') == [(0,)]
    assert engine.ac.on is engine.load.on is False


def test_collapse_after_load_on_recovers_then_ramps_acknowledged_current():
    engine = WorkflowEngine()
    state = {'ons': 0}
    def load_output(on):
        if on:
            state['ons'] += 1
            if state['ons'] == 1:
                engine.dut_voltage = 1.0
        return True
    engine.load.failures['output'] = load_output
    engine.run_direct(config(use_pd=True, pd_v_list=[5], currents=[2]))
    assert engine.emitted('done') == [(0,)]
    calls = [call for call in engine.operations if call[:2] == ('load', 'current')]
    assert ('load', 'current', .8) in calls and ('load', 'current', 1.4) in calls
    assert len(engine.acquisitions) == 1
    assert len([call for call in engine.operations if call[:2] == ('pd', 'voltage')]) == 2


def test_failed_recovery_off_ack_is_fatal_and_cannot_enable_any_later_point():
    engine = WorkflowEngine()
    state = {'on': False}
    def load_output(on):
        if on:
            state['on'] = True
            engine.dut_voltage = 1.0
            return True
        return not state['on']
    engine.load.failures['output'] = load_output
    engine.run_direct(config(use_pd=True, pd_v_list=[5], currents=[2, .3]))
    assert len([call for call in engine.operations if call == ('load', 'output', True)]) == 1
    assert not engine.acquisitions
    assert any('输出保护检测与恢复' in args[1] for args in engine.emitted('error'))
    # Cleanup still independently zeros current and AC even though load OFF NACKs.
    assert engine.load.current == 0 and engine.ac.voltage == 0 and not engine.ac.on


def test_persistent_protection_fails_each_point_without_poisoning_lower_current_group():
    engine = WorkflowEngine()
    def load_output(on):
        if on:
            engine.dut_voltage = 1.0
        return True
    engine.load.failures['output'] = load_output
    engine.run_direct(config(use_pd=True, pd_v_list=[5], currents=[2, .3]))
    assert not engine.acquisitions
    assert engine.emitted('done') == [(2,)]
    assert len([call for call in engine.operations if call == ('load', 'output', True)]) == 6
    assert all(args[0]['protected'] for args in engine.emitted('data'))


def test_high_current_protection_exhaustion_unloads_and_low_current_renegotiates_successfully():
    engine = WorkflowEngine()
    def current_ack(current):
        if current >= 1.5:
            engine.dut_voltage = 1.0
        return True
    engine.load.failures['current'] = current_ack
    engine.run_direct(config(use_pd=True, pd_v_list=[5], currents=[2, .3]))
    records = [args[0] for args in engine.emitted('data')]
    high = next(row for row in records if row['cur'] == 2)
    low = next(row for row in records if row['cur'] == .3)
    assert high['protected'] and high['measurement_status'] == 'failed'
    assert low['eff'] == 80 and not low.get('error')
    assert engine.emitted('done') == [(1,)] and len(engine.emitted('error')) == 1
    negotiations = [index for index, call in enumerate(engine.operations) if call[:2] == ('pd', 'voltage')]
    assert len(negotiations) == 4  # initial, two high-current recoveries, then fresh low-current request
    last_setup = engine.operations[negotiations[-2] + 1:negotiations[-1]]
    # The late integration phase also verifies AC again. Its load remains OFF
    # and zero throughout that existing AC/protocol preparation path.
    assert ('load', 'output', False) in last_setup and ('load', 'current', 0) in last_setup
    last_zero = max(index for index, call in enumerate(last_setup) if call == ('load', 'current', 0))
    assert not any(call == ('load', 'output', True) for call in last_setup[last_zero + 1:])
    assert len(engine.acquisitions) == 1 and engine.acquisitions[0][1]['target_cur'] == .3
    assert engine.ac.on is engine.load.on is False


def test_warmup_short_electrical_convergence_does_not_hide_sustained_thermal_drift(dependencies):
    engine = WorkflowEngine()
    times = []
    def sample(_cfg, conditions):
        times.append(dependencies.now)
        index = len(times)
        pin = 10 + min(index, 4) * .10
        return dict(pin=pin, vout=5., iout=conditions['target_cur'], pout=8.,
                    eff=800 / pin, converged=True)
    engine.responses.extend([sample] * 20)
    engine.run_direct(config(use_warmup=True, warmup_min_time=0))
    assert len(times) >= 8 and times[-2] - times[0] >= 60
    assert engine.acquisitions[-1][1]['target_cur'] == .3
    assert engine.emitted('done') == [(0,)]
    assert any('热漂移' in args[0] for args in engine.emitted('status'))


def test_warmup_stable_windows_still_wait_full_minimum(dependencies):
    engine = WorkflowEngine().run_direct(config(use_warmup=True, warmup_min_time=65))
    assert len(engine.acquisitions) == 9  # 0..70 seconds warmup, then the formal point
    assert dependencies.now >= 170
    assert engine.emitted('done') == [(0,)]


def test_warmup_nonconverged_summary_breaks_continuous_thermal_window_history():
    engine = WorkflowEngine()
    engine.responses.extend([
        dict(pin=10., vout=5., iout=3., pout=8., eff=80., converged=True),
        dict(pin=10., vout=5., iout=3., pout=8., eff=80., converged=False,
             quality_reason='积分窗口仍波动'),
    ])
    engine.run_direct(config(use_warmup=True, warmup_min_time=0))
    assert len(engine.acquisitions) == 6  # one rejected summary, three new continuous valid windows
    assert engine.emitted('done') == [(0,)]


@pytest.mark.parametrize('auto', [False, True])
def test_warmup_known_stability_timeout_has_one_integration_fallback_only_when_auto_enabled(auto):
    engine = WorkflowEngine()
    engine.responses.append({'error': ['效率稳态采样超时: pin仍在漂移(时间窗变化0.3W)']})
    engine.run_direct(config(use_warmup=True, warmup_min_time=0, use_integ=auto))
    fallback = [cfg for cfg, _condition in engine.acquisitions if cfg.get('use_pm_integ')]
    assert len(fallback) == int(auto)
    if auto:
        assert fallback[0]['pm_integ_s'] == 10 and 'acquisition_deadline' in fallback[0]
        assert engine.emitted('done') == [(0,)] and not engine.emitted('error')
    else:
        assert engine.emitted('done') == [(1,)] and not engine.emitted('data')


def test_warmup_missing_read_never_converted_to_stability_integration_fallback():
    engine = WorkflowEngine()
    engine.responses.append({'error': ['效率稳态采样超时: SDM timeout，读数缺失']})
    engine.run_direct(config(use_warmup=True, warmup_min_time=0))
    assert len(engine.acquisitions) == 1
    assert engine.emitted('done') == [(1,)]
    assert 'SDM timeout' in engine.emitted('error')[0][1]


def test_warmup_deadline_preserves_last_thermal_failure_and_cleans_outputs(dependencies):
    engine = WorkflowEngine()
    def never_stable(_cfg, _conditions):
        dependencies.now += 600
        return dict(pin=10., vout=5., iout=3., pout=8., eff=80., converged=False,
                    quality_reason='Pin仍波动')
    engine.responses.extend([never_stable] * 4)
    engine.run_direct(config(use_warmup=True, warmup_min_time=0))
    assert len(engine.acquisitions) == 3 and not engine.emitted('data')
    assert all(text in engine.emitted('error')[0][1] for text in ('1800', 'Pin仍波动'))
    assert engine.ac.on is engine.load.on is False


def test_warmup_cancel_between_windows_never_starts_formal_point(dependencies):
    engine = WorkflowEngine()
    # Arm cancellation only after the first actual warmup summary, rather than
    # interrupting the existing output-establishment wait before sampling.
    engine.after_acquisition = lambda: setattr(
        dependencies, 'after_sleep', lambda: setattr(engine, 'running', False))
    engine.run_direct(config(use_warmup=True, warmup_min_time=0))
    assert len(engine.acquisitions) == 1 and not engine.emitted('data')
    assert engine.emitted('done') == [(0,)] and not engine.emitted('error')
    assert engine.ac.on is engine.load.on is False


@pytest.mark.parametrize('changes,reason', [
    ({'pin': [10., 10.1, 10.2]}, 'Pin'),
    ({'pin': [10., 100., 10.]}, '单窗偏离'),
    ({'pout': [8., 8.1, 8.2]}, 'Pout'),
    ({'eff': [80., 80.10, 80.20]}, '效率'),
    ({'t': [0., 5., 10.]}, '不足20s'),
    ({'t': [0., 10., 10.]}, '严格递增'),
    ({'pin': [10., math.nan, 10.]}, '有限'),
    ({'eff': [80., 101., 80.]}, '有效范围'),
])
def test_pure_thermal_limits_reject_drift_short_windows_and_invalid_values(changes, reason):
    rows = [dict(t=float(index * 10), pin=10., pout=8., eff=80.) for index in range(3)]
    for key, values in changes.items():
        for row, value in zip(rows, values):
            row[key] = value
    original = copy.deepcopy(rows)
    stable, detail = assess_thermal_window(rows)
    assert not stable and reason in detail
    assert all(row.keys() == before.keys() for row, before in zip(rows, original))


def test_pure_thermal_window_requires_three_summaries_and_has_absolute_small_power_floor():
    rows = [dict(t=float(index * 10), pin=1 + .005 * index, pout=.8 + .005 * index, eff=80.)
            for index in range(3)]
    assert assess_thermal_window(rows[:2])[0] is False
    before = copy.deepcopy(rows)
    stable, reason = assess_thermal_window(rows)
    assert stable and '20.0s' in reason and rows == before


def test_unexpected_acquisition_exception_has_point_operation_and_original_type():
    engine = WorkflowEngine()
    def invalid(_cfg, _conditions):
        raise OSError('USB endpoint vanished')
    engine.responses.append(invalid)
    engine.run_direct(config())
    detail = engine.emitted('error')[0][1]
    assert all(text in detail for text in ('第1/1点', '0.300A', '同步效率采集', 'OSError', 'USB endpoint vanished'))
    assert engine.ac.on is engine.load.on is False


def test_publication_callback_exception_still_reaches_cleanup():
    engine = WorkflowEngine()
    def broken_data(*_args):
        raise RuntimeError('record storage unavailable')
    engine._cb['data'] = broken_data
    engine.run_direct(config())
    assert engine.ac.on is engine.load.on is False
    assert engine.emitted('done') == [(1,)]


def test_ufcs_uses_announced_position_and_millivolt_milliamp_units():
    engine = WorkflowEngine().run_direct(config(use_pd=True, pd_v_list=[9],
                                              fast_charge_protocol='ufcs', ufcs_full_load=3))
    assert ('pd', 'ufcs_request', 3, 9000, 3000) in engine.operations
    assert engine.operations.index(('pd', 'ufcs_pdo')) < engine.operations.index(('pd', 'ufcs_request', 3, 9000, 3000))
    assert engine.emitted('done') == [(0,)]


@pytest.mark.parametrize('pdos,total,reason', [
    ([{'pos': 4, 'voltage_min': 10, 'voltage_max': 12, 'current': 3}], 100, 'PDO不支持'),
    ([{'pos': 0, 'voltage_min': 5, 'voltage_max': 12, 'current': 3}], 100, 'PDO不支持'),
    ([], 0, '无PDO'),
])
def test_ufcs_rejects_unsupported_voltage_or_unknown_capability_without_guessing_position(pdos, total, reason):
    engine = WorkflowEngine()
    engine.pd.get_ufcs_pdo = lambda: (pdos, None, total)
    engine.run_direct(config(use_pd=True, pd_v_list=[9], fast_charge_protocol='ufcs', ufcs_full_load=3))
    assert not any(call[:2] == ('pd', 'ufcs_request') for call in engine.operations)
    assert not any(call == ('load', 'output', True) for call in engine.operations)
    assert reason in engine.emitted('error')[0][1]
    assert engine.emitted('data')[0][0]['error_reason']


@pytest.mark.parametrize('capacity,total,contract_ma', [(2, 100, 2000), (3, 20, 2222)])
def test_ufcs_overload_uses_supported_contract_but_preserves_requested_load(capacity, total, contract_ma):
    engine = WorkflowEngine()
    engine.pd.get_ufcs_pdo = lambda: ([{'pos': 4, 'voltage_min': 5, 'voltage_max': 12,
                                       'current': capacity}], None, total)
    engine.run_direct(config(use_pd=True, pd_v_list=[9], fast_charge_protocol='ufcs',
                             ufcs_full_load=3, currents=[3]))
    assert ('pd', 'ufcs_request', 4, 9000, contract_ma) in engine.operations
    assert ('load', 'current', 3) in engine.operations
    assert engine.emitted('done') == [(0,)]
    record = engine.emitted('data')[0][0]
    assert record['cur'] == 3 and record['protocol'] == 'ufcs'


@pytest.mark.parametrize('protocol', ['qc2', 'qc3', 'fcp', 'afc', 'scp', 'unknown'])
def test_unexposed_protocol_rejected_explicitly_before_hardware_actions(protocol):
    engine = WorkflowEngine().run_direct(config(use_pd=True, pd_v_list=[5], fast_charge_protocol=protocol))
    assert not any(operation[-1] is True for operation in engine.operations)
    assert '不支持的效率快充协议' in engine.emitted('error')[0][1]


def test_quality_and_explicit_manual_integration_options_are_preserved_for_every_retry():
    engine = WorkflowEngine()
    engine.responses.append({'error': ['retry integration timeout']})
    engine.run_direct(config(use_pm_integ=True, pm_integ_s=17, fast_mode=True,
                             stability_interval=.1, stability_threshold=.01, check_trend=False))
    assert len(engine.acquisitions) == 2
    for cfg, conditions in engine.acquisitions:
        assert cfg['use_pm_integ'] is True and cfg['pm_integ_s'] == 17
        assert cfg['fast_mode'] is True and cfg['check_trend'] is False
        assert cfg['stability_interval'] == .1 and cfg['stability_threshold'] == .01
        assert conditions['rated_current'] == 3
    assert engine.emitted('done') == [(0,)]


@pytest.mark.parametrize('updates,expected', [
    ({'full_load_current': 3.25}, 3.25),
    ({'full_load_current': None, 'currents': [.3, 2.0]}, 2.0),
    ({'use_pd': True, 'pd_v_list': [5], 'pd_currents': {'5': [.3]},
      'pd_table': [{'v': 5, 'fullLoad': 3}]}, 3),
    ({'use_pd': True, 'pd_v_list': [9], 'fast_charge_protocol': 'qc',
      'qc_table': [{'voltage': 9, 'fullLoad': 2.5}]}, 2.5),
    ({'use_pd': True, 'pd_v_list': [5], 'fast_charge_protocol': 'ufcs', 'ufcs_full_load': 4}, 4),
])
def test_rated_current_uses_full_profile_not_selected_light_point(updates, expected):
    points = build_efficiency_plan(config(**updates))
    assert all(point.rated_current == expected for point in points)


@pytest.mark.parametrize('value', [math.nan, math.inf, -.3, True])
def test_invalid_current_rejected_before_any_instrument_action(value):
    engine = WorkflowEngine().run_direct(config(currents=[value]))
    assert not engine.acquisitions
    assert not any(operation[-1] is True for operation in engine.operations)
    assert engine.emitted('error')


def test_attempt_ledger_keeps_configuration_and_result_owned_and_recovered_count_zero():
    point = build_efficiency_plan(config())[0]
    ledger = AttemptLedger([point])
    outcome = ledger.outcomes[point.n]
    outcome.record({'error': ['initial timeout']})
    result = {'pin': 10., 'vout': 5., 'iout': .3, 'pout': 1.5, 'eff': 15.}
    outcome.record(result)
    result['pin'] = math.nan
    assert ledger.failed() == [] and outcome.data()['pin'] == 10
    assert outcome.data()['attempt_errors'][0]['errors'] == ['initial timeout']
