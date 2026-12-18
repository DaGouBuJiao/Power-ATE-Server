"""Confirmed EU 2025/2052 multi-output efficiency measurements and limits."""
from copy import deepcopy
import math

EU_ID = 'eu_2025_2052'
EU_POLICY = {
    'revision': 'eu2025-multioutput-1', 'basis': 'official_regulation',
    'url': 'https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=OJ%3AL_202502052',
    'clauses': ['Annex I(5),(19),(22)', 'Annex II 1(a),(c)-(j); Tables 1,3,4,5 and footnotes 1-3',
                'Annex IV 3(a),(c),5'],
    'information_tables': 'Tables 6 and 7 concern nameplate/product information, not test-combination tables.',
    'scope': 'Declared multiple-voltage AC-DC EPS; one shared total capacity; real per-port fixed PDO profiles.',
    'unassessed': 'Output performance of individual PDOs, interoperability, surge, documentation and complete conformity.'
}


def eu_combinations(product):
    from .energy_multiport import positive, MAX_PORT_CURRENT_A, MAX_PORT_POWER_W
    profiles = {}
    for port in product['ports']:
        rows = port.get('output_profiles')
        adaptive = port.get('output_type', 'adjustable') == 'adjustable'
        if not adaptive and rows is None:
            rows = [dict(voltage=port['rated_voltage_v'], current=port['rated_current_a'])]
        if not isinstance(rows, list) or not rows or adaptive and len(rows) < 2:
            return [], dict(reason='Missing complete per-port fixed output profiles')
        checked = []
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('ErP端口铭牌档位必须为对象')
            v = positive(row.get('voltage'), 'ErP铭牌电压无效')
            i = positive(row.get('current'), 'ErP铭牌电流无效')
            if v > float(port['rated_voltage_v']) or i > float(port['rated_current_a']) or i > MAX_PORT_CURRENT_A or v*i > MAX_PORT_POWER_W:
                raise ValueError('ErP铭牌档位超出端口额定或台架上限')
            if any(r['voltage'] == v for r in checked):
                raise ValueError('ErP端口铭牌电压档位重复')
            checked.append(dict(voltage=v, current=i))
        profiles[port['id']] = sorted(checked, key=lambda r: r['voltage'])
    by_id = {p['id']: p for p in product['ports']}
    total = float(product['rated_power_w'])
    combinations = []
    low_conflict = False
    for role, index in (('minimum', 0), ('maximum', -1)):
        raw = [dict(port_id=pid, voltage_v=rows[index]['voltage'], current_a=rows[index]['current'])
               for pid, rows in sorted(profiles.items())]
        adjusted = deepcopy(raw)
        special = []
        if role == 'minimum':
            for output in adjusted:
                port = by_id[output['port_id']]
                if port.get('output_type', 'adjustable') == 'adjustable' and output['current_a'] >= 3:
                    output['current_a'] = 2.0
                    special.append(output['port_id'])
            low_conflict = bool(special) and sum(c['voltage_v']*c['current_a'] for c in raw) > total + 1e-9
        combinations.append(dict(id='eu:'+role, ports=adjusted, eu_generated=True,
                                 load_percents=[100, 75, 50, 25], voltage_role=role))
        raw_power = min(total, sum(c['voltage_v']*c['current_a'] for c in raw))
        if raw_power > 10:
            combinations.append(dict(id='eu:'+role+':light', ports=raw, eu_generated=True,
                                     load_percents=[10], voltage_role=role))
    adaptive_count = sum(p.get('output_type', 'adjustable') == 'adjustable' for p in product['ports'])
    fixed_voltages = {float(p['rated_voltage_v']) for p in product['ports'] if p.get('output_type') == 'fixed'}
    low = next(c for c in combinations if c['id'] == 'eu:minimum')
    low_power = min(total, sum(c['voltage_v']*c['current_a'] for c in low['ports']))
    return combinations, dict(profiles=profiles, adaptive=adaptive_count > 0,
                              n_outputs=adaptive_count+len(fixed_voltages), no_load_reference_power=low_power,
                              lowest_reference_derating_conflict=low_conflict)


def eu_average_limit(power):
    if power <= 1:
        return .497*power+.067
    if power <= 49:
        return .078*math.log(power)-.0013*power+.64
    return .88


def eu_light_limit(power, adaptive):
    if power <= 10:
        return None
    if power <= 49:
        return .078*math.log(power)-.0013*power+(.54 if adaptive else .58)
    return .78 if adaptive else .82


def assess_eu_multiport(plan, measured, complete):
    from .energy_efficiency import _check, _status
    child = dict(standard_id=EU_ID, status='incomplete', threshold_status='incomplete',
                 compliance_status='not_assessed', checks=[], source_policy=deepcopy(plan.get('eu_multiport_policy')))
    product = plan['product']
    if any(float(p['rated_voltage_v']) > 60 for p in product['ports']):
        child.update(status='not_applicable', threshold_status='not_applicable', reason='ErP EPS直流输出定义上限为60V，当前产品不适用此类别')
        return child
    if product.get('regulatory_category') != 'multiple_voltage':
        child['reason'] = '请确认产品能同时输出不同电压并声明multiple_voltage类别；端口数量不能直接代替法规类别'
        return child
    method = plan.get('eu_multiport_method') or {}
    if not method.get('profiles'):
        child['reason'] = '缺少真实完整端口铭牌档位，不能确定ErP高低电压和最低档2A例外'
        return child
    if not method['adaptive'] and len({float(p['rated_voltage_v']) for p in product['ports']}) < 2:
        child['reason'] = '全部固定输出仅有同一电压，不能按multiple-voltage法规类别套用多电压门限'
        return child
    if method.get('lowest_reference_derating_conflict'):
        child['reason'] = '最低档同时存在USB-PD 2A替代与共享容量降额；该具体交叉口径待确认，不影响未触发此边界产品'
        return child
    ports = {p['id']: p for p in product['ports']}
    if any(p.get('output_type', 'adjustable') == 'adjustable' and p.get('measurement_point') not in ('port', 'usb_receptacle') for p in ports.values()):
        child['reason'] = 'ErP USB-PD各口须在输出插座测量，在线末端测量不能代替规定端口线损修正'
        return child
    if any(p.get('output_type') == 'fixed' and (p.get('measurement_point') != 'cable_end' or p.get('output_cable_supplied') is not True) for p in ports.values()):
        child['reason'] = '非PD固定输出需按AnnexIV3(b)声明规定测试线及线末端测量；当前接线信息不完整'
        return child

    def corrected(point):
        value = measured.get(point['point_id'])
        if value is None:
            return None
        watts = value['pout']
        for output in value['ports']:
            port = ports[output['port_id']]
            if port.get('output_type', 'adjustable') == 'adjustable':
                maximum = max(r['current'] for r in method['profiles'][output['port_id']])
                watts -= output['current']**2*(.130 if maximum <= 3 else .100)
        if watts < 0:
            return None
        return watts/value['pin']*100

    for role in ('minimum', 'maximum'):
        cid = 'eu:'+role
        points = [p for p in plan['points'] if p['measurement_kind'] == 'active' and cid in p.get('combination_ids', []) and p['ac_v'] == 230 and p['ac_f'] == 50]
        values = [corrected(p) for p in points]
        average = sum(values)/4 if len(values) == 4 and all(v is not None for v in values) else None
        power = points[0]['reference_power'] if points else None
        child['checks'].append(_check('avg:'+cid, 'ErP多口'+role+'四点平均效率', average,
                                      eu_average_limit(power)*100 if power else None, '%'))
        lights = [p for p in plan['points'] if p['measurement_kind'] == 'active' and cid+':light' in p.get('combination_ids', []) and p['ac_v'] == 230 and p['ac_f'] == 50]
        for point in lights:
            child['checks'].append(_check('light:'+cid, 'ErP多口'+role+'10%轻载效率', corrected(point),
                                          eu_light_limit(point['reference_power'], method['adaptive'])*100, '%'))
    if method['adaptive']:
        limit = min(.3, (.075 if method['no_load_reference_power'] <= 49 else .150)+(method['n_outputs']-1)*.025)
    else:
        limit = .100 if method['no_load_reference_power'] <= 49 else .150
    for point in plan['points']:
        if point['measurement_kind'] == 'no_load' and point['ac_v'] == 230 and point['ac_f'] == 50:
            child['checks'].append(_check('no_load', 'ErP整机全口空载', measured.get(point['point_id'], {}).get('pin'), limit, 'W', '<='))
    child['status'] = child['threshold_status'] = _status(child['checks']) if complete else 'incomplete'
    child['reason'] = 'ErP2025多输出效率测项门限比对；Table6/7为铭牌/产品信息要求。输出性能/互操作/浪涌/完整认证未评估；USB-PD>100W的2030过渡另核。'
    return child
