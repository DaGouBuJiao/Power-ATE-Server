"""Owned, cancellable acquisition for ordinary and intermittent efficiency points."""
from src.utils.record_time import record_time_fields
from contextlib import contextmanager
import math
import statistics
import sys
import threading
import time

from .commands import _TestStopped, _run_test_command, _run_test_measure
from .failures import measurement_reasons, report_failure
from .efficiency_statistics import (finite, sample_valid, summarize, assess_steady,
                                    integration_agrees, invalid_sample_reason,
                                    persistent_noise_requires_integration)


class IntegrationRecoveryRequired(RuntimeError):
    """Instrument cleanup is uncertain; automatic retry must not energize it."""


class EfficiencyAcquisitionServices:
    def _eff_recovery_result(self):
        reason = getattr(self, '_eff_integration_recovery_error', None)
        if reason:
            return {'error': [reason], 'retryable': False, 'requires_recovery': True,
                    'integration_cleanup_failed': True, 'converged': False}
        return None

    def _eff_cleanup_failed(self, operation, error):
        reason = '%s: %s；功率计状态不确定，需恢复后再测' % (operation, error)
        previous = getattr(self, '_eff_integration_recovery_error', None)
        self._eff_integration_recovery_error = '%s；%s' % (previous, reason) if previous else reason
        report_failure(self, operation, str(error), phase='cleanup')

    def _eff_check_budget(self, deadline=None):
        if not self.running:
            raise _TestStopped('效率采样已停止')
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError('效率采集期限已到，未接受逾期读数')

    def _eff_wait(self, seconds):
        remaining = max(0, float(seconds))
        while remaining > 0:
            if not self.running:
                raise _TestStopped('效率测试已停止')
            delay = min(0.1, remaining)
            time.sleep(delay)
            remaining -= delay

    @contextmanager
    def _eff_owned_acquisition(self):
        lock = getattr(self, '_measurement_cycle_lock', None)
        if lock is None:
            lock = self._measurement_cycle_lock = threading.RLock()
        acquired = False
        try:
            deadline = time.monotonic() + 15
            while not acquired:
                if not self.running:
                    raise _TestStopped('等待测量所有权期间停止')
                acquired = lock.acquire(timeout=0.1)
                if not acquired and time.monotonic() >= deadline:
                    raise TimeoutError('后台测量尚未退出，未启动新的积分窗口')
            previous_pause = getattr(self, '_meas_paused', False)
            flags = {key: getattr(self, key, False) for key in ('_skip_thd_pf', '_thd_pf_flag', '_integ_flag')}
            self._measurement_epoch = getattr(self, '_measurement_epoch', 0) + 1
            self._meas_paused = True
            self._skip_thd_pf = True
            self._thd_pf_flag = False
            self._integ_flag = False
            yield
        finally:
            if acquired:
                for key, value in flags.items():
                    setattr(self, key, value)
                self._meas_paused = previous_pause
                lock.release()

    def _eff_fresh_sample(self, with_power=True, deadline=None):
        def check_budget():
            self._eff_check_budget(deadline)

        check_budget()
        # Read actual devices, never a prior point's display cache or DMM fallback.
        # Native driver queries already have bounded deadlines. Each call completes
        # before ownership is released, so no timed-out Future can outlive a point.
        started = time.monotonic()
        vout = self._read_dmm()
        check_budget()
        iout = self._read_load()
        check_budget()
        pin = self._read_power_meter()[0] if with_power else 1.0
        check_budget()
        finished = time.monotonic()
        return {'t': finished, 'pin': pin, 'vout': vout, 'iout': iout,
                'sample_started_at': started, 'sample_finished_at': finished,
                'sample_duration_s': finished - started}

    def _eff_window(self, seconds, target_cur, target_voltage, deadline=None, monitor=None, strict_cleanup=True):
        recovery = self._eff_recovery_result()
        if recovery:
            raise IntegrationRecoveryRequired(recovery['error'][0])
        self._eff_check_budget(deadline)
        seconds = int(math.ceil(seconds))
        configure = getattr(self.pwr, 'configure_integration', None)
        if callable(configure):
            _run_test_command(self, configure, seconds)
        else:  # Explicit third-party/fake compatibility, genuine 66205 declares it.
            _run_test_command(self, self.pwr.set_integration, False, energize=False)
            _run_test_command(self, self.pwr.set_integration_time, seconds)
        rows = []
        started = False
        try:
            initial = self._eff_fresh_sample(with_power=False, deadline=deadline)
            if not sample_valid(initial, target_cur, target_voltage):
                raise ValueError(measurement_reasons(self, '积分开始前输出未达到设定值或读数无效'))
            if deadline is not None and time.monotonic() + seconds + 5 > deadline:
                raise TimeoutError('采集期限不足以启动完整%ds积分窗口' % seconds)
            started = True  # Even a partially accepted ON requires an independent OFF.
            start = time.monotonic()
            begin = getattr(self.pwr, 'start_integration_window', None)
            if callable(begin):
                _run_test_command(self, begin)
                start = getattr(self.pwr, '_integration_started_at', start)
            else:
                _run_test_command(self, self.pwr.set_integration, True)
            initial['t'] = start
            rows.append(initial)
            while time.monotonic() < start + seconds:
                self._eff_wait(min(0.5, max(0, start + seconds - time.monotonic())))
                row = self._eff_fresh_sample(with_power=False, deadline=deadline)
                if not sample_valid(row, target_cur, target_voltage):
                    raise ValueError(measurement_reasons(self, '积分窗口内输出变化或通信读数缺失'))
                rows.append(row)
                if monitor is not None:
                    monitor(time.monotonic() - start)
            # Completed-window W is held by NORMAL mode. Sentinel -1 means the
            # first integration is incomplete; never substitute an instantaneous W.
            state_fn = getattr(self.pwr, 'read_integration_state', None)
            if callable(state_fn):
                state_deadline = start + seconds + 5
                if deadline is not None:
                    state_deadline = min(state_deadline, deadline)
                while True:
                    self._eff_check_budget(state_deadline)
                    state = _run_test_measure(self, state_fn)
                    self._eff_check_budget(state_deadline)
                    if state == 'FINISH':
                        break
                    if state != 'RUNNING' or time.monotonic() >= state_deadline:
                        raise TimeoutError('积分窗口未完成: TRIG=%r，窗口%ds' % (state, seconds))
                    self._eff_wait(0.1)
            self._eff_check_budget(deadline)
            pin = _run_test_measure(self, self.pwr.read_power)
            self._eff_check_budget(deadline)
            if not finite(pin) or pin <= 0:
                raise ValueError('功率计积分未得到有效平均功率: Pin=%r' % pin)
            if len(rows) < 3:
                raise ValueError('积分窗口内有效输出样本不足3个')
            gaps = [b['t'] - a['t'] for a, b in zip(rows, rows[1:])]
            if max(gaps) > max(3.0, seconds * 0.25):
                raise ValueError('积分窗口内输出采样存在%.2fs空缺' % max(gaps))
            # Clip the last segment to the hardware window; reads after the end
            # cannot increase the weight of a later operating condition.
            end = start + seconds
            if rows[-1]['t'] > end:
                before, after = rows[-2], rows[-1]
                ratio = (end - before['t']) / (after['t'] - before['t'])
                rows[-1] = {key: before[key] + ratio * (after[key] - before[key])
                            for key in ('vout', 'iout', 'pin')}
                rows[-1]['t'] = end
            stats = summarize(rows)
            stats.update(pin=pin, eff=100 * stats['pout'] / pin, integration_s=seconds)
            if not 0 <= stats['eff'] <= 100:
                raise ValueError('积分平均效率%.3f%%超出0~100%%，输入和输出功率不一致' % stats['eff'])
            return stats
        finally:
            if started:
                pending_error = sys.exc_info()[1]
                try:
                    stop = getattr(self.pwr, 'stop_integration_window', None)
                    if callable(stop):
                        _run_test_command(self, stop, energize=False)
                    else:
                        _run_test_command(self, self.pwr.set_integration, False, energize=False)
                except Exception as error:
                    self._eff_cleanup_failed('功率计积分停止失败', error)
                    if strict_cleanup and not isinstance(pending_error, _TestStopped):
                        raise IntegrationRecoveryRequired(self._eff_integration_recovery_error) from error

    def _eff_integrate(self, cfg, target_cur, target_voltage, force=False):
        recovery = self._eff_recovery_result()
        if recovery:
            return recovery
        seconds = cfg.get('pm_integ_s', 10) if force else cfg.get('integ_wait', 30)
        if not finite(seconds) or not 1 <= seconds <= 120:
            return {'error': ['积分时长必须为1~120秒的有限数值']}
        maximum = int(math.ceil(seconds))
        initial = maximum if force else min(10, maximum)
        snapshot = None
        modified = False
        windows = []
        converged = None if force else False
        result = None
        try:
            self._eff_check_budget(cfg.get('acquisition_deadline'))
            snapshot_fn = getattr(self.pwr, 'read_integration_settings', None)
            if callable(snapshot_fn):
                snapshot = _run_test_measure(self, snapshot_fn)
                self._eff_check_budget(cfg.get('acquisition_deadline'))
                if not snapshot or snapshot.get('enabled') is not False or snapshot.get('trigger_state') not in ('STOP', 'FINISH'):
                    return {'error': ['功率计积分原状态无法确认或已有积分在运行，未覆盖原设置']}
            durations = [initial] if force else [initial, initial, maximum, maximum]
            for duration in durations:
                deadline = cfg.get('acquisition_deadline')
                if deadline is not None and (not finite(deadline) or time.monotonic() + duration + 5 > deadline):
                    raise TimeoutError('采集期限不足以开始完整%ds积分窗口' % duration)
                self._emit('status', '功率积分窗口 %d，%ds；等待完整能量平均' % (len(windows) + 1, duration))
                modified = True
                windows.append(self._eff_window(duration, target_cur, target_voltage, deadline,
                                                strict_cleanup=True))
                if len(windows) >= 2 and all(integration_agrees(windows[-2][key], windows[-1][key]) for key in ('pin', 'pout')):
                    converged = True
                    break
            duration = sum(row['integration_s'] for row in windows)
            result = {key: sum(row[key] * row['integration_s'] for row in windows) / duration
                      for key in ('pin', 'vout', 'iout', 'pout')}
            result['eff'] = 100 * result['pout'] / result['pin']
            result.update(measurement_method='integration', integration_s=duration,
                          integration_windows=len(windows), pin_integration_windows=[row['pin'] for row in windows],
                          samples=sum(row['samples'] for row in windows), converged=converged,
                          convergence_evaluated=not force,
                          measurement_duration_s=duration, eff_std_pct=None,
                          pin_std_w=statistics.pstdev(row['pin'] for row in windows),
                          pout_std_w=statistics.pstdev(row['pout'] for row in windows),
                          quality_reason=('按指定完整积分窗口采集，单窗口未评估相邻窗口收敛' if force else
                                          '相邻积分窗口输入与输出平均功率收敛' if converged else
                                          '已到积分时长上限，窗口结果仍波动；保留全部有效窗口平均值'))
            return result
        except _TestStopped:
            raise
        except Exception as error:
            result = {'error': ['输入功率积分采集失败: %s' % error]}
            return result
        finally:
            pending_error = sys.exc_info()[1]
            if modified and snapshot is not None:
                try:
                    _run_test_command(self, self.pwr.restore_integration_settings, snapshot, energize=False)
                except Exception as error:
                    self._eff_cleanup_failed('功率计积分设置恢复失败', error)
                    if result is None and not isinstance(pending_error, _TestStopped):
                        raise IntegrationRecoveryRequired(self._eff_integration_recovery_error) from error
            recovery = self._eff_recovery_result()
            if result is not None and recovery:
                result.update(recovery)

    def _eff_integrate_or_defer(self, cfg, target_cur, target_voltage, *,
                                defer=False, force=False, reason='', probe=None):
        if defer:
            # A scheduling request is not a measurement or an unsuccessful
            # attempt. Missing reads must not silently authorize a later window.
            ready = (probe is not None and finite(probe.get('pin')) and probe['pin'] >= 0
                     and sample_valid(dict(probe, pin=1.0), target_cur, target_voltage))
            if not ready:
                return {'error': [measurement_reasons(self, '积分后置判断时读数无效或输出未达到设定值')]}
            return {'integration_deferred': True, 'integration_reason': reason}
        result = self._eff_integrate(cfg, target_cur, target_voltage, force=force)
        if reason and 'error' not in result:
            result['quality_reason'] = reason + '；' + result['quality_reason']
        return result

    def acquire_efficiency_point(self, cfg, target_cur, target_voltage=None,
                                 rated_current=None, first_in_group=False,
                                 defer_integration=False, require_integration=False):
        del first_in_group  # Every point is independently settled and sampled.
        try:
            with self._eff_owned_acquisition():
                recovery = self._eff_recovery_result()
                if recovery:
                    return recovery
                absolute_deadline = cfg.get('acquisition_deadline')
                if absolute_deadline is not None and (not finite(absolute_deadline) or time.monotonic() >= absolute_deadline):
                    return {'error': ['效率采集期限已到，未启动新的测量']}
                self._eff_wait(cfg.get('settle_delay', 1))
                deadline = time.monotonic() + max(1, min(600, float(cfg.get('max_timeout', 30))))
                if absolute_deadline is not None:
                    deadline = min(deadline, absolute_deadline)
                probe = self._eff_fresh_sample(deadline=deadline)
                if cfg.get('use_pm_integ', False):
                    result = self._eff_integrate_or_defer(
                        cfg, target_cur, target_voltage, force=True, defer=defer_integration,
                        reason='全点固定功率积分', probe=probe)
                elif require_integration:
                    # The late phase starts fresh and must not accept a quiet
                    # instant after an earlier PFC/burst observation as steady.
                    result = self._eff_integrate(cfg, target_cur, target_voltage)
                else:
                    rows = []
                    integration_ready_samples = 0
                    saw_zero_input = False
                    reason = '未取得有效测量'
                    result = None
                    row = probe
                    sample_index = 0
                    previous_phase = 0.0
                    while time.monotonic() < deadline:
                        # Burst-mode PFC may legitimately report 0W while its
                        # output remains powered. Such a read cannot provide an
                        # instantaneous efficiency denominator, but does prove
                        # fresh, valid output for a completed energy window.
                        ready = finite(row.get('pin')) and row['pin'] >= 0 and sample_valid(
                            dict(row, pin=1.0), target_cur, target_voltage)
                        integration_ready_samples = min(20, integration_ready_samples + 1) if ready else 0
                        saw_zero_input = (saw_zero_input or row['pin'] == 0) if ready else False
                        if cfg.get('use_integ', True) and saw_zero_input and integration_ready_samples >= 3:
                            reason = '已观察到0W间歇输入且输出有效，使用完整能量平均'
                            self._emit('status', reason)
                            result = self._eff_integrate_or_defer(
                                cfg, target_cur, target_voltage, defer=defer_integration,
                                reason=reason, probe=row)
                            break
                        if sample_valid(row, target_cur, target_voltage):
                            rows.append(row)
                            # Covers the entire six-second observation window
                            # even at the smallest supported, dithered interval.
                            rows = rows[-160:]
                            good, reason, stats = assess_steady(rows, cfg)
                            if good:
                                result = dict(stats, measurement_method='steady', integration_s=0,
                                              integration_windows=0, converged=True, quality_reason=reason)
                                break
                            if (defer_integration and cfg.get('use_integ', True)
                                    and persistent_noise_requires_integration(rows, cfg)):
                                reason = '连续独立窗口均值稳定但效率持续波动，后置完整功率积分'
                                self._emit('status', reason)
                                result = self._eff_integrate_or_defer(
                                    cfg, target_cur, target_voltage, defer=True,
                                    reason=reason, probe=row)
                                break
                        else:
                            reason = ('输入瞬时功率为0W，输出读数有效，等待完整能量平均' if ready else
                                      measurement_reasons(self, invalid_sample_reason(row, target_cur, target_voltage)))
                            rows.clear()  # Steady efficiency requires positive denominators.
                        sample_index += 1
                        base_interval = min(0.25 if cfg.get('fast_mode') else 0.5,
                                            max(0.1, float(cfg.get('stability_interval', 1))))
                        # Deterministic non-repeating phase walk breaks the
                        # fixed-period sampling lattice without biasing a load
                        # class or changing the long-run mean polling interval.
                        phase = (sample_index * 0.6180339887498949) % 1.0
                        # Move the observation phase itself, rather than merely
                        # jittering intervals (whose cumulative offsets may stay
                        # in one narrow phase band and still miss every pulse).
                        interval = base_interval * (1.0 + phase - previous_phase)
                        previous_phase = phase
                        self._eff_wait(min(interval, max(0.0, deadline - time.monotonic())))
                        if time.monotonic() >= deadline:
                            break  # Do not acquire a new read after the deadline.
                        row = self._eff_fresh_sample(deadline=deadline)
                    if result is None:
                        if cfg.get('use_integ', True) and integration_ready_samples >= 3:
                            self._emit('status', '稳态采样未收敛(%s)，转为完整功率积分' % reason)
                            result = self._eff_integrate_or_defer(
                                cfg, target_cur, target_voltage, defer=defer_integration,
                                reason='稳态采样未收敛(%s)，转为完整功率积分' % reason, probe=row)
                        else:
                            result = {'error': ['效率稳态采样超时: %s' % reason],
                                      'last_sample': {key: row.get(key) if finite(row.get(key)) else None
                                                      for key in ('t', 'pin', 'vout', 'iout')},
                                      'target_voltage': target_voltage, 'target_current': target_cur}
                if result.get('integration_deferred') is True:
                    return result  # Never publish partial readings/cache/THD/PF.
                if 'error' not in result:
                    result.update(record_time_fields())
                    if cfg.get('use_thd_pf', True) and not cfg.get('fast_mode', False) and result['pin'] > 1:
                        warnings = []
                        for key in ('thd', 'pf'):
                            method = getattr(self.pwr, 'read_' + key, None)
                            if callable(method):
                                value, reason = self._read_with_retry(method, key.upper(), retries=0)
                            else:
                                value, reason = None, '%s: 功率计未提供该读数接口' % key.upper()
                            valid = finite(value) and (value >= 0 if key == 'thd' else -1 <= value <= 1)
                            result[key] = value if valid else None
                            if not valid:
                                warnings.append(reason or '%s: 功率计返回无效或超出范围的附加读数' % key.upper())
                        if warnings:
                            result['optional_measurement_errors'] = warnings
                            result['quality_reason'] += '；附加测量未完成：' + '；'.join(warnings)
                    cache_lock = getattr(self, '_meas_lock', None)
                    if cache_lock is not None:
                        with cache_lock:
                            self._latest_meas = dict(result)
                    callback = getattr(self, '_meas_callback', None)
                    if callback:
                        callback(dict(result))
                return result
        except _TestStopped:
            raise
        except Exception as error:
            return {'error': ['效率点采集失败: %s' % error]}
