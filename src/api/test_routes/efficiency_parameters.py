"""Efficiency request validation; no state changes before a complete plan exists."""
from copy import deepcopy
import math
from src.domain.pd_groups import parse_pd_groups


def number(value, label, low, high, *, integer=False):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError('%s必须为有效数值' % label) from error
    if isinstance(value, bool) or not math.isfinite(result) or not low <= result <= high:
        raise ValueError('%s必须为%.3g~%.3g之间的有限数值' % (label, low, high))
    if integer and not result.is_integer():
        raise ValueError('%s必须为整数' % label)
    return int(result) if integer else result


def flag(data, key, default):
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise ValueError('%s必须为布尔值' % key)
    return value


def currents(values, label):
    if not isinstance(values, list) or not 1 <= len(values) <= 100:
        raise ValueError('%s需要1~100个电流点' % label)
    return [number(value, label, 0, 30) for value in values]


def _rated_power(value, label):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError('%s必须为0（自定义）或正有限数值' % label) from error
    if isinstance(value, bool) or not math.isfinite(result) or result < 0:
        raise ValueError('%s必须为0（自定义）或正有限数值' % label)
    return result


def _fast_charge_form_snapshot(data, protocol):
    """Keep optional form metadata without regenerating the supplied test points."""
    snapshot = {}
    if 'pd_rated_power' in data:
        snapshot['pd_rated_power'] = _rated_power(data['pd_rated_power'], '当前协议额定功率')
    if 'protocol_rated_powers' in data:
        powers = data['protocol_rated_powers']
        if not isinstance(powers, dict) or any(key not in ('pd', 'qc') for key in powers):
            raise ValueError('协议额定功率必须为仅含pd、qc的映射')
        snapshot['protocol_rated_powers'] = {
            key: _rated_power(value, '%s额定功率' % key.upper()) for key, value in powers.items()}
        # UFCS has no power preset; its legacy field only carries the saved PD draft.
        if (protocol in powers and 'pd_rated_power' in snapshot
                and snapshot['pd_rated_power'] != snapshot['protocol_rated_powers'][protocol]):
            raise ValueError('当前协议额定功率与协议功率表不一致')
    if 'pd_pcts' in data:
        pcts = data['pd_pcts']
        expected = (0, .1, .25, .5, .75, 1)
        if not isinstance(pcts, list) or len(pcts) != len(expected):
            raise ValueError('负载比例需按0%、10%、25%、50%、75%、100%提供六项')
        normalized = []
        for index, (item, ratio) in enumerate(zip(pcts, expected), 1):
            if not isinstance(item, dict) or 'val' not in item or 'checked' not in item:
                raise ValueError('第%d项负载比例需要val和checked' % index)
            value = number(item['val'], '第%d项负载比例' % index, 0, 1)
            if value != ratio:
                raise ValueError('负载比例需按0%、10%、25%、50%、75%、100%排列')
            normalized.append({'val': value, 'checked': flag(item, 'checked', False)})
        snapshot['pd_pcts'] = normalized
    return snapshot


def _validate_zero_load_column(values, label):
    # Six columns have a defined 0/10/25/50/75/100% schema. Older compact
    # selected-current lists have no positional zero-load column to infer.
    if isinstance(values, list) and len(values) == 6:
        if number(values[0], label + '0%负载电流', 0, 30) != 0:
            raise ValueError('%s的0%%负载列必须为0A' % label)


def parse_efficiency_parameters(data):
    if not isinstance(data, dict) or not data:
        raise ValueError('缺少有效的效率测试参数对象')
    groups = data.get('vf_groups')
    if not isinstance(groups, list) or not 1 <= len(groups) <= 20:
        raise ValueError('至少需要一组有效的AC电压/频率，最多20组')
    vf = []
    for index, group in enumerate(groups, 1):
        if not isinstance(group, list) or len(group) not in (2, 3):
            raise ValueError('AC第%d组需要[电压,频率]或[组号,电压,频率]' % index)
        voltage = number(group[-2], 'AC第%d组电压' % index, 1, 300)
        frequency = number(group[-1], 'AC第%d组频率' % index, 45, 65)
        vf.append((index, voltage, frequency))
    config = {'vf_groups': vf, 'currents': currents(data.get('currents', [0.5, 1, 1.5, 2, 2.5]), '负载电流')}
    defaults = {'use_pd': False, 'use_integ': True, 'use_pm_integ': False,
                'use_thd_pf': True, 'fast_mode': False, 'use_warmup': False, 'check_trend': True}
    config.update({key: flag(data, key, default) for key, default in defaults.items()})
    timings = {
        'stability_interval': (1, 0.1, 60), 'stability_threshold': (0.05, 0.001, 5),
        'settle_delay': (1, 0, 30), 'window_size': (6, 3, 20),
        'convergence_threshold': (0.05, 0.001, 5), 'pin_pout_std': (0.08, 0.001, 5),
        'max_timeout': (30, 1, 600), 'integ_wait': (30, 1, 120), 'pm_integ_s': (10, 1, 120),
        'warmup_min_time': (600, 0, 86400), 'warmup_pd_voltage': (20, 1, 48),
    }
    for key, (default, low, high) in timings.items():
        config[key] = number(data.get(key, default), key, low, high, integer=key == 'window_size')
    if data.get('warmup_pd_current') is not None:
        config['warmup_pd_current'] = number(data['warmup_pd_current'], '暖机电流(A)', .001, 30)
    for key in ('full_load_current', 'ufcs_full_load'):
        if data.get(key) is not None:
            config[key] = number(data[key], key, 0.001, 30)
    if data.get('ufcs_voltage') is not None:
        config['ufcs_voltage'] = number(data['ufcs_voltage'], 'UFCS电压(mV)', 1000, 48000, integer=True)
    protocol = data.get('fast_charge_protocol', 'pd')
    if protocol not in ('pd', 'qc', 'ufcs'):
        raise ValueError('不支持的快充协议: %s' % protocol)
    config['fast_charge_protocol'] = protocol
    config.update(_fast_charge_form_snapshot(data, protocol))
    load_mode = data.get('load_mode', 'fixed')
    if load_mode not in ('fixed', 'sweep', 'pd_fixed', 'pd_sweep', 'custom'):
        raise ValueError('不支持的效率负载模式: %s' % load_mode)
    config['opt_load_mode'] = load_mode
    voltages = data.get('pd_v_list', [None])
    if not isinstance(voltages, list) or not 1 <= len(voltages) <= 30:
        raise ValueError('电压档位需要1~30项')
    voltage_min, voltage_max = (1, 48) if protocol == 'ufcs' else (3.6, 20) if protocol == 'qc' else (5, 48)
    config['pd_v_list'] = ([number(value, '快充电压', voltage_min, voltage_max) for value in voltages]
                           if config['use_pd'] else [None])
    config['pd_groups'] = (parse_pd_groups(data.get('pd_groups'), protocol, config['pd_v_list'])
                           if config['use_pd'] else None)
    mapped = data.get('pd_currents', {})
    if not isinstance(mapped, dict):
        raise ValueError('快充电流档必须为电压到电流点的映射')
    config['pd_currents'] = {}
    if config['use_pd']:
        for key, values in mapped.items():
            voltage = number(key, '快充电流表电压', voltage_min, voltage_max)
            config['pd_currents'][voltage] = currents(values, '快充%.3gV电流' % voltage)
    for key in ('pd_table', 'qc_table'):
        table = data.get(key, [])
        if not isinstance(table, list) or len(table) > 30 or any(not isinstance(row, dict) for row in table):
            raise ValueError('%s必须为最多30行的参数表' % key)
        # Both tables are submitted to preserve protocol drafts. Only the
        # active protocol's table can supply this run's rating or test points.
        active_table = config['use_pd'] and key == protocol + '_table'
        selected = set(config['pd_v_list'])
        if config['use_pd'] and config['use_warmup']:
            selected.add(config['warmup_pd_voltage'])
        for row in table if active_table else ():
            _validate_zero_load_column(row.get('currents'), key)
            voltage = row.get('v', row.get('voltage'))
            if voltage is not None:
                voltage = number(voltage, key + '电压', 1, 48)
            if voltage in selected and row.get('fullLoad') is not None:
                number(row['fullLoad'], key + '满载电流', 0.001, 30)
        config[key] = deepcopy(table)
    if config['use_pd'] and protocol == 'ufcs':
        _validate_zero_load_column(data.get('ufcs_currents'), 'UFCS电流表')
    current_groups = ([group['currents'] for group in config['pd_groups']] if config['pd_groups']
                      else [config['pd_currents'].get(voltage, config['currents'])
                            for voltage in config['pd_v_list']])
    raw_total = len(vf) * sum(len(values) for values in current_groups)
    # The planner assigns stable original identities before collapsing shared
    # PD no-load points, so keep its original expansion bound as well.
    if raw_total > 10000:
        raise ValueError('效率测点数量超限(最多10000，保证完整保留每个测点)')
    config['total'] = raw_total
    if config['use_pd'] and protocol == 'pd':
        zero_points_per_ac = sum(value == 0 for values in current_groups for value in values)
        if zero_points_per_ac:
            # Once CC is released, PD output profiles share the same AC-only
            # measurement. Duplicate AC slots also share it; frequency matters.
            config['total'] -= len(vf) * zero_points_per_ac
            config['total'] += len({(voltage, frequency) for _, voltage, frequency in vf})
    return config
