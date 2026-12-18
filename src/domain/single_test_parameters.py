"""Pure, strict HTTP parameters for the four standalone measurement flows."""
import copy
import json

from .dynamic_load_timing import quantize_dynamic_timing
from .pd_groups import parse_pd_groups
from .test_parameter_values import (
    ac_groups, current_list, current_map, flag, number, protocol, voltage_list,
)


def _body(data, *, allow_empty=False):
    if not isinstance(data, dict) or (not data and not allow_empty):
        raise ValueError('测试参数必须为非空对象' if not allow_empty else '测试参数必须为对象')
    if any(not isinstance(key, str) or key.startswith('_') for key in data):
        raise ValueError('测试参数不能包含私有字段')
    return data


def _enum(data, key, default, choices):
    value = data.get(key, default)
    if value not in choices or not isinstance(value, str):
        raise ValueError('%s只能为%s' % (key, '/'.join(choices)))
    return value


def _num(data, key, default, low, high, *, integer=False):
    return number(data.get(key, default), key, low, high, integer=integer)


def _archive_form(data, config):
    """Archive a bounded form snapshot; native flows never interpret this field."""
    if 'form_state' not in data:
        return config
    form = data['form_state']
    if not isinstance(form, dict):
        raise ValueError('form_state必须为对象')

    def validate(value, depth=0):
        if depth > 8:
            raise ValueError('form_state层数超出限制')
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str) or key.startswith('_'):
                    raise ValueError('form_state含非法字段')
                validate(item, depth + 1)
        elif isinstance(value, list):
            for item in value:
                validate(item, depth + 1)
        elif value is not None and not isinstance(value, (str, bool, int, float)):
            raise ValueError('form_state必须为JSON数据')

    validate(form)
    try:
        encoded = json.dumps(form, ensure_ascii=False, allow_nan=False)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError('form_state含非法数值') from error
    if len(encoded.encode('utf-8')) > 65536:
        raise ValueError('form_state超出64KiB限制')
    config['form_state'] = copy.deepcopy(form)
    return config


def _power(data, *, allow_temperature_only=False):
    use_pd = flag(data, 'use_pd', False)
    fc = protocol(data, use_pd)
    raw_groups = data.get('vf_groups', [])
    groups = [] if allow_temperature_only and raw_groups == [] else ac_groups(raw_groups)
    pd_groups = parse_pd_groups(data.get('pd_groups'), fc, data.get('pd_v_list'), kind='efficiency') if use_pd else None
    voltages = [row['v'] for row in pd_groups] if pd_groups else voltage_list(data.get('pd_v_list', []), use_pd, fc)
    return {'vf_groups': groups, 'use_pd': use_pd, 'pd_v_list': voltages,
            'fast_charge_protocol': fc, 'pd_groups': pd_groups}


def _scope(data, *, ripple=False):
    if 'scope_channel' in data and number(data['scope_channel'], 'scope_channel', 1, 4, integer=True) != 3:
        raise ValueError('本测试接线固定为示波器CH3')
    timebase = data.get('scope_timebase', None if ripple else 0.01)
    config = {
        'scope_channel': 3,
        'scope_scale': _num(data, 'scope_scale', 0.01 if ripple else 0.5, 0.0005, 10),
        'scope_coupling': _enum(data, 'scope_coupling', 'AC' if ripple else 'DC', ('AC', 'DC') if ripple else ('DC',)),
        'scope_bandwidth': _enum(data, 'scope_bandwidth', '20M', ('20M', '200M', 'FULL')),
        'scope_timebase': None if timebase is None and ripple else number(timebase, 'scope_timebase', 1e-9, 100),
        'scope_trigger': _enum(data, 'scope_trigger', 'AUTO' if ripple else 'SINGLE',
                               ('AUTO', 'NORM', 'SINGLE')),
        'scope_auto_scale': flag(data, 'scope_auto_scale', True),
        'settle_time': _num(data, 'settle_time', 2 if ripple else 0.5, 0, 30),
        'screenshot': flag(data, 'screenshot', True),
        'sample_interval_s': _num(data, 'sample_interval_s', 0.2, 0.05, 2),
        'measurement_timeout_s': _num(data, 'measurement_timeout_s', 12, 2, 60),
        'sample_count': 1,
        'max_retries': _num(data, 'max_retries', 3, 1, 5, integer=True),
    }
    # Validate archived client fields, but do not restore repeated acquisitions.
    _num(data, 'sample_count', 1, 1, 25, integer=True)
    return config


def _point_cap(config, count):
    if count > 10000:
        raise ValueError('单轮测试超过10000个测量点')
    return config


def _legacy_wave_groups(data):
    # Old wave clients sent an empty group array alongside explicit points.
    if data.get('pd_groups') == [] and data.get('use_pd') is True:
        if not data.get('pd_v_list') or not isinstance(data.get('test_currents'), dict) or not data['test_currents']:
            raise ValueError('空电压组需要明确的电压和电流测点')
        data = {**data, 'pd_groups': None}
    return data


def parse_ripple_parameters(data):
    data = _body(data)
    data = _legacy_wave_groups(data)
    config = {**_power(data), **_scope(data, ripple=True)}
    fallback = data.get('currents', [0.5, 1, 2, 3])
    config['test_currents'] = ({row['v']: row['currents'] for row in config['pd_groups']} if config['pd_groups']
                               else current_map(data.get('test_currents'), config['pd_v_list'], default=fallback))
    count = len(config['vf_groups']) * (sum(len(row['currents']) for row in config['pd_groups']) if config['pd_groups']
                                        else sum(map(len, config['test_currents'].values())))
    return _archive_form(data, _point_cap(config, count))


def parse_dynamic_parameters(data):
    data = _body(data)
    if data.get('slew_a_per_us') is not None:
        raise ValueError('当前驱动未实现并验证动态电流斜率设置，请使用自动斜率')
    data = _legacy_wave_groups(data)
    config = {**_power(data), **_scope(data)}
    if config['pd_groups']:
        config['pd_groups'] = parse_pd_groups(data['pd_groups'], config['fast_charge_protocol'], data.get('pd_v_list'), kind='dynamic')
    config['test_currents'] = ({row['v']: tuple(row['currents']) for row in config['pd_groups']} if config['pd_groups']
                               else current_map(data.get('test_currents'), config['pd_v_list'], pair=True))
    if any(low >= high for low, high in config['test_currents'].values()):
        raise ValueError('动态高电流必须大于低电流')
    config.update({
        'freq_hz': _num(data, 'freq_hz', 100, 0.1, 1000),
        'duty_pct': _num(data, 'duty_pct', 50, 0.1, 99.9),
        'slew_a_per_us': None,
        'cycles': 1,
    })
    _num(data, 'cycles', 1, 1, 100, integer=True)
    config.update(quantize_dynamic_timing(config['freq_hz'], config['duty_pct']))
    count = len(config['vf_groups']) * len(config['pd_v_list']) * config['cycles']
    return _archive_form(data, _point_cap(config, count))


def parse_ocp_parameters(data):
    data = _body(data)
    params = dict(data)
    use_pd = flag(data, 'use_pd', False)
    mode = _enum(data, 'test_mode', 'pd' if use_pd else 'adapter', ('adapter', 'pd'))
    if 'use_pd' in data and use_pd != (mode == 'pd'):
        raise ValueError('test_mode与use_pd不一致')
    params['use_pd'] = mode == 'pd'
    config = _power(params)
    config['test_mode'] = mode
    threshold_default = 80 if config['use_pd'] and config['fast_charge_protocol'] in ('qc', 'ufcs') else 20
    config.update({
        'measurement_timeout_s': _num(data, 'measurement_timeout_s', 12, 2, 60),
        'sample_interval_s': _num(data, 'sample_interval_s', 0.2, 0.05, 2),
        'max_retries': _num(data, 'max_retries', 3, 1, 5, integer=True),
    })
    for key, default, low, high in (
        ('coarse_step', 0.1, 0.001, 5), ('fine_step', 0.01, 0.001, 1),
        ('ocp_threshold_pct', threshold_default, 1, 99), ('step_wait', 1, 0.05, 10),
        ('recover_timeout', 15, 1, 120), ('settle_time', 2, 0, 30),
    ):
        config[key] = _num(data, key, default, low, high)
    if config['fine_step'] > config['coarse_step']:
        raise ValueError('精扫步长不能大于粗扫步长')
    for key, default, low, high in (
        ('voltage_samples', 3, 1, 7), ('confirm_count', 2, 1, 5), ('max_scan_steps', 500, 10, 5000),
    ):
        config[key] = _num(data, key, default, low, high, integer=True)
    if (config['voltage_samples'] - 1) * config['sample_interval_s'] >= config['measurement_timeout_s']:
        raise ValueError('电压读数时限不足以完成要求的独立样本间隔')
    if config['use_pd']:
        raw_map = data.get('rated_map')
        if config['pd_groups']:
            config['rated_map'] = {row['v']: row['full_load'] for row in config['pd_groups']}
            raw_map = None
        else:
            if not isinstance(raw_map, dict):
                raise ValueError('rated_map必须为对象')
            rated = {}
            for raw_voltage, raw_current in raw_map.items():
                voltage = number(raw_voltage, '额定电压键', 3, 48)
                if voltage in rated:
                    raise ValueError('额定电流含重复电压键')
                rated[voltage] = number(raw_current, '额定电流', 0.001, 30)
            if any(voltage not in rated for voltage in config['pd_v_list']):
                raise ValueError('选中电压档缺少额定电流')
            config['rated_map'] = {voltage: rated[voltage] for voltage in config['pd_v_list']}
    else:
        config['rated_current'] = _num(data, 'rated_current', 0, 0.001, 30)
    count = len(config['vf_groups']) * len(config['pd_v_list'])
    return _archive_form(data, _point_cap(config, count))


def parse_aging_parameters(data):
    data = _body(data, allow_empty=True)
    config = _power(data, allow_temperature_only=True)
    if config['use_pd'] and not config['vf_groups']:
        raise ValueError('协议老化测试必须选择AC工况；只测温度请关闭协议诱骗')
    raw_names = data.get('channel_names', [])
    if not isinstance(raw_names, list) or len(raw_names) > 8:
        raise ValueError('channel_names需为最多8项数组')
    names = []
    for index in range(8):
        name = raw_names[index] if index < len(raw_names) else ''
        if name is None:
            name = ''
        if not isinstance(name, str) or len(name) > 80:
            raise ValueError('温度通道名称需为80字以内文本')
        names.append(name.strip() or 'CH%d' % (index + 1))
    enabled = data.get('channel_enabled', [True] * 8)
    if not isinstance(enabled, list) or len(enabled) != 8 or any(type(value) is not bool for value in enabled):
        raise ValueError('channel_enabled需为8项布尔数组')
    if not any(enabled):
        raise ValueError('请至少启用一个温度通道')
    port = data.get('port') or None
    if port is not None and (not isinstance(port, str) or len(port) > 256 or '\x00' in port):
        raise ValueError('温度仪端口格式无效')
    config.update({'channel_names': names, 'channel_enabled': list(enabled), 'port': port})
    for key, default, low, high, integer in (
        ('duration_sec', 7200, 60, 86400, True), ('interval_sec', 1, 0.2, 60, False),
        ('measurement_timeout_s', 12, 2, 60, False), ('sample_interval_s', 0.2, 0.05, 2, False),
        ('max_retries', 3, 1, 5, True),
        ('baud', 2400, 1200, 115200, True), ('load_watchdog_n', 60, 0, 3600, True),
        ('load_verify_timeout', 10, 1, 60, False), ('load_tolerance_pct', 10, 1, 30, False),
        ('missing_sample_limit', 5, 1, 60, True),
    ):
        config[key] = _num(data, key, default, low, high, integer=integer)
    if config['sample_interval_s'] >= config['load_verify_timeout']:
        raise ValueError('负载验证时限不足以完成两次独立读数')
    # Explicitly disabled or inactive modes do not interpret archived hidden fields.
    legacy_seconds = _num(data, 'cool_sec', 0, 0, 86400) if 'cool_enabled' not in data else 0
    config['cool_enabled'] = flag(data, 'cool_enabled', legacy_seconds > 0)
    if config['cool_enabled']:
        config['cool_mode'] = _enum(data, 'cool_mode', 'simple', ('simple', 'strict'))
    else:
        config['cool_mode'] = data.get('cool_mode') if data.get('cool_mode') in ('simple', 'strict') else 'simple'
    config.update({'cool_sec': 900.0 if config['cool_enabled'] else 0.0,
                   'cool_temp_c': 35.0, 'cool_hold_sec': 600.0,
                   'cool_max_sec': 3600.0})
    if config['cool_enabled'] and config['cool_mode'] == 'simple':
        # Zero was the historical off sentinel; enabling selects the built-in wait.
        config['cool_sec'] = _num(data, 'cool_sec', 900, 0, 86400) or 900.0
    elif config['cool_enabled']:
        for key, default, low, high in (('cool_temp_c', 35, -50, 150),
                                       ('cool_hold_sec', 600, 0, 3600),
                                       ('cool_max_sec', 3600, 1, 86400)):
            config[key] = _num(data, key, default, low, high)
    if config['use_pd']:
        config['pd_currents'] = ({row['v']: row['currents'] for row in config['pd_groups']} if config['pd_groups']
                                 else current_map(data.get('pd_currents'), config['pd_v_list']))
        config['currents'] = []
        points = sum(len(row['currents']) for row in config['pd_groups']) if config['pd_groups'] else sum(map(len, config['pd_currents'].values()))
    else:
        raw_currents = data.get('currents', [])
        config['currents'] = [] if raw_currents == [] else current_list(raw_currents)
        config['pd_currents'] = {}
        config['pd_v_list'] = []
        points = max(1, len(config['currents']))
    count = max(1, len(config['vf_groups'])) * points
    return _archive_form(data, _point_cap(config, count))
