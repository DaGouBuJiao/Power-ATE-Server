"""Ordered, independently identified PD voltage groups for test requests."""
from collections import Counter

from .test_parameter_values import current_list, number


def parse_pd_groups(raw, protocol, voltages=None, *, kind='efficiency'):
    if raw is None:
        return None
    if not isinstance(raw, list) or not 1 <= len(raw) <= 30:
        raise ValueError('pd_groups需为1~30个电压组')
    low, high = (3, 20) if protocol == 'ufcs' else (5, 48)
    allowed = {'pd': {5, 9, 12, 15, 20, 28, 36, 48},
               'qc': {5, 9, 12, 20}}
    result, ids = [], set()
    for index, row in enumerate(raw, 1):
        if not isinstance(row, dict):
            raise ValueError('第%d个电压组格式无效' % index)
        group_id = row.get('id')
        if not isinstance(group_id, str) or not 1 <= len(group_id) <= 64 or group_id in ids:
            raise ValueError('第%d个电压组标识无效或重复' % index)
        ids.add(group_id)
        voltage = number(row.get('v'), '第%d个电压组电压' % index, low, high)
        if protocol in allowed and voltage not in allowed[protocol]:
            raise ValueError('第%d个电压组不是%s可选电压' % (index, protocol.upper()))
        full = number(row.get('full_load'), '第%d个电压组额定电流' % index, .001, 30)
        values = row.get('currents')
        if kind == 'ocp':
            values = [full]
        values = current_list(values, '第%d个电压组电流' % index)
        if kind == 'dynamic' and (len(values) != 2 or values[0] >= values[1]):
            raise ValueError('第%d个电压组动态电流须为递增的一对' % index)
        result.append({'id': group_id, 'v': voltage, 'full_load': full, 'currents': values})
    if voltages is not None:
        if not isinstance(voltages, list) or Counter(voltages) != Counter(row['v'] for row in result):
            raise ValueError('pd_v_list与pd_groups的电压组不一致')
    return result
