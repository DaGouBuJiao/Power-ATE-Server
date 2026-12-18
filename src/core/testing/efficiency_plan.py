"""Immutable efficiency points and rated-current lookup; no instrument I/O."""
from dataclasses import dataclass, replace
import math

from .planning import _ordered_eff_points


def finite_number(value, label, *, minimum=0.0, positive=False):
    if isinstance(value, bool):
        raise ValueError('%s 必须为有限数值' % label)
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError('%s 必须为有限数值' % label) from error
    if not math.isfinite(number) or number < minimum or (positive and number == 0):
        raise ValueError('%s 超出有效范围: %r' % (label, value))
    return number


@dataclass(frozen=True)
class EfficiencyPoint:
    n: int
    group_index: int
    group_number: int
    ac_v: float
    ac_f: float
    pd_v: float | None
    current: float
    rated_current: float
    pd_group_id: str | None = None
    protocol: str = 'pd'
    display_index: int | None = None
    display_total: int | None = None
    shared_no_load: bool = False
    # (original planned n, output group id, nominal voltage, AC group no/index)
    applies_to_groups: tuple = ()

    @property
    def group_key(self):
        return self.ac_v, self.ac_f, self.pd_v, self.pd_group_id

    @property
    def context(self):
        position = ('%d/%d' % (self.display_index, self.display_total)
                    if self.display_index is not None and self.display_total is not None
                    else str(self.n))
        output = ('PD共享空载（CC关闭）' if self.shared_no_load else
                  '%s%sV' % (self.protocol.upper(), self.pd_v) if self.pd_v is not None else '适配器')
        return '第%s点 AC%.0fV/%.0fHz %s I=%.3fA' % (
            position, self.ac_v, self.ac_f,
            output, self.current)

    def record_fields(self):
        fields = {'n': self.n, 'ac_v': self.ac_v, 'ac_f': self.ac_f,
                'pd_v': self.pd_v, 'cur': self.current, 'pd_group_id': self.pd_group_id,
                'mode': self.protocol.upper() if self.pd_v is not None else '适配器',
                'protocol': self.protocol if self.pd_v is not None else 'adapter',
                'fast_charge_protocol': self.protocol if self.pd_v is not None else 'adapter'}
        if self.shared_no_load:
            fields.update(shared_no_load=True, no_load=True, no_load_mode='km003c_cc_off',
                          target_voltage=0, target_current=0,
                          applies_to_groups=[dict(planned_n=n, pd_group_id=group_id, pd_v=voltage,
                                                  group_number=group_number, group_index=group_index)
                                             for n, group_id, voltage, group_number, group_index
                                             in self.applies_to_groups])
        return fields


def _share_pd_no_load(cfg, points):
    """One physical CC-off acquisition per AC V/Hz, with all original identities."""
    if not cfg.get('use_pd') or (cfg.get('fast_charge_protocol') or 'pd') != 'pd':
        return points
    by_ac = {}
    for point in points:
        by_ac.setdefault((point.ac_v, point.ac_f), []).append(point)
    shared = {}
    for ac, group in by_ac.items():
        zero = [point for point in group if point.current == 0]
        if not zero:
            continue
        identities = [(point.n, point.pd_group_id, point.pd_v, point.group_number, point.group_index)
                      for point in zero]
        covered = {(point.pd_group_id, point.pd_v, point.group_number, point.group_index) for point in zero}
        for point in group:
            identity = point.pd_group_id, point.pd_v, point.group_number, point.group_index
            if identity not in covered:
                identities.append((None, *identity))
                covered.add(identity)
        shared[ac] = replace(zero[0], shared_no_load=True, applies_to_groups=tuple(identities))
    return tuple(shared[(point.ac_v, point.ac_f)] if point.current == 0 else point
                 for point in points
                 if point.current != 0 or point.n == shared[(point.ac_v, point.ac_f)].n)


def _rated_current(cfg, voltage, currents):
    if not cfg.get('use_pd'):
        configured = cfg.get('full_load_current')
    elif cfg.get('fast_charge_protocol', 'pd') == 'ufcs':
        configured = cfg.get('ufcs_full_load')
    else:
        table = cfg.get('qc_table' if cfg.get('fast_charge_protocol', 'pd') != 'pd' else 'pd_table', [])
        configured = None
        for row in table:
            if not isinstance(row, dict):
                continue
            try:
                matches = float(row.get('v', row.get('voltage'))) == voltage
            except (ValueError, TypeError):
                matches = False
            if matches and row.get('fullLoad') is not None:
                configured = row['fullLoad']
                break
    # A selected light point does not define the rating. Use the declared table
    # first, then the complete voltage-current list for legacy configurations.
    if configured is not None:
        return finite_number(configured, '额定满载电流', positive=True)
    return max(currents, default=0.0)


def build_efficiency_plan(cfg):
    if cfg.get('test_profile') == 'energy_efficiency' and 'energy_efficiency_explicit_points' in cfg:
        from .energy_explicit_plan import build_explicit_energy_points
        return build_explicit_energy_points(cfg)
    use_pd = bool(cfg.get('use_pd'))
    protocol = cfg.get('fast_charge_protocol', 'pd') or 'pd'
    if protocol not in ('pd', 'qc', 'ufcs'):
        raise ValueError('不支持的效率快充协议: %s' % protocol)
    groups = []
    for index, group in enumerate(cfg.get('vf_groups', []), 1):
        if not isinstance(group, (tuple, list)) or len(group) != 3:
            raise ValueError('AC组%d格式无效' % index)
        number, voltage, frequency = group
        groups.append((number, finite_number(voltage, 'AC电压', positive=True),
                       finite_number(frequency, 'AC频率', positive=True)))
    currents = [finite_number(value, '负载电流') for value in cfg.get('currents', [])]
    voltages = [finite_number(value, 'PD电压', positive=True)
                for value in cfg.get('pd_v_list', [])] if use_pd else [None]
    if use_pd:
        for voltage in voltages:
            if protocol == 'qc' and not 3.6 <= voltage <= 20:
                raise ValueError('%s电压超出3.6~20V: %sV' % (protocol.upper(), voltage))
    mapped = {}
    for voltage, values in (cfg.get('pd_currents') or {}).items():
        key = finite_number(voltage, 'PD电压', positive=True)
        mapped[key] = [finite_number(value, '负载电流') for value in values]
    pd_groups = cfg.get('pd_groups') if use_pd else None
    if pd_groups:
        ordered = []
        for gi, (group_no, ac_v, ac_f) in enumerate(groups):
            for pd_group in pd_groups:
                voltage = pd_group['v']
                points = sorted(pd_group['currents'], reverse=True)
                for current in points:
                    ordered.append((gi, group_no, ac_v, ac_f, voltage, current,
                                    pd_group['full_load'], pd_group['id'], max(points) * voltage))
        ordered.sort(key=lambda row: (-row[8], row[2], row[3]))
    else:
        ordered = _ordered_eff_points(groups, voltages, currents, mapped, use_pd)
    from .energy_method import is_cn_energy
    if is_cn_energy(cfg):
        expected = [point for point in cfg['energy_efficiency_plan']['points']
                    if point['measurement_kind'] == 'active']
        def identity(row):
            return row['ac_v'], row['ac_f'], row['pd_v'], row['current']
        ranks = {identity(row): index for index, row in enumerate(expected)}
        keys = [(row[2], row[3], row[4], row[5]) for row in ordered]
        if len(ranks) != len(expected) or len(keys) != len(expected) or set(keys) != set(ranks):
            raise ValueError('国内标准工况与执行工况不一致，未启动测试')
        ordered.sort(key=lambda row: ranks[(row[2], row[3], row[4], row[5])])
    if not ordered:
        raise ValueError('效率测试无有效测点，请选择AC组、电压档和负载电流')
    if len(ordered) > 10000:
        raise ValueError('效率测点数量超限(最多10000，保证完整保留每个测点)')
    if pd_groups:
        points = tuple(EfficiencyPoint(n, gi, group_no, ac_v, ac_f, pd_v, current, rated, group_id, protocol)
                       for n, (gi, group_no, ac_v, ac_f, pd_v, current, rated, group_id, _peak)
                       in enumerate(ordered, 1))
    else:
        points = tuple(EfficiencyPoint(n, gi, group_no, voltage, frequency, pd_voltage, current,
                                      _rated_current(cfg, pd_voltage, mapped.get(pd_voltage, currents)), protocol=protocol)
                       for n, (gi, group_no, voltage, frequency, pd_voltage, current)
                       in enumerate(ordered, 1))
    return _share_pd_no_load(cfg, points)


def is_pd_no_load_point(cfg, point):
    return (bool(cfg.get('use_pd')) and (cfg.get('fast_charge_protocol') or 'pd') == 'pd'
            and point.current == 0)


def integration_reason(cfg, point):
    """Classify only conditions known before acquisition, using the same policy.

    Adapter voltage can be unknown here. Its fresh voltage/power and intermittent
    input are checked during ordinary acquisition and may defer the point later.
    The original point number remains its identity, including repeated settings.
    """
    if is_pd_no_load_point(cfg, point):
        return '0%负载释放CC后测输入功耗'
    if point.current == 0:
        return '0%负载输入功耗积分'
    if cfg.get('use_pm_integ', False):
        return '全点固定功率积分'
    return None


def partition_efficiency_plan(cfg, points):
    """Stable ordinary/integration partition without merging any planned point."""
    ordinary, integrated = [], []
    for point in points:
        (integrated if integration_reason(cfg, point) else ordinary).append(point)
    return tuple(ordinary), tuple(integrated)
