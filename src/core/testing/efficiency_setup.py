"""Efficiency instrument transitions, protection recovery and cancellable waits."""
import math
import time

from .commands import _TestStopped, _run_test_command
from .failures import clear_failure, failure_reason, remember_failure


def check_running(engine):
    if not getattr(engine, 'running', False):
        raise _TestStopped('效率测试已停止')


def wait_running(engine, seconds):
    deadline = time.monotonic() + max(0.0, float(seconds))
    while True:
        check_running(engine)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(0.1, remaining))


def read_protection_voltage(engine):
    try:
        check_running(engine)
        value = engine._read_vout_load()
        check_running(engine)
        if not isinstance(value, bool) and isinstance(value, (float, int)) and math.isfinite(value):
            return value
        remember_failure(engine, 'load_read', '负载保护检测返回无效电压: %r' % value)
    except _TestStopped:
        raise
    except Exception as error:
        remember_failure(engine, 'load_read', '效率保护检测读取负载电压失败: %s: %s' %
                         (type(error).__name__, error))
    return None


def is_protected(engine, target_v):
    try:
        threshold = float(target_v) * 0.5
    except (TypeError, ValueError):
        return False
    if not math.isfinite(threshold) or threshold <= 0:
        return False
    for attempt in range(2):
        value = engine._eff_read_vout_safe()
        if value is not None:
            if value < threshold:
                remember_failure(engine, 'eff_protected', 'Vout=%sV 低于保护阈值%sV' % (value, threshold))
                return True
            clear_failure(engine, 'eff_protected')
            return False
        if attempt == 0:
            # Legacy independent protection callers have no running flag.
            if hasattr(engine, 'running'):
                wait_running(engine, 0.2)
            else:
                time.sleep(0.2)
    remember_failure(engine, 'eff_protected', failure_reason(engine, 'load_read', '连续两次未读取到负载电压'))
    return True


def ramp_current(engine, target):
    try:
        current = float(target)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(current) or current < 0:
        return False
    steps = (current,) if current <= 1 else (current * 0.4, current * 0.7, current)
    for index, step in enumerate(steps):
        check_running(engine)
        _run_test_command(engine, engine.load.set_current, round(step, 3))
        if index + 1 < len(steps):
            wait_running(engine, 0.3)
    return True


class PointPreparationError(RuntimeError):
    """A known protocol/protection failure; later AC groups may still work."""

    def __init__(self, message, phase='setup', *, protected=False):
        super().__init__(message)
        self.phase = phase
        self.protected = protected


class EfficiencySetup:
    def __init__(self, engine, config):
        self.engine = engine
        self.config = config
        self.last_ac = None
        # Protocol/group caches may be cleared between phases while the DUT's
        # input capacitor still holds the energy of the last applied AC input.
        self.last_input_ac = None
        self.last_voltage = None
        self.blocked_groups = {}

    def connect_protocol_device(self):
        if self.config.get('use_pd'):
            check_running(self.engine)
            ok, reason = self.engine._ensure_pd_connected()
            check_running(self.engine)
            if not ok:
                raise RuntimeError('KM003C协议诱骗器连接失败: %s' % reason)

    def unload(self):
        # Both ACKs are required before an AC/PD change or recovery.
        _run_test_command(self.engine, self.engine.load.set_output, False, energize=False)
        _run_test_command(self.engine, self.engine.load.set_current, 0, energize=False)
        check_running(self.engine)

    def _enter_protocol(self, ac_changed):
        if not self.config.get('use_pd'):
            return
        protocol = self.config.get('fast_charge_protocol', 'pd') or 'pd'
        driver = self.engine.pd
        if protocol != 'pd' or getattr(driver, '_current_protocol', 'pd') != 'pd':
            # An AC change resets the DUT protocol. Invalidate only the software
            # identity so the driver's acknowledged protocol initialization runs.
            if ac_changed and protocol != 'pd' and getattr(driver, '_current_protocol', None) == protocol:
                driver._current_protocol = ''
            _run_test_command(self.engine, driver.set_protocol, protocol)
            check_running(self.engine)

    def prepare_group(self, point, *, force=False):
        engine = self.engine
        check_running(engine)
        if point.group_key in self.blocked_groups and not force:
            raise self.blocked_groups[point.group_key]
        ac_changed = force or self.last_ac != (point.ac_v, point.ac_f)
        voltage_changed = ac_changed or self.last_voltage != point.pd_v
        if not voltage_changed:
            return False
        self.unload()
        if ac_changed:
            _run_test_command(engine, engine.ac.set_vf, point.ac_v, point.ac_f)
            _run_test_command(engine, engine.ac.set_output, True)
            ok, _voltage, reason = engine._ac_voltage_gate(point.ac_v, point.ac_f)
            check_running(engine)
            if not ok:
                raise RuntimeError('%s AC输出验证失败: %s' % (point.context, reason))
            # A cold protocol controller may not expose VBUS until negotiation
            # activates PDM/attaches. Protocol points establish output only after
            # that operation, using the target-voltage gate below. Adapters still
            # require output before the load can be enabled.
            if not self.config.get('use_pd'):
                ok, voltage, elapsed = engine._wait_output_established(
                    timeout=10.0, target_v=None, tag='[效率AC切换] ')
                check_running(engine)
                if not ok:
                    raise RuntimeError('%s 输出建立超时(%.2fs)，最后电压=%rV' % (point.context, elapsed, voltage))
            self.last_ac = point.ac_v, point.ac_f
            self.last_input_ac = point.ac_v, point.ac_f
        if self.config.get('use_pd'):
            try:
                self._enter_protocol(ac_changed)
                from .efficiency_protocol import negotiate_voltage
                failed_gates = []
                for attempt in range(2):
                    if attempt:
                        engine._emit('status', '[建压重试] %s 首次回读=%rV，重新握手一次' %
                                     (point.context, failed_gates[-1][0]))
                        self.unload()
                        self._enter_protocol(True)
                    actual, reason = negotiate_voltage(
                        engine, point.pd_v, point.ac_v, point.ac_f,
                        force=bool(attempt) or ac_changed or force,
                        protocol=self.config.get('fast_charge_protocol', 'pd'),
                        required_current=max(point.current, point.rated_current))
                    check_running(engine)
                    if reason or not isinstance(actual, (int, float)) or not math.isfinite(actual) or actual <= 0:
                        # An explicit capability/transport refusal is not an ACK
                        # followed by a transient DUT voltage-establishment gap.
                        previous = ('；首次建压回读=%rV，等待%.2fs' % failed_gates[0]
                                    if failed_gates else '')
                        raise PointPreparationError('%s 协议协商失败: %s%s' %
                                                    (point.context, reason or '无有效实际电压', previous))
                    ok, voltage, elapsed = engine._wait_output_established(
                        timeout=15.0, target_v=point.pd_v, tag='[效率协议切换] ')
                    check_running(engine)
                    if ok:
                        break
                    failed_gates.append((voltage, elapsed))
                else:
                    details = '；'.join('第%d次等待%.2fs，回读=%rV' % (index, elapsed, voltage)
                                       for index, (voltage, elapsed) in enumerate(failed_gates, 1))
                    raise PointPreparationError('%s 电压建立超时，重新握手后仍未达到目标：%s' %
                                                (point.context, details))
            except _TestStopped:
                raise
            except Exception as error:
                known = error if isinstance(error, PointPreparationError) else PointPreparationError(
                    '%s 协议切换异常: %s: %s' % (point.context, type(error).__name__, error))
                self.blocked_groups[point.group_key] = known
                raise known
        self.last_voltage = point.pd_v
        self.blocked_groups.pop(point.group_key, None)
        return True

    def set_point_current(self, point):
        _run_test_command(self.engine, self.engine.load.set_current, point.current)
        _run_test_command(self.engine, self.engine.load.set_output, True)
        check_running(self.engine)

    def recover_protection(self, point):
        if not self.config.get('use_pd'):
            return
        engine = self.engine
        check_running(engine)
        if not engine._eff_is_protected(point.pd_v):
            return
        for attempt in range(2):
            check_running(engine)
            engine._emit('status', '[保护恢复] %s，尝试%d/2' % (point.context, attempt + 1))
            if not recover_pd(engine, point.pd_v, point.ac_v, point.ac_f, self.config,
                              required_current=max(point.current, point.rated_current)):
                check_running(engine)
                # Do not energize after a failed negotiation/zero/off ACK.
                continue
            _run_test_command(engine, engine.load.set_current, 0, energize=False)
            _run_test_command(engine, engine.load.set_output, True)
            ramp_current(engine, point.current)
            if not engine._eff_is_protected(point.pd_v):
                return
        error = PointPreparationError('%s 输出保护恢复2次仍失败: %s；%s' % (
            point.context, failure_reason(engine, 'eff_protected', '输出低于目标50%或读数无效'),
            failure_reason(engine, 'eff_recover', '输出未恢复')), 'protection', protected=True)
        # An overload at this current does not prove lower currents are unusable.
        # Leave the load unloaded and force a fresh voltage negotiation at the
        # next point. Only a failed protocol preparation blocks an entire group.
        self.unload()
        self.last_voltage = None
        raise error


def recover_pd(engine, voltage, ac_v, ac_f, config=None, *, required_current=None):
    clear_failure(engine, 'eff_recover')
    setup = EfficiencySetup(engine, config or {'use_pd': voltage is not None,
                                               'fast_charge_protocol': getattr(engine.pd, '_current_protocol', 'pd')})
    # Failed OFF/zero is a fatal transition. Do not reduce it to a retryable
    # negotiation failure that could permit later load ON at this AC group.
    setup.unload()
    try:
        wait_running(engine, 2.0)
        if voltage is None:
            return True
        setup._enter_protocol(True)
        from .efficiency_protocol import negotiate_voltage
        actual, reason = negotiate_voltage(engine, voltage, ac_v, ac_f, force=True,
                                           protocol=setup.config.get('fast_charge_protocol', 'pd'),
                                           required_current=required_current)
        check_running(engine)
        if reason or not isinstance(actual, (int, float)) or not math.isfinite(actual) or actual <= 0:
            raise RuntimeError('%s%sV重新协商失败: %s' % (
                setup.config.get('fast_charge_protocol', 'pd').upper(), voltage, reason or '无有效实际电压'))
        return True
    except _TestStopped:
        raise
    except Exception as error:
        remember_failure(engine, 'eff_recover', '%s: %s' % (type(error).__name__, error))
        return False
