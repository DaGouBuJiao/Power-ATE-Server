"""Enumerate validated multi-standard points without a Cartesian expansion."""


def build_explicit_energy_points(config):
    from .efficiency_plan import EfficiencyPoint, finite_number
    plan = config.get('energy_efficiency_plan')
    source = config.get('energy_efficiency_explicit_points')
    if (not isinstance(plan, dict) or plan.get('schema_version') != 2
            or not isinstance(source, list) or not source or len(source) > 10000
            or source != [point for point in plan.get('points', []) if point.get('measurement_kind') == 'active']):
        raise ValueError('多标准显式执行工况与冻结计划不一致')
    groups, result, identities = [], [], set()
    for number, point in enumerate(source, 1):
        if not isinstance(point, dict) or point.get('point_id') in identities:
            raise ValueError('多标准显式测点身份重复或无效')
        identities.add(point['point_id'])
        ac = (finite_number(point['ac_v'], '标准AC电压', positive=True),
              finite_number(point['ac_f'], '标准AC频率', positive=True))
        if ac not in groups:
            groups.append(ac)
        pd_v = finite_number(point['pd_v'], '标准PD电压', positive=True) if config.get('use_pd') else None
        if pd_v != point.get('pd_v'):
            raise ValueError('标准PD测点与产品输出类型不符')
        current = finite_number(point['current'], '标准电流', positive=True)
        rating = finite_number(point['rated_current'], '标准额定电流', positive=True)
        if current > rating or current > 30:
            raise ValueError('标准电流超过额定或台架允许范围')
        index = groups.index(ac)
        result.append(EfficiencyPoint(number, index, index + 1, *ac, pd_v, current, rating))
    return tuple(result)
