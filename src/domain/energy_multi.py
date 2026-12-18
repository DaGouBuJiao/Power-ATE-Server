"""Multi-standard plans share measurements, never criterion identities."""
from copy import deepcopy
import hashlib
import json


def selected_ids(values, catalogue):
    known = {item['id'] for item in catalogue}
    if (not isinstance(values, (list, tuple)) or not 1 <= len(values) <= len(known)
            or any(not isinstance(value, str) or value not in known for value in values)):
        raise ValueError('请选择至少一个有效能效标准')
    if len(set(values)) != len(values):
        raise ValueError('能效标准不能重复选择')
    return [item['id'] for item in catalogue if item['id'] in values]


def build_multi_plan(product, standard_ids, build_single, catalogue):
    ids = selected_ids(standard_ids, catalogue)
    children = [build_single(product, [sid]) for sid in ids]
    points, by_condition = [], {}
    for phase in ('active', 'no_load'):
        for child in children:
            sid = child['standard_ids'][0]
            for source in child['points']:
                if source['measurement_kind'] != phase:
                    continue
                condition = {key: value for key, value in source.items()
                             if key not in ('point_id', 'group_id', 'required_measurements', 'power_factor_min')}
                signature = json.dumps(condition, sort_keys=True, allow_nan=False, separators=(',', ':'))
                point = by_condition.get(signature)
                if point is None:
                    point = deepcopy(source)
                    identity = 'multi:' + hashlib.sha256(signature.encode()).hexdigest()[:24]
                    point.update(point_id=identity, group_id=identity, standard_ids=[], standard_point_ids={})
                    points.append(point)
                    by_condition[signature] = point
                point['standard_ids'].append(sid)
                point['standard_point_ids'][sid] = source['point_id']
                point['required_measurements'] = list(dict.fromkeys(
                    point.get('required_measurements', []) + source.get('required_measurements', [])))
                limits = [limit for limit in (point.get('power_factor_min'), source.get('power_factor_min'))
                          if limit is not None]
                point['power_factor_min'] = max(limits) if limits else None
    points = ([point for point in points if point['measurement_kind'] == 'active'] +
              sorted((point for point in points if point['measurement_kind'] == 'no_load'),
                     key=lambda point: (point['ac_v'], point['ac_f'])))
    standards = [deepcopy(child['standard']) for child in children]
    groups = []
    for child in children:
        for source in child['groups']:
            group = deepcopy(source)
            group.update(standard_id=child['standard']['id'], standard_name=child['standard']['name'])
            group['label'] = child['standard']['name'] + ' · ' + source['label']
            groups.append(group)
    return {
        'schema_version': 2, 'rules_version': children[0]['rules_version'],
        'standard_ids': ids, 'standards': standards, 'standard_plans': children,
        'standard': {'id': 'multiple', 'name': '、'.join(item['name'] for item in standards),
                     'rule_revision': children[0]['rules_version']},
        'product': deepcopy(children[0]['product']), 'points': points, 'groups': groups,
        'method_limitations': list(dict.fromkeys(value for child in children for value in child['method_limitations'])),
        'warnings': list(dict.fromkeys(value for child in children for value in child['warnings'])),
        'pf_policies': {child['standard_ids'][0]: deepcopy(child.get('pf_policy')) for child in children},
        'source_point_count': sum(len(child['points']) for child in children),
    }


def assess_multi(records, product, standard_ids, build_plan, assess_single):
    plan = build_plan(product, standard_ids)
    result = {key: deepcopy(plan[key]) for key in (
        'standard_ids', 'standard', 'standards', 'product', 'rules_version', 'method_limitations', 'warnings')}
    result.update(assessments=[], groups=[], checks=[], missing_points=[], invalid_records=[],
                  status='incomplete', threshold_status='incomplete', compliance_status='not_assessed')
    raw = list(records) if isinstance(records, (list, tuple)) else []
    if not raw or any(not isinstance(row, dict) for row in raw):
        result['reason'] = '缺少完整的多标准冻结记录'
        return result
    meta = raw[0].get('energy_efficiency_meta')
    if (not isinstance(meta, dict) or meta.get('schema_version') != 2
            or meta.get('standard_ids') != plan['standard_ids']
            or meta.get('rules_version') != plan['rules_version']
            or not isinstance(meta.get('run_id'), str) or not meta['run_id']
            or any(row.get('energy_efficiency_meta') != meta or row.get('run_id') != meta['run_id']
                   or row.get('task_id') not in (None, meta['run_id'])
                   or row.get('test_profile') not in (None, 'energy_efficiency')
                   or row.get('record_type') not in (None, 'energy_efficiency') for row in raw)):
        result['reason'] = '多标准记录的冻结身份或运行标识不一致'
        return result
    expected_standards = {item['id']: item for item in plan['standards']}
    frozen = meta.get('standards')
    if (not isinstance(frozen, list) or len(frozen) != len(expected_standards)
            or any(not isinstance(item, dict) or item.get('id') not in expected_standards
                   or item.get('rule_revision') != expected_standards[item['id']]['rule_revision'] for item in frozen)
            or len({item['id'] for item in frozen}) != len(expected_standards)):
        result['reason'] = '多标准记录缺少有效的冻结标准版本'
        return result
    expected_points = {point['point_id']: point for point in plan['points']}
    usable = []
    for row in raw:
        expected = expected_points.get(row.get('point_id'))
        if expected is None or row.get('plan_point') != expected:
            result['invalid_records'].append({'point_id': row.get('point_id'), 'reason': '记录与冻结的多标准测点不一致'})
        else:
            usable.append(row)
    for child in plan['standard_plans']:
        sid = child['standard_ids'][0]
        lookup = {point['point_id']: point for point in child['points']}
        projected = []
        for row in usable:
            point_id = row['plan_point']['standard_point_ids'].get(sid)
            if point_id is None:
                continue
            single = deepcopy(row)
            source = lookup[point_id]
            single['plan_point'] = deepcopy(source)
            for key in ('point_id', 'group_id', 'load_percent', 'reference_current', 'rated_current',
                        'rated_voltage', 'rated_power', 'measurement_kind', 'voltage_role', 'phase'):
                single[key] = deepcopy(source.get(key))
            single_meta = deepcopy(meta)
            single_meta.update(rules_version=child["rules_version"], schema_version=1, standard_ids=[sid], standard=deepcopy(child['standard']),
                               product=deepcopy(child['product']), pf_policy=deepcopy(meta.get('pf_policies', {}).get(sid)))
            single['energy_efficiency_meta'] = single_meta
            projected.append(single)
        assessment = assess_single(projected, deepcopy(child['product']), [sid])
        result['assessments'].append(assessment)
        result['missing_points'].extend(deepcopy(assessment['missing_points']))
        result['invalid_records'].extend(deepcopy(assessment['invalid_records']))
        result['checks'].extend(deepcopy(assessment['checks']))
        for source in assessment['groups']:
            group = deepcopy(source)
            group.update(standard_id=sid, standard_name=child['standard']['name'])
            group['label'] = child['standard']['name'] + ' · ' + source['label']
            result['groups'].append(group)
    statuses = [item['threshold_status'] for item in result['assessments']]
    status = ('fail' if 'fail' in statuses else 'incomplete' if 'incomplete' in statuses
              or result['missing_points'] or result['invalid_records'] else 'pass'
              if statuses and all(value == 'pass' for value in statuses) else 'not_applicable')
    result.update(status=status, threshold_status=status)
    return result
