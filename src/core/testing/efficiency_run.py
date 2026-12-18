"""Efficiency orchestration: one acquisition path, bounded retries, final outcomes."""
import time
from dataclasses import replace

from .artifacts import _perf
from .commands import _TestStopped
from .efficiency_attempts import AttemptLedger
from .efficiency_plan import integration_reason, partition_efficiency_plan, is_pd_no_load_point
from .planning import _eff_power_proxy
from .efficiency_setup import EfficiencySetup, PointPreparationError, check_running
from .efficiency_warmup import warmup
from .no_load_conditioning import NoLoadConditioningError


class EfficiencyRecoveryRequired(RuntimeError):
    """Acquisition cleanup failed; only lifecycle shutdown may follow."""


class EfficiencyRun:
    def __init__(self, engine, config, points):
        self.engine = engine
        self.config = config
        protocol = (config.get('fast_charge_protocol') or 'pd') if config.get('use_pd') else 'adapter'
        self.points = tuple(replace(point, protocol=protocol) for point in points)
        self.ledger = AttemptLedger(self.points)
        self.setup = EfficiencySetup(engine, config)
        self.finalized = False
        self.deferred = {}
        self.processed = set()
        self.execution_order = 0
        self.published_failures = set()

    def _display_point(self, point):
        # Scheduling can defer original point 81 until 48 points have finished.
        # Display execution progress, preserving n for identity, retry and export.
        return replace(point, display_index=len(self.processed) + 1,
                       display_total=getattr(self, 'total_points', len(self.points)))

    def _attempt(self, outcome, *, retry=False, force_group=False, phase='ordinary'):
        point = self._display_point(outcome.point)
        engine = self.engine
        adapter_zero = point.current == 0 and not is_pd_no_load_point(self.config, point)
        if is_pd_no_load_point(self.config, point) or adapter_zero:
            from .efficiency_no_load import acquire_pd_no_load, acquire_adapter_no_load
            _perf.begin_point(point.n, point.ac_v, point.ac_f, point.pd_v, point.current)
            try:
                acquire = acquire_adapter_no_load if adapter_zero else acquire_pd_no_load
                result = acquire(engine, self.config, point, self.setup)
                self._record(outcome, result, phase=phase)
                if outcome.succeeded:
                    engine._emit('data', outcome.data())
                return True
            except _TestStopped:
                raise
            except Exception as error:
                self._record(outcome, {'error': ['空载采集或收尾失败: %s' % error],
                                       'retryable': False}, phase=phase, retryable=False)
                raise
            finally:
                _perf.end_point(outcome.succeeded)
        engine._emit('status', '%s %s，开始同步采集' % ('[重试]' if retry else '[效率]', point.context))
        _perf.begin_point(point.n, point.ac_v, point.ac_f, point.pd_v, point.current)
        operation = 'AC/协议分组准备'
        deferred = False
        try:
            started = time.monotonic()
            conditioning = None
            if point.current == 0:
                from .no_load_conditioning import prepare_efficiency_no_load_input
                operation = '空载5%载预处理'
                conditioning = prepare_efficiency_no_load_input(engine, self.config, point, self.setup)
            first = self.setup.prepare_group(point, force=force_group)
            operation = '负载电流设置与输出开启'
            self.setup.set_point_current(point)
            operation = '输出保护检测与恢复'
            self.setup.recover_protection(point)
            _perf.log_phase('setup', time.monotonic() - started)
            started = time.monotonic()
            operation = '同步效率采集'
            if phase == 'standard':
                from .energy_method import acquire_cn_active
                result = acquire_cn_active(engine, self.config, point)
            else:
                result = engine.acquire_efficiency_point(
                    self.config, target_cur=point.current, target_voltage=point.pd_v,
                    rated_current=point.rated_current, first_in_group=first,
                    defer_integration=phase == 'ordinary', require_integration=phase == 'integration')
            if isinstance(result, dict) and result.get('requires_recovery'):
                self._record(outcome, result, phase=phase, retryable=False)
            check_running(engine)
            if conditioning is not None and isinstance(result, dict):
                result = dict(result, no_load_preconditioning=conditioning)
            if isinstance(result, dict) and result.get('integration_deferred') is True:
                if phase == 'ordinary':
                    deferred = True
                    reason = result.get('integration_reason') or '采集确认需要功率积分'
                    self.deferred[point.n] = reason
                    _perf.log_phase('integration_deferred', time.monotonic() - started)
                    engine._emit('status', '[积分后置] %s：%s；留待常规点完成后重新采集' % (point.context, reason))
                    return False
                result = {'error': ['积分阶段不能再次后置，未取得完整积分结果']}
            self._record(outcome, result, phase=phase)
            _perf.log_phase('acquisition', time.monotonic() - started)
        except EfficiencyRecoveryRequired:
            raise
        except _TestStopped:
            recovery = getattr(engine, '_eff_integration_recovery_error', None)
            if recovery and not (outcome.result or {}).get('requires_recovery'):
                self._record(outcome, {'error': [recovery], 'requires_recovery': True,
                                      'retryable': False, 'integration_cleanup_failed': True},
                             phase=phase, retryable=False)
            raise
        except PointPreparationError as error:
            self._record(outcome, {'error': [str(error)], 'protected': error.protected},
                         retryable=False, phase=phase, failure_phase=error.phase)
        except NoLoadConditioningError:
            # A failed OFF/zero acknowledgement remains a real cleanup fault
            # even if cancellation arrived during the conditioning pulse.
            raise
        except Exception as error:
            check_running(engine)
            raise RuntimeError('%s %s失败: %s: %s' %
                               (point.context, operation, type(error).__name__, error)) from error
        finally:
            _perf.end_point(None if deferred else outcome.succeeded)
        if outcome.succeeded:
            engine._emit('data', outcome.data())
            if outcome.result.get('converged') is False:
                engine._emit('status', '[质量提示] %s 未收敛: %s' % (
                    point.context, outcome.result.get('quality_reason') or '请结合时间窗和采样质量分析'))
            elif retry:
                engine._emit('status', '[重试成功] %s，先前尝试仅保留在记录历史' % point.context)
        else:
            engine._emit('status', '[尝试未成功] %s: %s' %
                         (point.context, '；'.join(outcome.result['error'])))
        return True

    def _record(self, outcome, result, *, phase, retryable=True, failure_phase='measurement'):
        self.execution_order += 1
        if isinstance(result, dict):
            protocol = (self.config.get('fast_charge_protocol') or 'pd') if self.config.get('use_pd') else 'adapter'
            result = dict(result, protocol=protocol, fast_charge_protocol=protocol,
                          mode=protocol.upper() if protocol != 'adapter' else '适配器', planned_n=outcome.point.n,
                          execution_order=self.execution_order, sampling_phase=phase)
            if outcome.point.n in self.deferred:
                reason = self.deferred[outcome.point.n]
                result['integration_deferred_reason'] = reason
                if not result.get('error'):
                    result['quality_reason'] = (result.get('quality_reason', '') +
                                               '；常规点完成后采集积分点，后置原因：' + reason).lstrip('；')
        recovery_required = isinstance(result, dict) and bool(result.get('requires_recovery'))
        if isinstance(result, dict):
            retryable = retryable and result.get('retryable') is not False and not recovery_required
        outcome.record(result, retryable=retryable, phase=failure_phase)
        if recovery_required:
            # Persist and publish before cancellation can bypass finalization.
            self.engine._emit('data', outcome.data())
            self.engine._emit('error', '效率采集需要恢复', '; '.join(outcome.result['error']))
            self.published_failures.add(outcome.point.n)
            check_running(self.engine)
            raise EfficiencyRecoveryRequired('%s: %s' % (
                outcome.point.context, '; '.join(outcome.result['error'])))

    def _progress(self, outcome):
        if not outcome.succeeded and outcome.retryable and len(outcome.attempts) < 2:
            return  # A retry or a later integration may still be outstanding.
        if outcome.point.n not in self.processed:
            self.processed.add(outcome.point.n)
            self.engine._emit('progress', len(self.processed), len(self.points))

    def _retry(self, phase):
        pending = [outcome for outcome in self.ledger.retries()
                   if len(outcome.attempts) == 1
                   and (outcome.point.n in self.deferred) == (phase == 'integration')]
        if pending:
            self.engine._emit('status', '[重试] %d个%s阶段测点各重试一次，使用相同采集策略' % (
                len(pending), '积分' if phase == 'integration' else '常规'))
        last_group = None
        for outcome in pending:
            check_running(self.engine)
            group_changed = last_group != outcome.point.group_key
            if self._attempt(outcome, retry=True, force_group=group_changed, phase=phase):
                self._progress(outcome)
            last_group = outcome.point.group_key

    def execute(self):
        _perf.start()
        self.setup.connect_protocol_device()
        warmup(self.engine, self.config, self.points, self.setup)
        ordinary, integrated = partition_efficiency_plan(self.config, self.points)
        self.deferred = {point.n: integration_reason(self.config, point) for point in integrated}
        self.engine._emit('status', '[测点编排] 常规%d点先测，已知积分%d点最后测；运行中确认需要积分的点也后置' % (
            len(ordinary), len(integrated)))
        zero_points = [point for point in self.points if point.current == 0]
        ordinary = tuple(point for point in ordinary if point.current != 0)
        for point in zero_points:
            self.deferred.pop(point.n, None)
        for point in ordinary:
            check_running(self.engine)
            outcome = self.ledger.outcomes[point.n]
            if self._attempt(outcome):
                self._progress(outcome)
        # Retry ordinary measurements before any long energy window can cool the
        # DUT. A retry can discover burst input and join the late phase once.
        self._retry('ordinary')
        if self.deferred:
            self.engine._emit('status', '[积分阶段] 常规测点已完成，重新建立各工况并采集%d个积分点' % len(self.deferred))
            # Preserve protocol failure scope, but never reuse the last ordinary
            # condition or its samples just because the first late point matches.
            self.setup.last_ac = self.setup.last_voltage = None
        late_points = [point for point in self.points if point.n in self.deferred]
        # Original n is grouped by each voltage profile's peak, not the point's
        # own power. Both automatic and fixed integration must measure every
        # higher-power point before lower-power windows can cool the DUT. This
        # changes scheduling only; fixed windows remain fixed, adaptive remain
        # adaptive. n remains identity and breaks equal-power ties stably.
        late_points.sort(key=lambda point: (
            -_eff_power_proxy(point.pd_v, point.current, bool(self.config.get('use_pd'))), point.n))
        for point in late_points:
            check_running(self.engine)
            outcome = self.ledger.outcomes[point.n]
            if self._attempt(outcome, phase='integration'):
                self._progress(outcome)
            if not outcome.succeeded and outcome.retryable and len(outcome.attempts) == 1:
                # Retry here while the current power condition is still warm;
                # a batch retry after every light window would undo the purpose
                # of the late phase. Existing fresh group preparation is reused.
                self.engine._emit('status', '[重试] %s 积分失败，重新建立工况并立即重试一次' %
                                  self._display_point(point).context)
                self._attempt(outcome, retry=True, force_group=True, phase='integration')
                self._progress(outcome)

        # One continuous no-load batch follows all loaded acquisitions/retries.
        for point in zero_points:
            check_running(self.engine)
            outcome = self.ledger.outcomes[point.n]
            if self._attempt(outcome, phase='no_load'):
                self._progress(outcome)
            if not outcome.succeeded and outcome.retryable and len(outcome.attempts) == 1:
                self._attempt(outcome, retry=True, force_group=True, phase='no_load')
                self._progress(outcome)

    def finalize_failures(self):
        if self.finalized:
            return len(self.ledger.failed())
        self.finalized = True
        failures = self.ledger.failed()
        for outcome in failures:
            if outcome.point.n in self.published_failures:
                continue
            details = []
            for attempt in outcome.attempt_errors:
                details.append('尝试%d[%s]: %s' % (attempt['attempt'], attempt['phase'], '；'.join(attempt['errors'])))
            self.engine._emit('data', outcome.data())
            self.engine._emit('error', '效率测点最终失败', '%s；%s' % (outcome.point.context, '；'.join(details)))
        return len(failures)
