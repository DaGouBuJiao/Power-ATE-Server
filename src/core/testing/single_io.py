"""Synchronous, cancellable instrument ownership for single-test workflows."""
from contextlib import contextmanager
import threading
import time
from src.domain.ufcs_contract import select_ufcs_contract

from .commands import _TestStopped, _run_pd_negotiation, _run_test_command, _run_test_measure
from .single_plan import number


def clock(engine):
    return getattr(engine, '_single_clock', time)


def check_running(engine):
    cancelled = getattr(engine, '_cancel_event', None)
    if not getattr(engine, 'running', True) or (cancelled is not None and cancelled.is_set()):
        raise _TestStopped('测试已停止')
    deadline = getattr(engine, '_single_point_deadline', None)
    if deadline is not None and clock(engine).monotonic() >= deadline:
        raise TimeoutError('测试点采集超过硬时限')


def wait(engine, seconds):
    remaining = max(0.0, float(seconds))
    while remaining > 1e-9:
        check_running(engine)
        gap = min(0.1, remaining)
        clock(engine).sleep(gap)
        remaining -= gap
    check_running(engine)


def command(engine, method, *args, energize=True, **kwargs):
    if energize:
        check_running(engine)
    result = _run_test_command(engine, method, *args, energize=energize, **kwargs)
    if energize:
        check_running(engine)
    return result


def measure(engine, method, *args, **kwargs):
    check_running(engine)
    result = _run_test_measure(engine, method, *args, **kwargs)
    check_running(engine)
    return result


@contextmanager
def point_deadline(engine, seconds):
    seconds = number(seconds, '采集时限', 0, 3600, positive=True)
    previous = getattr(engine, '_single_point_deadline', None)
    deadline = clock(engine).monotonic() + seconds
    engine._single_point_deadline = min(deadline, previous) if previous is not None else deadline
    try:
        yield
    finally:
        engine._single_point_deadline = previous


@contextmanager
def owned_measurements(engine, timeout=15.0):
    lock = getattr(engine, '_measurement_cycle_lock', None)
    if lock is None:
        lock = engine._measurement_cycle_lock = threading.RLock()
    acquired = False
    started = time.monotonic()  # Lock acquisition waits on the real OS clock.
    paused = getattr(engine, '_meas_paused', False)
    try:
        engine._meas_paused = True
        while not acquired:
            check_running(engine)
            acquired = lock.acquire(timeout=0.1)
            if not acquired and time.monotonic() - started >= timeout:
                raise TimeoutError('后台测量未退出，无法获得独占测量批次')
        engine._measurement_epoch = getattr(engine, '_measurement_epoch', 0) + 1
        yield
    finally:
        # The lifecycle owner resumes background reads after output cleanup.
        engine._meas_paused = True if getattr(engine, '_task_active', False) else paused
        if acquired:
            lock.release()


class SupplySetup:
    def __init__(self, engine, cfg):
        self.engine, self.cfg, self.group_key = engine, cfg, None

    def connect_protocol(self):
        if not self.cfg.get('use_pd'):
            return
        ok, info = self.engine._ensure_pd_connected()
        check_running(self.engine)
        if not ok:
            raise RuntimeError('KM003C协议诱骗器连接失败: %s' % info)
        protocol = self.cfg.get('fast_charge_protocol', 'pd') or 'pd'
        command(self.engine, self.engine.pd.set_protocol, protocol)

    def prepare(self, point, *, force=False):
        if point.ac_v is None:
            return
        engine = self.engine
        if self.group_key == point.group_key and not force:
            return
        command(engine, engine.load.set_output, False, energize=False)
        command(engine, engine.load.set_current, 0, energize=False)
        ac_key = point.group_key[:3]
        previous_ac = self.group_key[:3] if self.group_key else None
        ac_restarted = force or ac_key != previous_ac
        if ac_restarted:
            command(engine, engine.ac.set_output, False, energize=False)
            command(engine, engine.ac.set_vf, point.ac_v, point.ac_f)
            wait(engine, 0.3)
            command(engine, engine.ac.set_output, point.ac_v > 0,
                    energize=point.ac_v > 0)
            if point.ac_v > 0:
                ok, _, info = engine._ac_voltage_gate(point.ac_v, point.ac_f, tag='[单项] ')
                check_running(engine)
                if not ok:
                    raise RuntimeError('AC输出回读验证失败: %s' % info)
        if point.pd_v is not None:
            protocol = self.cfg.get('fast_charge_protocol', 'pd') or 'pd'
            if ac_restarted and protocol != 'pd' and getattr(engine.pd, '_current_protocol', None) == protocol:
                # The DUT lost its protocol session when AC was switched off.
                # Match efficiency's re-entry boundary instead of trusting the
                # driver's still-cached same-protocol identity.
                engine.pd._current_protocol = ''
            self.negotiate(point)
        self.group_key = point.group_key

    def negotiate(self, point):
        return negotiate_voltage(self.engine, self.cfg, point)


def negotiate_voltage(engine, cfg, point):
    """Request an explicit protocol capability; never use PD's UFCS-invalid API."""
    if point.pd_v is None:
        return None
    check_running(engine)
    protocol = cfg.get('fast_charge_protocol', 'pd') or 'pd'
    if protocol != 'pd':
        command(engine, engine.pd.set_protocol, protocol)
    if protocol == 'ufcs':
        rows, error, total_power = measure(engine, engine.pd.get_ufcs_pdo)
        if error or not rows:
            raise RuntimeError('UFCS能力读取失败: %s' % (error or '无PDO'))
        requested = max(point.current, point.high_current or 0, point.rated_current or 0)
        try:
            contract = select_ufcs_contract(rows, point.pd_v, requested, total_power)
        except ValueError as error:
            raise RuntimeError(str(error)) from error
        actual_mv, error = command(engine, engine.pd.set_voltage_ufcs, *contract)
    elif protocol in ('pd', 'qc') and point.ac_v is None:
        # External supply / temperature-only PD has no AC to cycle or reconfigure.
        actual_mv, error = _run_pd_negotiation(engine, engine.pd.set_voltage,
                                              point.pd_v, force=True)
    elif protocol in ('pd', 'qc'):
        # This facade preserves the established SPR/EPR relay/power-cycle policy.
        actual_mv, error = engine._set_pd_voltage_with_em_switch(
            point.pd_v, point.ac_v, point.ac_f, force=True)
    else:
        raise ValueError('不支持的快充协议: %s' % protocol)
    check_running(engine)
    if error:
        raise RuntimeError('快充电压协商失败: %s' % error)
    actual_v = number(actual_mv, '快充协商回读', positive=True) / 1000
    if abs(actual_v - point.pd_v) > point.pd_v * 0.2 + 1e-9:
        raise RuntimeError('快充电压协商回读不匹配: 请求%sV 实际%sV' % (point.pd_v, actual_v))
    return actual_v


def outcome_fields(point, attempts, started, engine):
    from src.utils.record_time import record_time_fields
    fields = point.fields()
    fields.update({'attempt': len(attempts) + 1, 'retry': bool(attempts),
                   'attempt_errors': list(attempts),
                   'duration': round(clock(engine).monotonic() - started, 3),
                   **record_time_fields()})
    return fields
