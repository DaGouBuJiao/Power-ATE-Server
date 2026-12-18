"""Discharge stored input energy before a lower-AC no-load window."""
from dataclasses import replace
import time

from .commands import _TestStopped, _run_test_command, _run_test_measure
from .efficiency_plan import finite_number
from .efficiency_setup import check_running, wait_running


HALF_LOAD_SECONDS = 2.0
HALF_LOAD_RATIO = 0.5


class NoLoadConditioningError(RuntimeError):
    """A failed pulse/cleanup must not be followed by no-load acquisition."""


def _maximum_output(config, point):
    if not config.get('use_pd'):
        rated = finite_number(config.get('full_load_current', point.rated_current),
                              '空载预处理额定电流', positive=True)
        return None, rated
    protocol = config.get('fast_charge_protocol', 'pd') or 'pd'
    groups = config.get('pd_groups') or []
    if protocol == 'ufcs':
        # UFCS has independent output settings; dormant QC rows cannot define
        # its discharge pulse, even if the user previously visited QC mode.
        table = [{'v': row['v'], 'fullLoad': row['full_load']} for row in groups]
        if not table:
            voltage = config.get('ufcs_voltage')
            voltage = finite_number(voltage, 'UFCS额定电压(mV)', positive=True) / 1000 if voltage is not None else point.pd_v
            table = [{'v': voltage, 'fullLoad': config.get('ufcs_full_load', point.rated_current)}]
    else:
        table = list(config.get('qc_table' if protocol == 'qc' else 'pd_table', []))
        table.extend({'v': row['v'], 'fullLoad': row['full_load']} for row in groups)
    profiles = []
    for row in table:
        voltage = finite_number(row.get('v', row.get('voltage')), '空载预处理额定电压', positive=True)
        current = finite_number(row.get('fullLoad', 0), '空载预处理额定电流')
        if current > 0:
            profiles.append((voltage, current))
    if not profiles:
        raise NoLoadConditioningError('最大额定输出档缺少有效电压/满载电流，不能执行降压预处理')
    return max(profiles, key=lambda pair: (pair[0] * pair[1], pair[0]))


def prepare_no_load_input(engine, config, point, setup):
    """Called with acquisition ownership, before CC release or output detachment."""
    previous = (setup.last_ac or getattr(setup, 'last_input_ac', None)
                or getattr(setup, 'no_load_last_ac', None))
    dropping = previous is not None and float(previous[0]) > point.ac_v
    evidence = {'from_ac_v': None if previous is None else previous[0], 'to_ac_v': point.ac_v,
                'load_ratio': HALF_LOAD_RATIO, 'requested_duration_s': HALF_LOAD_SECONDS,
                'status': 'not_required' if previous is not None else 'previous_input_unknown'}
    if not dropping:
        _run_test_command(engine, engine.ac.set_vf, point.ac_v, point.ac_f)
        _run_test_command(engine, engine.ac.set_output, True)
        ok, _, reason = engine._ac_voltage_gate(point.ac_v, point.ac_f, tag='[空载] ')
        if not ok:
            raise NoLoadConditioningError('空载AC输入未达到设定值: %s' % reason)
        setup.no_load_last_ac = point.ac_v, point.ac_f
        setup.last_input_ac = point.ac_v, point.ac_f
        return evidence
    voltage, rated = _maximum_output(config, point)
    pulse = replace(point, pd_v=voltage, current=rated * HALF_LOAD_RATIO, rated_current=rated)
    evidence.update(status='pending', voltage_v=voltage, rated_current_a=rated,
                    current_a=pulse.current)
    engine._emit('status', '[空载降压预处理] AC%.0f→%.0fV，最大额定功率档50%%负载运行2秒' % (
        previous[0], point.ac_v))
    try:
        setup.prepare_group(pulse, force=True)
        setup.set_point_current(pulse)
        setup.recover_protection(pulse)
        started = time.monotonic()
        wait_running(engine, HALF_LOAD_SECONDS)
        check_running(engine)
        evidence.update(status='completed', duration_s=round(time.monotonic() - started, 4))
    except _TestStopped:
        raise
    except Exception as error:
        raise NoLoadConditioningError('空载降压预处理失败: %s' % error) from error
    finally:
        failures = []
        for method, args in ((engine.load.set_output, (False,)), (engine.load.set_current, (0,))):
            try:
                _run_test_command(engine, method, *args, energize=False)
            except Exception as error:
                failures.append('%s: %s' % (method.__name__, error))
        setup.last_ac = setup.last_voltage = None
        if failures:
            raise NoLoadConditioningError('空载预处理收尾未确认: ' + '；'.join(failures))
    setup.no_load_last_ac = point.ac_v, point.ac_f
    setup.last_input_ac = point.ac_v, point.ac_f
    return evidence


def _five_volt_pulse_rating(engine, config, point):
    """Fresh protocol declarations; QC has no PDO and uses explicit ratings."""
    from .protection_rating import _choose, _positive
    protocol = config.get('fast_charge_protocol') or 'pd'
    if protocol == 'qc':
        table = config.get('qc_table', [])
        profiles = []
        for row in table:
            if not isinstance(row, dict):
                raise NoLoadConditioningError('QC额定档格式无效')
            try:
                voltage = finite_number(row.get('v'), 'QC额定电压', positive=True)
                current = finite_number(row.get('fullLoad'), 'QC额定电流', positive=True)
            except ValueError:
                if row.get('checked') is True:
                    raise NoLoadConditioningError('已选择QC档的额定电压或电流无效') from None
                continue
            profiles.append((voltage, current))
        five = [current for voltage, current in profiles if voltage == 5]
        if not five:
            raise NoLoadConditioningError('QC缺少明确的5V档额定电流')
        return max(v * current for v, current in profiles), max(five), 'configured_qc_table'
    if protocol not in ('pd', 'ufcs'):
        raise NoLoadConditioningError('空载5V预处理不支持当前协议')
    _run_test_command(engine, engine.pd.prepare_cc_for_startup, protocol)
    _run_test_command(engine, engine.pd.set_protocol, protocol)
    method = engine.pd.read_pd_capabilities if protocol == 'pd' else engine.pd.get_ufcs_pdo
    rows, error, total = _run_test_measure(engine, method)
    check_running(engine)
    if error:
        raise NoLoadConditioningError('空载预处理未能读取真实协议能力')
    power, _, _, _ = _choose(rows, total, protocol)
    if protocol == 'pd':
        for row in rows:
            if row.get('type') == 'PPS' and all(_positive(row.get(key)) for key in ('vmin', 'vmax', 'imax')) and row['vmin'] <= row['vmax']:
                power = max(power, min(row['vmax'] * row['imax'], total) if total else row['vmax'] * row['imax'])
    limits = []
    for row in rows:
        if protocol == 'pd':
            low, high, current = row.get('vmin'), row.get('vmax'), row.get('imax')
            eligible = row.get('type') in ('Fixed', 'EPR') and low == high == 5
        else:
            low = row.get('voltage_min', row.get('voltage'))
            high = row.get('voltage_max', row.get('voltage'))
            current = row.get('current')
            eligible = _positive(low) and _positive(high) and low <= 5 <= high
        if eligible and _positive(current):
            limits.append(min(current, total / 5) if total else current)
    if not limits:
        raise NoLoadConditioningError('真实协议能力未声明可用5V输出及电流')
    return power, max(limits), 'fresh_device_capabilities'


def prepare_efficiency_no_load_input(engine, config, point, setup):
    """Every ordinary-efficiency zero point gets a 5% rated-load energy pulse.

    The standard-energy policy above is deliberately independent.
    """
    from .brown import discharge_wait_seconds
    voltage, rated = (5, point.rated_current) if config.get('use_pd') else _maximum_output(config, point)
    pulse = replace(point, pd_v=voltage, current=rated * .05, rated_current=rated)
    evidence = {'status': 'pending', 'load_ratio': .05, 'to_ac_v': point.ac_v, 'to_ac_f': point.ac_f,
                'rated_current_a': rated, 'current_a': pulse.current,
                'bus_voltage_v': 400, 'policy': 'efficiency_every_zero_5percent'}
    try:
        if config.get('use_pd'):
            setup.unload()
            _run_test_command(engine, engine.ac.set_vf, point.ac_v, point.ac_f)
            _run_test_command(engine, engine.ac.set_output, True)
            ok, _, reason = engine._ac_voltage_gate(point.ac_v, point.ac_f, tag='[空载5%预处理] ')
            check_running(engine)
            if not ok:
                raise NoLoadConditioningError('空载AC输入未达到设定值: %s' % reason)
            power, current_limit, source = _five_volt_pulse_rating(engine, config, point)
            voltage = 5
            pulse_current = min(.05 * power / 5, current_limit)
            rated = current_limit
            pulse = replace(point, pd_v=5, current=pulse_current, rated_current=current_limit)
            evidence.update(rated_current_a=current_limit, current_a=pulse_current, rated_power_source=source)
        setup.prepare_group(pulse, force=True)
        check_running(engine)
        if voltage is None:
            voltage = engine._read_vout_load()
            check_running(engine)
            voltage = finite_number(voltage, '适配器新鲜输出电压', positive=True)
            evidence['rated_power_source'] = 'fresh_load_voltage_times_configured_rated_current'
        if not config.get('use_pd'):
            power = voltage * rated
        actual_ratio = voltage * pulse.current / power
        seconds = discharge_wait_seconds(power, point.ac_v) * (.5 / actual_ratio)
        evidence['load_ratio'] = actual_ratio
        evidence.update(voltage_v=voltage, rated_power_w=power, capacitance_uf=power,
                        requested_duration_s=seconds)
        engine._emit('status', '[空载预处理] AC%gV/%gHz，实际%.3g%%额定功率载%gA（目标最多5%%），按400V/C=PμF能量模型运行%.4fs' %
                     (point.ac_v, point.ac_f, actual_ratio * 100, pulse.current, seconds))
        setup.set_point_current(pulse)
        setup.recover_protection(pulse)
        started = time.monotonic()
        wait_running(engine, seconds)
        check_running(engine)
        evidence.update(status='completed', duration_s=round(time.monotonic() - started, 6))
    except _TestStopped:
        raise
    except Exception as error:
        raise NoLoadConditioningError('空载5%%载预处理失败: %s' % error) from error
    finally:
        failures = []
        for method, args in ((engine.load.set_output, (False,)), (engine.load.set_current, (0,))):
            try:
                ack = _run_test_command(engine, method, *args, energize=False)
                if ack is None:
                    raise RuntimeError('未返回明确命令确认')
            except Exception as error:
                failures.append('%s: %s' % (method.__name__, error))
        if failures:
            raise NoLoadConditioningError('空载5%载预处理收尾未确认: ' + '；'.join(failures))
    setup.no_load_last_ac = point.ac_v, point.ac_f
    setup.last_input_ac = point.ac_v, point.ac_f
    return evidence
