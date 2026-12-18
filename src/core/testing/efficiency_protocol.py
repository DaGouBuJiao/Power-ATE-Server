"""Efficiency PD/QC/UFCS negotiation and acknowledged SPR/EPR power cycling."""
import math
from src.domain.ufcs_contract import select_ufcs_contract

from .commands import _run_pd_negotiation, _run_test_command, _run_test_measure
from .efficiency_setup import check_running, wait_running


def _valid_voltage(value, reason):
    return not reason and not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) and value > 0


def power_cycle(engine, ac_v, ac_f):
    _run_test_command(engine, engine.load.set_output, False, energize=False)
    _run_test_command(engine, engine.load.set_current, 0, energize=False)
    _run_test_command(engine, engine.ac.set_output, False, energize=False)
    wait_running(engine, 2.0)
    _run_test_command(engine, engine.ac.set_vf, ac_v, ac_f)
    _run_test_command(engine, engine.ac.set_output, True)
    wait_running(engine, 6.0)
    driver = getattr(engine.pd, '_drv', None)
    if driver is not None:
        driver.pdm_opened = False
    ok, _value, reason = engine._ac_voltage_gate(ac_v, ac_f, tag='[效率协议AC循环] ')
    check_running(engine)
    if not ok:
        raise RuntimeError('协议AC循环回读失败: %s' % reason)


def _ufcs_request(engine, voltage, current):
    rows, reason, total_power = _run_test_measure(engine, engine.pd.get_ufcs_pdo)
    check_running(engine)
    if reason or not rows:
        return 0, 'UFCS能力读取失败: %s' % (reason or '无PDO')
    try:
        contract = select_ufcs_contract(rows, voltage, current, total_power)
    except ValueError as error:
        return 0, str(error)
    return _run_pd_negotiation(engine, engine.pd.set_voltage_ufcs, *contract)


def negotiate_voltage(engine, voltage, ac_v, ac_f, *, force=False, protocol='pd', required_current=None):
    check_running(engine)
    def request(force_request=force):
        options = {'force': force_request}
        if protocol == 'pd' and required_current is not None:
            options['required_current'] = required_current
        value, reason = _run_pd_negotiation(engine, engine.pd.set_voltage, voltage, **options)
        check_running(engine)
        return value, reason

    if protocol != 'pd':
        if protocol == 'ufcs':
            result = _ufcs_request(engine, voltage, required_current)
        elif protocol == 'qc':
            result = request()
        else:
            return 0, '不支持的效率协议: %s' % protocol
        check_running(engine)
        return result
    previous_em = getattr(engine.pd, '_last_em', 0)
    if previous_em == 1 and voltage > 20:
        for attempt in range(3):
            engine._emit('status', '[em切换] SPR→EPR %sV，AC循环%d/3' % (voltage, attempt + 1))
            power_cycle(engine, ac_v, ac_f)
            value, reason = request(True)
            if _valid_voltage(value, reason):
                return value, None
        return value, reason or 'SPR→EPR三次AC循环后无有效电压'
    value, reason = request()
    if _valid_voltage(value, reason) or previous_em != 0:
        return value, reason
    engine._emit('status', '[首次协商] PD%sV失败，等待2s再试: %s' % (voltage, reason))
    wait_running(engine, 2.0)
    value, reason = request(True)
    if _valid_voltage(value, reason):
        return value, None
    engine._emit('status', '[首次协商] PD%sV仍失败，执行AC循环: %s' % (voltage, reason))
    power_cycle(engine, ac_v, ac_f)
    value, reason = request(True)
    return value, reason
