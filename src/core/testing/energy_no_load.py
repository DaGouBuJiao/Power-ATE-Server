"""AC-input-only no-load windows after CC release or fixed-output detachment."""
from src.utils.record_time import record_time_fields
import copy
import time
from datetime import datetime, timezone
from dataclasses import replace

from src.utils.logger import get_run_id
from src.domain.energy_efficiency import CC_RELEASE_MAX_VOLTAGE_V

from .commands import _TestStopped, _run_test_command, _run_test_measure
from .efficiency_run import EfficiencyRun
from .efficiency_plan import EfficiencyPoint
from .efficiency_setup import check_running
from .efficiency_statistics import finite
from .energy_method import is_cn_energy, CN_METHOD_REVISION, NO_LOAD_SETTLE_SECONDS
from .energy_no_load_checkpoint import wait_for_detachment
from .failures import report_failure
from .no_load_conditioning import prepare_no_load_input, NoLoadConditioningError


class AcquisitionCleanupError(RuntimeError):
    """Native window cleanup failed; no later AC window may start."""


def read_km_observation(engine):
    """Optional meter-side observation, never proof of DUT disconnection."""
    check_running(engine)
    try:
        meter = getattr(engine, 'pd', None)
        if getattr(meter, 'connected', True) is False:
            raise RuntimeError('KM003C 未连接')
        reader = getattr(meter, 'read_live_measurement', None)
        if not callable(reader):
            raise RuntimeError('KM003C实时读数不可用')
        data = _run_test_measure(engine, reader)
        if not isinstance(data, dict) or not finite(data.get('voltage_v')):
            raise ValueError('KM003C电压读数无效')
        result = {'status': 'measured', 'source': 'km003c_usb_adc',
                  'voltage_v': data['voltage_v'], **record_time_fields()}
        for key in ('current_a', 'cc1_v', 'cc2_v'):
            if finite(data.get(key)):
                result[key] = data[key]
        return result
    except _TestStopped:
        raise
    except Exception as error:
        check_running(engine)
        return {'status': 'unavailable', 'source': 'km003c_usb_adc',
                'error': str(error), **record_time_fields()}


def require_cc_off_observation(sample):
    if (not isinstance(sample, dict) or sample.get('status') != 'measured'
            or not finite(sample.get('voltage_v'))
            or abs(sample['voltage_v']) > CC_RELEASE_MAX_VOLTAGE_V):
        value = sample.get('voltage_v') if isinstance(sample, dict) else None
        detail = sample.get('error', '') if isinstance(sample, dict) else ''
        raise RuntimeError('CC释放后VBUS未确认低于%.1fV（读数%r）%s' % (
            CC_RELEASE_MAX_VOLTAGE_V, value, '：' + detail if detail else ''))
    return sample


def build_no_load_points(config, active_count):
    points = config.get('energy_no_load_points', [])
    seen = set()
    result = []
    for index, source in enumerate(points):
        ac = (float(source['ac_v']), float(source['ac_f']))
        if ac in seen or source.get('measurement_kind') != 'no_load':
            raise ValueError('标准空载点必须每个AC工况一次')
        seen.add(ac)
        result.append(EfficiencyPoint(active_count + index + 1, index, index + 1,
                                      *ac, None, 0.0, 0.0))
    return tuple(result)


def acquire_input_power(engine, seconds, monitor=None, *, minimum_seconds=300, on_start=None):
    """Use the meter's verified complete-window API, never DC/display readers."""
    if not finite(seconds) or int(seconds) != seconds or not minimum_seconds <= seconds <= 3600:
        raise ValueError('空载积分时间必须为%d~3600秒整数' % minimum_seconds)
    meter = engine.pwr
    required = ('read_integration_settings', 'configure_integration', 'start_integration_window',
                'read_integration_state', 'read_power', 'stop_integration_window',
                'restore_integration_settings')
    if any(not callable(getattr(meter, name, None)) for name in required):
        raise RuntimeError('功率计缺少完整输入功率积分接口，不能执行标准空载测试')
    check_running(engine)
    settings = _run_test_measure(engine, meter.read_integration_settings)
    if (not isinstance(settings, dict) or settings.get('enabled') is not False
            or settings.get('trigger_state') not in ('STOP', 'FINISH')):
        raise RuntimeError('功率计原积分状态不明或已有积分运行，未覆盖原设置')
    modified = started = False
    try:
        modified = True
        _run_test_command(engine, meter.configure_integration, int(seconds))
        check_running(engine)
        started = True
        begin = time.monotonic()
        _run_test_command(engine, meter.start_integration_window)
        actual_start = getattr(meter, '_integration_started_at', None)
        if finite(actual_start) and begin <= actual_start <= time.monotonic():
            begin = actual_start
        if on_start is not None:
            on_start(begin, begin + seconds)
        if monitor is None:
            engine._eff_wait(max(0, begin + seconds - time.monotonic()))
        else:
            while time.monotonic() < begin + seconds:
                engine._eff_wait(min(5, max(0, begin + seconds - time.monotonic())))
                check_running(engine)
                monitor(time.monotonic() - begin)
        deadline = begin + seconds + 5
        while True:
            check_running(engine)
            state = _run_test_measure(engine, meter.read_integration_state)
            if state == 'FINISH':
                break
            if state != 'RUNNING' or time.monotonic() >= deadline:
                raise TimeoutError('空载积分窗口未完成: TRIG=%r' % state)
            engine._eff_wait(.1)
        check_running(engine)
        pin = _run_test_measure(engine, meter.read_power)
        check_running(engine)
        if not finite(pin) or pin < 0:
            raise ValueError('空载完整积分平均功率无效: Pin=%r' % pin)
        return {'pin': pin, 'vout': None, 'iout': None, 'pout': None, 'eff': None,
                'pf': None, 'thd': None, 'measurement_source': 'ac_input_only',
                'measurement_method': 'integration', 'measurement_status': 'valid',
                'integration_s': seconds, 'integration_windows': 1,
                'pin_integration_windows': [pin], 'samples': 1,
                'measurement_duration_s': seconds, 'converged': None,
                'quality_reason': '仅记录AC输入完整积分窗口平均功率，未沿用DC输出测量',
                'error_reason': '', **record_time_fields()}
    finally:
        cleanup_errors = []
        if started:
            try:
                _run_test_command(engine, meter.stop_integration_window, energize=False)
            except Exception as error:
                cleanup_errors.append('积分停止: %s' % error)
                report_failure(engine, '空载功率计积分停止失败', str(error), phase='cleanup')
        if modified:
            try:
                _run_test_command(engine, meter.restore_integration_settings, settings, energize=False)
            except Exception as error:
                cleanup_errors.append('原设置恢复: %s' % error)
                report_failure(engine, '空载功率计原设置恢复失败', str(error), phase='cleanup')
        if cleanup_errors:
            raise AcquisitionCleanupError('空载积分收尾失败，已停止余下测量: %s' % '；'.join(cleanup_errors))


class EnergyEfficiencyRun(EfficiencyRun):
    """One lifecycle: loaded acquisition, output-off verification, input only."""
    def __init__(self, engine, config, points, no_load_points):
        super().__init__(engine, config, points)
        # Ascending AC also avoids needing to reconnect a fixed output after
        # the operator has detached it for the first no-load measurement.
        self.no_load_points = tuple(sorted(no_load_points, key=lambda point: (point.ac_v, point.ac_f, point.n)))
        self.total_points = len(points) + len(no_load_points)
        self.no_load_errors = 0

    def _progress(self, outcome):
        if not outcome.succeeded and outcome.retryable and len(outcome.attempts) < 2:
            return
        if outcome.point.n not in self.processed:
            self.processed.add(outcome.point.n)
            self.engine._emit('progress', len(self.processed), self.total_points)

    def execute(self):
        if is_cn_energy(self.config):
            from .artifacts import _perf
            _perf.start()
            self.setup.connect_protocol_device()
            if self.config.get('use_warmup') is not False and (
                    self.config.get('use_warmup') is not True
                    or not finite(self.config.get('warmup_min_time'))
                    or self.config['warmup_min_time'] < 1800):
                raise ValueError('国内标准执行必须预热至少1800秒')
            self.setup.unload()
            _run_test_command(self.engine, self.engine.load.set_mode, 'CC')
            self.warmup_evidence = self._standard_warmup()
            self.engine._emit('status', '[标准顺序] 按最高电压到最低电压，各档100%、75%、50%、25%')
            for point in self.points:
                check_running(self.engine)
                outcome = self.ledger.outcomes[point.n]
                self._attempt(outcome, phase='standard')
                if not outcome.succeeded and outcome.retryable and len(outcome.attempts) == 1:
                    self._attempt(outcome, retry=True, force_group=True, phase='standard')
                self._progress(outcome)
        else:
            super().execute()
        super().finalize_failures()
        self.execute_no_load()

    def _standard_warmup(self):
        from .efficiency_warmup import warmup

        if self.config.get('use_warmup') is False:
            self.engine._emit('status', '[调试] 已跳过满载预热，继续带载测量')
            return {'status': 'skipped', 'duration_s': 0, 'minimum_s': 1800}
        started = time.monotonic()
        warmup(self.engine, self.config, self.points, self.setup)
        elapsed = time.monotonic() - started
        if elapsed < 1800:
            raise RuntimeError('国内标准预热实际时长不足1800秒')
        return {'duration_s': elapsed, 'minimum_s': 1800,
                'pd_v': self.config.get('warmup_pd_voltage') if self.config.get('use_pd') else None,
                'current': self.config.get('warmup_pd_current') if self.config.get('use_pd')
                else self.config.get('full_load_current')}

    def _record(self, outcome, result, **kwargs):
        if isinstance(result, dict) and isinstance(result.get('standard_method'), dict):
            result = copy.deepcopy(result)
            result['standard_method']['warmup'] = copy.deepcopy(self.warmup_evidence)
        return super()._record(outcome, result, **kwargs)

    def execute_no_load(self):
        """Also used when explicitly continuing only the saved run's no-load phase."""
        if not self.no_load_points:
            return
        engine = self.engine
        check_running(engine)
        if self.config.get('use_long_no_load_integration') is False:
            engine._emit('status', '[调试空载] 采用普通效率0%负载采集')
            if self.config.get('use_pd'):
                self.setup.connect_protocol_device()
            for point in self.no_load_points:
                check_running(engine)
                self._sample_no_load(point, None)
            return
        # Drain any already-started background read before telling the operator
        # to unplug output connections. Keep ownership throughout the checkpoint.
        with engine._eff_owned_acquisition():
            failures = []
            for method, args in ((engine.load.set_output, (False,)), (engine.load.set_current, (0,))):
                try:
                    _run_test_command(engine, method, *args, energize=False)
                except Exception as error:
                    failures.append('%s: %s' % (method.__name__, error))
            if failures:
                raise RuntimeError('空载前负载OFF/归零未确认: %s' % '；'.join(failures))
            check_running(engine)
            groups = []
            for point in self.no_load_points:
                ac = {'ac_v': point.ac_v, 'ac_f': point.ac_f}
                if ac not in groups:
                    groups.append(ac)
            prepared = {}
            if not self.config.get('use_pd'):
                first = self.no_load_points[0]
                previous = (self.setup.last_ac or getattr(self.setup, 'last_input_ac', None)
                            or getattr(self.setup, 'no_load_last_ac', None))
                if previous is not None and previous[0] > first.ac_v:
                    prepared[first.n] = prepare_no_load_input(engine, self.config, first, self.setup)
            # This observation precedes the operator's request to detach the DUT.
            # It is only a meter-side reading and cannot certify CC or wiring.
            before_disconnect = read_km_observation(engine)
            if self.config.get('use_pd'):
                connection = {'state': 'cc_release_pending', 'source': 'km003c_usb_adc',
                              'checkpoint_kind': 'energy_no_load_cc_release', 'run_id': get_run_id(),
                              'threshold_v': CC_RELEASE_MAX_VOLTAGE_V}
            else:
                connection = wait_for_detachment(engine, groups, km003c_before_disconnect=before_disconnect)
            for point in self.no_load_points:
                check_running(engine)
                self._sample_no_load(point, connection, before_disconnect, prepared.get(point.n))

    def _sample_no_load(self, point, connection, before_disconnect=None, conditioning=None):
        engine = self.engine
        self.execution_order += 1
        record = dict(point.record_fields(), planned_n=point.n,
                      execution_order=self.execution_order, sampling_phase='no_load',
                      no_load_connection=copy.deepcopy(connection), measurement_source='ac_input_only',
                      measurement_kind='no_load',
                      km003c_observation={'before_disconnect': copy.deepcopy(before_disconnect)},
                      no_load_acquisition_policy='ordinary_efficiency' if connection is None
                      else 'standard_long_integration')
        if isinstance(self.config.get('energy_continuation'), dict):
            record['continuation'] = copy.deepcopy(self.config['energy_continuation'])
        fatal = None
        try:
            if connection is None:
                from .efficiency_no_load import acquire_adapter_no_load, acquire_pd_no_load
                if self.config.get('use_pd'):
                    result = acquire_pd_no_load(engine, self.config, replace(point, shared_no_load=True), self.setup)
                else:
                    result = acquire_adapter_no_load(engine, self.config, point, self.setup)
                if result.get('error'):
                    raise RuntimeError('；'.join(result['error']))
                record.update(result)
                record['no_load_connection']['run_id'] = get_run_id()
            else:
                self._sample_standard_no_load(record, point, connection, conditioning)
        except _TestStopped:
            raise
        except Exception as error:
            if isinstance(error, (AcquisitionCleanupError, NoLoadConditioningError)):
                fatal = error
            else:
                check_running(engine)
            self.no_load_errors += 1
            record.update(pin=None, vout=None, iout=None, pout=None, eff=None, pf=None, thd=None,
                          measurement_status='failed', error_reason='%s: %s' % (type(error).__name__, error))
            engine._emit('error', '空载测点失败', record['error_reason'])
        engine._emit('data', record)
        self.processed.add(point.n)
        engine._emit('progress', len(self.processed), self.total_points)
        if fatal is not None:
            raise fatal

    def _sample_standard_no_load(self, record, point, connection, conditioning):
        engine = self.engine
        record['no_load_preconditioning'] = conditioning or prepare_no_load_input(
            engine, self.config, point, self.setup)
        check_running(engine)
        engine._eff_wait(self.config.get('settle_delay', 1))
        automatic_cc = connection.get('checkpoint_kind') == 'energy_no_load_cc_release'
        if automatic_cc:
            engine._emit('status', '[空载] 正在释放POWER-Z的CC下拉并核验VBUS')
            released = _run_test_command(engine, engine.pd.release_cc_for_no_load)
            if (not isinstance(released, tuple) or len(released) < 3
                    or not isinstance(released[2], dict) or released[2].get('status') != 'verified'):
                raise RuntimeError('KM003C未返回CC释放核验证据')
            record['no_load_connection']['release'] = copy.deepcopy(released[2])
        record['km003c_observation']['before'] = read_km_observation(engine)
        if automatic_cc:
            require_cc_off_observation(record['km003c_observation']['before'])
            record['no_load_connection']['before'] = copy.deepcopy(record['km003c_observation']['before'])
        seconds = self.config['no_load_integration_s']
        if is_cn_energy(self.config):
            # CNIS recommends measuring one minute after entering no load.
            # Keep checking released VBUS while waiting, without any DC
            # instrument reads or protocol negotiation.
            self.engine._emit('status', '[标准空载] 输出已断开，稳定等待60秒后开始积分')
            started = time.monotonic()
            while time.monotonic() - started < NO_LOAD_SETTLE_SECONDS:
                engine._eff_wait(min(5, NO_LOAD_SETTLE_SECONDS - (time.monotonic() - started)))
                if automatic_cc:
                    require_cc_off_observation(read_km_observation(engine))
            record['standard_method'] = {
                'revision': CN_METHOD_REVISION, 'no_load_settle_s': time.monotonic() - started,
            }
        engine._emit('status', '[标准空载] AC%.0fV/%.0fHz，仅测输入功率，完整积分%ds' % (
            point.ac_v, point.ac_f, seconds))
        monitor = None
        if automatic_cc:
            during = record['no_load_connection']['during'] = []
            record['no_load_connection']['monitor_interval_s'] = 5
            def monitor(elapsed):
                sample = read_km_observation(engine)
                sample['elapsed_s'] = round(elapsed, 3)
                during.append(sample)
                require_cc_off_observation(sample)
        record.update(acquire_input_power(engine, seconds, monitor=monitor))
        record['km003c_observation']['after'] = read_km_observation(engine)
        if automatic_cc:
            require_cc_off_observation(record['km003c_observation']['after'])
            record['no_load_connection'].update(
                state='cc_released_verified',
                confirmed_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                after=copy.deepcopy(record['km003c_observation']['after']))
            record['quality_reason'] = 'POWER-Z释放CC下拉，积分前后及积分期间VBUS持续低于0.8V；采集AC输入完整积分平均功率'

    def finalize_failures(self):
        return super().finalize_failures() + self.no_load_errors
