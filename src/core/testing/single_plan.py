"""Pure ordered plans for ripple, dynamic, OCP and aging workflows."""
from dataclasses import dataclass
import math
from src.domain.test_parameter_values import ac_groups, voltage_list


def number(value, label, minimum=0.0, maximum=None, *, positive=False):
    if isinstance(value, bool):
        raise ValueError('%s 必须为有限数值' % label)
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('%s 必须为有限数值' % label) from exc
    if (not math.isfinite(result) or result < minimum
            or (positive and result == 0) or (maximum is not None and result > maximum)):
        raise ValueError('%s 超出有效范围: %r' % (label, value))
    return result


def count(value, label, minimum=1, maximum=5000):
    result = number(value, label, minimum, maximum)
    if result != int(result):
        raise ValueError('%s 必须为整数' % label)
    return int(result)


def lookup(mapping, voltage):
    if not isinstance(mapping, dict):
        raise ValueError('电流配置必须为对象')
    if voltage is None:
        for key in (None, 'null', '', 'None'):
            if key in mapping:
                return mapping[key]
        return None
    matches = []
    for key, value in mapping.items():
        if key in (None, 'null', '', 'None'):
            continue
        if number(key, '电压配置键', positive=True) == voltage:
            matches.append(value)
    if len(matches) > 1:
        raise ValueError('电压 %sV 的配置键重复' % voltage)
    return matches[0] if matches else None


@dataclass(frozen=True)
class SinglePoint:
    n: int
    group: int
    ac_v: float | None
    ac_f: float | None
    pd_v: float | None
    current: float = 0.0
    high_current: float | None = None
    rated_current: float | None = None
    pd_group_id: str | None = None
    protocol: str = 'pd'

    @property
    def group_key(self):
        return self.group, self.ac_v, self.ac_f, self.pd_v, self.pd_group_id

    @property
    def context(self):
        supply = ('AC%sV/%sHz' % (self.ac_v, self.ac_f)) if self.ac_v is not None else '仅温度监测'
        output = '%s%sV' % (self.protocol.upper(), self.pd_v) if self.pd_v is not None else '适配器'
        return '第%d点 %s %s' % (self.n, supply, output)

    def fields(self):
        return {'n': self.n, 'ac_v': self.ac_v, 'ac_f': self.ac_f,
                'pd_v': self.pd_v, 'pd_group_id': self.pd_group_id,
                'mode': self.protocol.upper() if self.pd_v is not None else '适配器',
                'protocol': self.protocol if self.pd_v is not None else 'adapter',
                'fast_charge_protocol': self.protocol if self.pd_v is not None else 'adapter'}


def build_single_plan(kind, cfg):
    if not isinstance(cfg, dict):
        raise ValueError('测试参数必须为对象')
    if kind not in ('ripple', 'dynamic', 'ocp', 'aging'):
        raise ValueError('不支持的单项测试: %s' % kind)
    protocol = cfg.get('fast_charge_protocol', 'pd') or 'pd'
    if protocol not in ('pd', 'qc', 'ufcs'):
        raise ValueError('不支持的快充协议: %s' % protocol)
    use_pd = cfg.get('use_pd', False)
    if type(use_pd) is not bool:
        raise ValueError('use_pd 必须为布尔值')
    raw_groups = cfg.get('vf_groups')
    # The HTTP adapter and direct workflow callers share one value contract.
    groups = ac_groups(raw_groups) if raw_groups else []
    if not groups:
        if kind == 'aging' and not use_pd:
            groups = [(1, None, None)]  # Historical temperature-only direct callers.
        else:
            raise ValueError('请配置至少一个AC电压组')
    pd_groups = cfg.get('pd_groups') if use_pd else None
    voltages = [row['v'] for row in pd_groups] if pd_groups else (voltage_list(cfg.get('pd_v_list'), True, protocol) if use_pd else [None])
    # Legacy aging keeps its first selected voltage/current per AC group.
    if kind == 'aging' and not pd_groups:
        voltages = voltages[:1]
    result = []
    for group, ac_v, ac_f in groups:
        entries = pd_groups if pd_groups else [{'v': voltage, 'id': None} for voltage in voltages]
        for entry in entries:
            voltage, group_id = entry['v'], entry['id']
            if kind == 'ocp':
                rated = entry['full_load'] if pd_groups else lookup(cfg.get('rated_map') or {}, voltage) if use_pd else cfg.get('rated_current', 3.0)
                rated = number(rated, '额定电流', .001, 30)
                result.append(SinglePoint(len(result) + 1, group, ac_v, ac_f, voltage,
                                          current=rated, rated_current=rated, pd_group_id=group_id, protocol=protocol))
                if len(result) > 10000:
                    raise ValueError('测试点数量超过10000')
                continue
            if pd_groups:
                values = entry['currents']
            elif kind == 'aging':
                values = lookup(cfg.get('pd_currents') or {}, voltage) if use_pd else cfg.get('currents')
                values = values or cfg.get('currents') or [0]
            else:
                values = lookup(cfg.get('test_currents') or {}, voltage)
                if values is None and kind == 'ripple':
                    values = cfg.get('currents')
            if not isinstance(values, (tuple, list)) or not values:
                raise ValueError('%s 电流配置缺失' % voltage)
            currents = [number(v, '负载电流', 0, 30) for v in values]
            if kind == 'dynamic':
                if len(currents) != 2 or currents[1] <= currents[0]:
                    raise ValueError('动态电流必须为两个数，且高电流大于低电流')
                result.append(SinglePoint(len(result) + 1, group, ac_v, ac_f, voltage,
                                          currents[0], currents[1], pd_group_id=group_id, protocol=protocol))
            else:
                for current in currents[:1] if kind == 'aging' else currents:
                    result.append(SinglePoint(len(result) + 1, group, ac_v, ac_f, voltage, current,
                                              pd_group_id=group_id, protocol=protocol))
            if len(result) > 10000:
                raise ValueError('测试点数量超过10000')
    return tuple(result)
