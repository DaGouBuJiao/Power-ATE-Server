"""Bounded OCP acquisition and independently recovered trip confirmation."""
from dataclasses import dataclass
import statistics

from src.core.ocp_logic import (
    COARSE_STEP, FINE_STEP, compute_drop_threshold, compute_start_from_rated,
    current_grid, detect_km003c_restart, finite_voltage, pd_voltage_matches,
)
from .commands import _TestStopped
from .failures import failure_reason
from .single_io import check_running, clock, command, point_deadline, wait
from .single_plan import count, number


@dataclass(frozen=True)
class ScanOptions:
    coarse_step: float = COARSE_STEP
    fine_step: float = FINE_STEP
    threshold_pct: float = 20.0
    step_wait: float = 1.0
    recover_timeout: float = 15.0
    settle_time: float = 2.0
    voltage_samples: int = 3
    confirm_count: int = 2
    max_scan_steps: int = 500
    measurement_timeout_s: float = 12.0
    sample_interval_s: float = 0.2
    max_retries: int = 3

    @classmethod
    def from_config(cls, cfg):
        coarse = number(cfg.get('coarse_step', COARSE_STEP), '粗扫步进', 0.001, 5)
        fine = number(cfg.get('fine_step', FINE_STEP), '精扫步进', 0.001, min(1, coarse))
        protocol = cfg.get('fast_charge_protocol', 'pd') or 'pd'
        default_threshold = 80.0 if cfg.get('use_pd') and protocol in ('qc', 'ufcs') else 20.0
        threshold = number(cfg.get('ocp_threshold_pct', default_threshold), '掉电阈值百分比', 1, 99)
        return cls(coarse, fine, threshold,
                   number(cfg.get('step_wait', 1), '步进等待', 0.05, 10),
                   number(cfg.get('recover_timeout', 15), '恢复超时', 1, 120),
                   number(cfg.get('settle_time', 2), '上电稳定等待', 0, 30),
                   count(cfg.get('voltage_samples', 3), '电压样本数', 1, 7),
                   count(cfg.get('confirm_count', 2), '独立确认次数', 1, 5),
                   count(cfg.get('max_scan_steps', 500), '最大扫描步数', 10, 5000),
                   number(cfg.get('measurement_timeout_s', 12), '读数时限', 2, 60),
                   number(cfg.get('sample_interval_s', 0.2), '采样间隔', 0.05, 2),
                   count(cfg.get('max_retries', 3), '最多尝试次数', 1, 5))


class ScanFailure(RuntimeError):
    def __init__(self, reason, *, retryable=True):
        super().__init__(reason)
        self.retryable = retryable


def hint_key(point, cfg):
    """Same output identity only; the enclosing run owns the hint lifetime."""
    return (cfg.get('fast_charge_protocol', 'pd') if cfg.get('use_pd') else 'adapter',
            point.pd_v, point.pd_group_id, point.rated_current)


@dataclass(frozen=True)
class SearchHint:
    key: tuple
    options: ScanOptions
    source_point: int
    baseline: float
    lower: float
    upper: float


def voltage_batch(engine, options, *, threshold=None, minimum=None, target=None,
                  hold_s=0, max_spread=None):
    """Require consecutive fresh finite samples with one unambiguous decision.

    An isolated spike or missing reading resets this batch at the same current.
    Its bounded timeout cannot cause a scan to advance to a higher current.
    """
    values, rejected = [], 0
    reason = '未读取到电压'
    started = clock(engine).monotonic()
    # Observe at the end of the requested hold, instead of adding an entire
    # sampling window after it. Never accept a nontrip before the full hold.
    initial_wait = max(0, hold_s - (options.voltage_samples - 1) * options.sample_interval_s)
    try:
        with point_deadline(engine, initial_wait + options.measurement_timeout_s):
            wait(engine, initial_wait)
            while True:
                check_running(engine)
                value = engine._read_vout_load(retries=0)
                check_running(engine)
                voltage = finite_voltage(value)
                if voltage is None:
                    rejected += 1
                    values.clear()
                    reason = failure_reason(engine, 'load_read', '电压读数缺失或不是有限非负数值')
                elif ((minimum is not None and voltage < minimum)
                      or (target is not None and not pd_voltage_matches(voltage, target))):
                    rejected += 1
                    values.clear()
                    reason = '输出电压%sV未达到要求%s' % (voltage, target if target is not None else minimum)
                else:
                    values.append(voltage)
                    if threshold is not None and len({v < threshold for v in values}) > 1:
                        # Preserve the newest sample as the start of a new batch.
                        rejected += len(values) - 1
                        values = [voltage]
                        reason = '电压样本跨越掉电阈值%sV，尚未得到一致判定' % threshold
                    if len(values) >= options.voltage_samples:
                        values = values[-options.voltage_samples:]
                        # Above-threshold is not yet a safe lower bracket while
                        # voltage is still falling through delayed protection.
                        # Keep the same current and a sliding fresh window; the
                        # existing point deadline bounds an unsettled DUT.
                        if ((threshold is not None and not all(v < threshold for v in values))
                                or max_spread is not None):
                            spread = max(values) - min(values)
                            tolerance = max(.05, statistics.median(values) * .02)
                            if max_spread is not None:
                                tolerance = min(tolerance, max_spread)
                            # At 20V a 2% window still allows ~0.4V of a slow
                            # collapse. Consecutive falling samples are a trend,
                            # not stable jitter, even inside that broad window.
                            falling = (threshold is not None and len(values) >= 3
                                       and all(a - b > .003 for a, b in zip(values, values[1:]))
                                       and values[0] - values[-1] > max(.015, statistics.median(values) * .001))
                            if spread > tolerance or falling:
                                rejected += 1
                                values = values[-(options.voltage_samples - 1):] if options.voltage_samples > 1 else []
                                reason = '未掉电电压仍在变化，不能建立未触发下界'
                                wait(engine, options.sample_interval_s)
                                continue
                        if clock(engine).monotonic() - started + 1e-9 < hold_s:
                            wait(engine, min(options.sample_interval_s,
                                             hold_s - (clock(engine).monotonic() - started)))
                            continue
                        return {'value': statistics.median(values), 'samples': list(values),
                                'min': min(values), 'max': max(values), 'rejected': rejected,
                                'elapsed_s': round(clock(engine).monotonic() - started, 3),
                                'triggered': all(v < threshold for v in values) if threshold is not None else None}
                wait(engine, options.sample_interval_s)
    except _TestStopped:
        raise
    except TimeoutError as exc:
        raise ScanFailure('电压采集 %.1fs 超时: %s' % (options.measurement_timeout_s, reason)) from exc


class OcpScanner:
    """Each attempt owns its evidence; only the caller publishes a final point."""
    def __init__(self, engine, point, options, cfg, *, hint=None):
        self.engine, self.point, self.options, self.cfg = engine, point, options, cfg
        self.start = compute_start_from_rated(point.rated_current)
        self.maximum = min(30, max(point.rated_current * 2, self.start + 1))
        self.phase = 'baseline'
        self.steps = 0
        self.lower = self.upper = self.candidate = self.trip_voltage = None
        self.baseline = self.threshold = None
        self.recover_ok = None
        self.diagnostics = []
        self.confirmations = 0
        self.hint = hint
        self.hint_diagnostic = {'status': 'not_available'}
        self.load_on = False
        self.recovery_diagnostics = []
        self.timings = {'probe_commands': 0.0, 'probe_observation': 0.0,
                        'recovery': 0.0, 'baseline': 0.0}

    def fields(self):
        return {'rated_current': self.point.rated_current, 'start_current': self.start,
                'max_current': self.maximum, 'coarse_step': self.options.coarse_step,
                'fine_step': self.options.fine_step, 'v_no_load': self.baseline,
                'drop_threshold': self.threshold, 'ocp_current': self.candidate,
                'ocp_voltage': self.trip_voltage, 'recover_ok': self.recover_ok,
                'scan_phase': self.phase, 'scan_steps': self.steps,
                'bracket': {'nontrip_current': self.lower, 'trip_current': self.upper},
                'voltage_diagnostics': list(self.diagnostics), 'confirmations': self.confirmations,
                'recovery_diagnostics': list(self.recovery_diagnostics),
                'search_hint': dict(self.hint_diagnostic),
                'timing_s': {key: round(value, 3) for key, value in self.timings.items()}}

    def search_hint(self):
        if self.phase != 'completed' or not self.recover_ok or self.confirmations < self.options.confirm_count:
            return None
        return SearchHint(hint_key(self.point, self.cfg), self.options, self.point.n,
                          self.baseline, self.lower, self.upper)

    def _probe_hint(self):
        hint = self.hint
        if hint is None:
            return False
        valid = (isinstance(hint, SearchHint) and hint.key == hint_key(self.point, self.cfg)
                 and hint.options == self.options
                 and all(finite_voltage(v) is not None for v in (hint.lower, hint.upper, hint.baseline))
                 and hint.baseline > 0 and self.start <= hint.lower < hint.upper <= self.maximum
                 and hint.upper - hint.lower <= self.options.fine_step + 1e-9
                 and abs(self.baseline - hint.baseline) <= max(.5, hint.baseline * .1))
        if not valid:
            self.hint_diagnostic = {'status': 'ineligible'}
            return False
        self.hint_diagnostic = {'status': 'checking', 'source_point': hint.source_point,
                                'suggested_lower': hint.lower, 'suggested_upper': hint.upper}
        # Still verify rated current before jumping near a previous knee.
        self.phase = 'hint_rated'
        batch = self._test(self.start, self.baseline)
        if batch['triggered']:
            self.upper, self.trip_voltage = self.start, batch['value']
            self.hint_diagnostic.update(status='fallback', reason='额定电流已触发，改用完整回退扫描')
            return True  # Same evidence the first normal coarse step supplies.
        self.phase = 'hint_lower'
        if hint.lower != self.start:
            batch = self._test(hint.lower, batch['value'])
        if not batch['triggered']:
            self.phase = 'hint_upper'
            probe = self._test(hint.upper, batch['value'])
            if probe['triggered']:
                self.lower, self.upper, self.trip_voltage = hint.lower, hint.upper, probe['value']
                self.hint_diagnostic['status'] = 'verified'
                return True
            reason = '参考上界未触发'
        else:
            reason = '参考下界已触发'
        # A stale hint is not a failed point and is never used as evidence.
        # Recover before starting the ordinary scan from its original current.
        self.hint_diagnostic.update(status='fallback', reason=reason)
        self.recover()
        self.lower = self.upper = self.trip_voltage = self.candidate = None
        return False

    def _batch(self, **kwargs):
        batch = voltage_batch(self.engine, self.options, **kwargs)
        self.diagnostics.append({'phase': self.phase, 'current': self.candidate, **batch})
        return batch

    def _grid(self, start, end, step):
        try:
            return current_grid(start, end, step, self.options.max_scan_steps - self.steps)
        except ValueError as exc:
            raise ScanFailure(str(exc), retryable=False) from exc

    def _test(self, current, previous=None):
        check_running(self.engine)
        if self.steps >= self.options.max_scan_steps:
            raise ScanFailure('扫描已达到%d步上限，未得到独立确认' % self.options.max_scan_steps, retryable=False)
        self.steps += 1
        self.candidate = current
        started = clock(self.engine).monotonic()
        # Never re-enable with a stale current from the previous trip.
        try:
            command(self.engine, self.engine.load.set_current, current)
            if not self.load_on:
                command(self.engine, self.engine.load.set_output, True)
                self.load_on = True
        finally:
            self.timings['probe_commands'] += clock(self.engine).monotonic() - started
        started = clock(self.engine).monotonic()
        try:
            batch = self._batch(threshold=self.threshold, hold_s=self.options.step_wait)
        finally:
            self.timings['probe_observation'] += clock(self.engine).monotonic() - started
        if (self.cfg.get('use_pd') and self.cfg.get('fast_charge_protocol', 'pd') == 'pd'
                and not batch['triggered']
                and detect_km003c_restart(batch['value'], previous, self.point.pd_v)):
            raise ScanFailure('输出电压异常跳变，可能发生协议变化或保护，原因未确认: 请求%sV，电压从%sV跳变到%sV' %
                              (self.point.pd_v, previous, batch['value']))
        return batch

    def recover(self):
        from .ocp_recovery import recover_output
        self.phase = 'recovery'
        self.recover_ok = False
        self.load_on = False
        started = clock(self.engine).monotonic()
        try:
            batch, detail = recover_output(self.engine, self.point, self.options, self.cfg, self.baseline)
            self.diagnostics.append({'phase': self.phase, 'current': self.candidate, **batch})
            self.recovery_diagnostics.append(detail)
            self.recover_ok = True
        finally:
            self.timings['recovery'] += clock(self.engine).monotonic() - started

    def run(self):
        started = clock(self.engine).monotonic()
        try:
            command(self.engine, self.engine.load.set_output, False, energize=False)
            command(self.engine, self.engine.load.set_current, 0, energize=False)
            batch = self._batch(minimum=1.0, target=self.point.pd_v,
                                hold_s=self.options.settle_time, max_spread=.3)
        finally:
            self.timings['baseline'] += clock(self.engine).monotonic() - started
        self.baseline = batch['value']
        self.threshold = compute_drop_threshold(self.baseline, self.options.threshold_pct)
        if not self._probe_hint():
            previous = self.baseline
            self.phase = 'coarse'
            for current in self._grid(self.start, self.maximum, self.options.coarse_step):
                batch = self._test(current, previous)
                if batch['triggered']:
                    self.upper, self.trip_voltage = current, batch['value']
                    break
                self.lower, previous = current, batch['value']
            else:
                self.candidate = self.trip_voltage = None
                reason = '到安全扫描上限%sA仍未触发过流保护' % self.maximum
                if self.maximum <= self.start:
                    reason += '；额定电流已达到仪器30A上限，没有继续上扫余量'
                raise ScanFailure(reason, retryable=False)
        self.recover()
        # If the very first rated-current step tripped, establish a measured
        # lower bracket instead of calling a guessed backoff current confirmed.
        if self.lower is None:
            for current in reversed(self._grid(0, self.upper, self.options.coarse_step)[:-1]):
                self.phase = 'backoff'
                batch = self._test(current, self.baseline)
                if not batch['triggered']:
                    self.lower = current
                    break
                self.upper, self.trip_voltage = current, batch['value']
                self.recover()
            if self.lower is None:
                raise ScanFailure('零电流仍掉电，无法建立未触发电流下界', retryable=False)
        self.phase = 'fine'
        # Re-read the known lower current after recovery to reject a latched DUT.
        batch = self._test(self.lower, self.baseline)
        if batch['triggered']:
            raise ScanFailure('恢复后已知未触发电流%sA仍掉电，精扫下界失效' % self.lower)
        grid = self._grid(self.lower, self.upper, self.options.fine_step)
        low, high = 0, len(grid) - 1
        # A depressed/foldback output is swept monotonically so an intermediate
        # voltage cannot be mistaken for a sudden protocol change. Healthy
        # output uses bounded index bisection, retaining measured endpoints.
        linear = batch['value'] < self.baseline * .9
        while high - low > 1:
            index = low + 1 if linear else (low + high + 1) // 2
            self.phase = 'fine'
            probe = self._test(grid[index], batch['value'])
            if probe['triggered']:
                high = index
                self.upper, self.trip_voltage = grid[index], probe['value']
                self.recover()
                self.phase = 'fine'
                batch = self._test(grid[low], self.baseline)
                if batch['triggered']:
                    raise ScanFailure('恢复后精扫下界失效，保护点不稳定')
            else:
                low, batch = index, probe
                self.lower = grid[index]
                linear = linear or batch['value'] < self.baseline * .9
        self.lower, self.upper = grid[low], grid[high]
        candidate = self.upper
        for _ in range(self.options.confirm_count):
            # The first confirmation can use the already recovered fine-scan
            # session; each confirmed trip still has an independent recovery.
            if self.confirmations:
                self.recover()
            self.phase = 'confirm_lower'
            batch = self._test(self.lower, self.baseline)
            if batch['triggered']:
                raise ScanFailure('独立确认时下界%sA掉电，保护点不可重复' % self.lower)
            self.phase = 'confirm_trip'
            batch = self._test(candidate, batch['value'])
            if not batch['triggered']:
                raise ScanFailure('独立确认时%sA未再次触发保护' % candidate)
            self.trip_voltage = batch['value']
            self.confirmations += 1
        self.recover()  # A confirmed point must leave a recovered DUT as well.
        self.candidate = candidate
        self.phase = 'completed'
        return self.fields()
