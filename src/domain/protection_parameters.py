"""Strict standalone protection parameters, independent of hardware and HTTP."""
from .single_test_parameters import _body, _archive_form
from .test_parameter_values import flag, number, voltage_list


def _rated(data):
    _body(data)
    protocol = data.get('protocol', 'adapter')
    if not isinstance(protocol, str) or protocol not in ('adapter', 'pd', 'qc', 'ufcs'):
        raise ValueError('protocol只能为adapter/pd/qc/ufcs')
    automatic = flag(data, 'auto_rated', not any(key in data for key in ('rated_voltage', 'rated_current')))
    common = {'protocol': protocol, 'use_pd': protocol != 'adapter', 'auto_rated': automatic,
              'fast_charge_protocol': protocol if protocol != 'adapter' else 'pd'}
    auto_voltage = flag(data, 'auto_voltage', protocol == 'adapter' and 'rated_voltage' not in data)
    if auto_voltage:
        if protocol != 'adapter':
            raise ValueError('自动实测输出电压仅用于适配器模式')
        current = number(data.get('rated_current'), '额定输出电流', .001, 30)
        return {**common, 'auto_rated': False, 'auto_voltage': True,
                'rated_voltage': None, 'rated_current': current,
                'rated_power_w': None, 'pd_v_list': [None]}
    if automatic:
        if protocol not in ('pd', 'ufcs'):
            raise ValueError('适配器和QC需填写额定输出电压、电流')
        return {**common, 'rated_voltage': None, 'rated_current': None,
                'rated_power_w': None, 'pd_v_list': []}
    voltage = number(data.get('rated_voltage'), '额定输出电压', .1, 500)
    current = number(data.get('rated_current'), '额定输出电流', .001, 30)
    if protocol != 'adapter':
        voltage_list([voltage], True, protocol)
    power = voltage * current
    return {**common,
            'rated_voltage': voltage, 'rated_current': current, 'rated_power_w': power,
            'pd_v_list': [voltage] if protocol != 'adapter' else [None]}


def parse_short_power_parameters(data):
    config = _rated(data)
    if number(data.get('integration_seconds', 60), '积分时间', 60, 60) != 60:
        raise ValueError('输出短路固定积分60秒')
    points = data.get('ac_points', [{'voltage': 90, 'frequency': 60},
                                  {'voltage': 264, 'frequency': 50}])
    if not isinstance(points, list) or not 1 <= len(points) <= 12:
        raise ValueError('AC工况必须为1~12项数组')
    groups = []
    for index, point in enumerate(points, 1):
        if not isinstance(point, dict):
            raise ValueError('AC第%d项必须为对象' % index)
        groups.append((number(point.get('voltage'), 'AC电压', 1, 300),
                       number(point.get('frequency'), 'AC频率', 45, 65)))
    config.update(vf_groups=groups, integration_seconds=60, total=2 * len(groups))
    return _archive_form(data, config)


def parse_brown_parameters(data):
    config = _rated(data)
    frequency = number(data.get('frequency', 50), '输入频率', 45, 65)
    maximum = number(data.get('max_voltage', 90), '扫描上限', 5, 300)
    step = number(data.get('step_voltage', 1), '精扫步进', .1, 5)
    if maximum / step > 1000:
        raise ValueError('扫描上限与步进最多允许1000步')
    in_limit = number(data.get('brown_in_limit', 85), 'Brown-in上限', 1, maximum)
    out_limit = number(data.get('brown_out_limit', 75), 'Brown-out上限', 1, maximum)
    # One fixed model for every DUT, as requested. No PF classification or client
    # override can silently select a different stored-energy calculation.
    config.update(frequency=frequency, max_voltage=maximum, step_voltage=step,
                  coarse_step_voltage=max(step, 5), brown_in_limit=in_limit,
                  brown_out_limit=out_limit, bus_voltage_v=400,
                  capacitance_uf=config['rated_power_w'], load_ratio=.5,
                  vf_groups=[(maximum, frequency)], total=3)
    return _archive_form(data, config)
