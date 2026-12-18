"""Strict, pure parameter values shared by HTTP adapters and test cases.

Decimal numbers are accepted without coercing booleans, dropping invalid rows
or clamping requested settings. These helpers do not import hardware or apps.
"""
import math
import re

_DECIMAL = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def number(value, label, low, high, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError('%s必须为有效数值' % label)
    if isinstance(value, str) and not _DECIMAL.fullmatch(value.strip()):
        raise ValueError('%s必须为十进制数值' % label)
    try:
        parsed = float(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError('%s必须为有效数值' % label) from error
    if not math.isfinite(parsed) or not low <= parsed <= high:
        raise ValueError('%s需在%s~%s范围内' % (label, low, high))
    if integer and not parsed.is_integer():
        raise ValueError('%s必须为整数' % label)
    return int(parsed) if integer else parsed


def flag(data, key, default):
    if not isinstance(data, dict):
        raise ValueError('参数必须为对象')
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise ValueError('%s必须为布尔值' % key)
    return value


def ac_groups(raw):
    """Preserve selected AC slot numbers; accept legacy two/three-value rows."""
    if not isinstance(raw, (list, tuple)) or not 1 <= len(raw) <= 100:
        raise ValueError('AC电压组需为1~100项数组')
    result = []
    slots = set()
    for index, item in enumerate(raw, 1):
        if isinstance(item, dict):
            if not flag(item, 'enabled', True):
                continue
            slot = item.get('index', item.get('slot', index))
            voltage, frequency = item.get('v'), item.get('f')
        elif isinstance(item, (list, tuple)) and len(item) in (2, 3):
            slot, voltage, frequency = (index, *item) if len(item) == 2 else item
        else:
            raise ValueError('AC第%d组格式无效' % index)
        slot = number(slot, 'AC组编号', 0, 10000, integer=True)
        if slot in slots:
            raise ValueError('AC组编号不能重复')
        slots.add(slot)
        result.append((slot, number(voltage, 'AC电压', 0, 300),
                       number(frequency, 'AC频率', 45, 65)))
    if not result:
        raise ValueError('未选择AC电压组')
    return result


def protocol(data, use_pd):
    if not isinstance(data, dict) or not isinstance(use_pd, bool):
        raise ValueError('快充参数格式无效')
    value = data.get('fast_charge_protocol', 'pd')
    if not isinstance(value, str) or value not in ('pd', 'qc', 'ufcs'):
        raise ValueError('快充协议只能为pd/qc/ufcs')
    return value if use_pd else 'pd'


def voltage_list(raw, use_pd, protocol='pd'):
    if not isinstance(use_pd, bool) or protocol not in ('pd', 'qc', 'ufcs'):
        raise ValueError('快充参数格式无效')
    if not use_pd:
        return [None]
    if not isinstance(raw, (list, tuple)) or not 1 <= len(raw) <= 100:
        raise ValueError('未选择快充电压档位')
    low, high = (3.0, 20.0) if protocol == 'ufcs' else (5.0, 48.0)
    result = [number(value, '快充电压', low, high) for value in raw]
    if protocol == 'qc' and any(value not in (5, 9, 12, 20) for value in result):
        raise ValueError('QC电压只能为5/9/12/20V')
    if len(set(result)) != len(result):
        raise ValueError('快充电压档位不能重复')
    return result


def current_list(raw, label='负载电流'):
    if not isinstance(raw, (list, tuple)) or not 1 <= len(raw) <= 1000:
        raise ValueError('%s需为1~1000项数组' % label)
    return [number(value, label, 0, 30) for value in raw]


def current_map(raw, voltages, default=None, pair=False):
    """Map canonical voltage keys to independent current lists or pairs."""
    if not isinstance(voltages, (list, tuple)) or not 1 <= len(voltages) <= 100:
        raise ValueError('电流映射缺少电压档位')
    canonical_voltages = [None if voltage is None else number(voltage, '电压档位', 3, 48)
                          for voltage in voltages]
    if len(set(canonical_voltages)) != len(canonical_voltages):
        raise ValueError('电流映射电压档位不能重复')
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError('电流映射必须为对象')
    parsed = {}
    for key, value in raw.items():
        canonical = None if key is None or key in ('null', 'None', '') else number(key, '电压键', 3, 48)
        if canonical in parsed:
            raise ValueError('电流映射含重复电压键')
        currents = current_list(value)
        if pair:
            if len(currents) != 2 or currents[0] > currents[1]:
                raise ValueError('动态电流需为低/高两项且低电流不大于高电流')
            currents = tuple(currents)
        parsed[canonical] = currents
    result = {}
    for voltage in canonical_voltages:
        if voltage not in parsed:
            if default is None:
                raise ValueError('%sV档缺少电流测试点' % voltage)
            currents = current_list(default)
            if pair:
                if len(currents) != 2 or currents[0] > currents[1]:
                    raise ValueError('动态默认电流需为低/高两项')
                currents = tuple(currents)
            result[voltage] = currents
        else:
            result[voltage] = parsed[voltage]
    return result
