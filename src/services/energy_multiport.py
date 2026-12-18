"""Multiport application preparation and immutable measurement provenance."""
from copy import deepcopy


def prepare_multiport(data, options):
    from src.domain.energy_efficiency import build_energy_efficiency_plan
    from src.api.test_routes.efficiency_parameters import parse_efficiency_parameters, number
    plan = build_energy_efficiency_plan(data.get('product'), data.get('standard_ids'))
    active = [p for p in plan['points'] if p['measurement_kind'] == 'active']
    ports = {p['id']: p for p in plan['product']['ports']}
    for point in active:
        for channel in point['ports']:
            adaptive = ports[channel['port_id']].get('output_type', 'adjustable') == 'adjustable'
            voltage, current = channel['voltage'], channel['current']
            if (adaptive and not 5 <= voltage <= 48 or not adaptive and not 0 < voltage <= 60
                    or current > 15 or voltage*current > 300):
                raise ValueError('多口执行点超出台架范围：PD 5至48V、固定输出不高于60V、15A/300W')
    no_load = [p for p in plan['points'] if p['measurement_kind'] == 'no_load']
    acs = list(dict.fromkeys((p['ac_v'],p['ac_f']) for p in active))
    seed = {k:deepcopy(v) for k,v in data.items() if k in options}
    seed.update(vf_groups=[[i,*a] for i,a in enumerate(acs,1)], currents=[1], use_pd=False, fast_mode=False, use_thd_pf=True)
    seed.setdefault('use_warmup',True)
    seed.setdefault('warmup_min_time',1800)
    if seed['use_warmup'] is not False and any(s.startswith('cn_gb20943_2025_grade') for s in plan['standard_ids']):
        number(seed['warmup_min_time'],'国内多口预热时间',1800,86400)
    config = parse_efficiency_parameters(seed)
    config['use_stability_observation'] = data.get('use_stability_observation', True)
    config['use_long_integration'] = data.get('use_long_integration', True)
    config['use_long_no_load_integration'] = data.get('use_long_no_load_integration', True)
    seconds = number(data.get('no_load_integration_s',300),'空载积分时间',300,3600,integer=True)
    config.update(energy_multiport=True,test_profile='energy_efficiency', standard_ids=deepcopy(plan['standard_ids']), product=deepcopy(plan['product']),energy_efficiency_plan=deepcopy(plan),energy_efficiency_explicit_points=deepcopy(active),energy_efficiency_points={str(i):deepcopy(p) for i,p in enumerate(active+no_load,1)},energy_no_load_points=deepcopy(no_load),no_load_integration_s=seconds,total=len(plan['points']))
    return config,deepcopy(plan)


def freeze_multiport_context(run_id,config,options):
    plan = config['energy_efficiency_plan']
    meta = deepcopy(plan)
    from src.domain.energy_efficiency import build_energy_efficiency_plan
    canonical = build_energy_efficiency_plan(config['product'], config['standard_ids'])
    numbered = {str(i): deepcopy(p) for i,p in enumerate(canonical['points'],1)}
    if plan != canonical or config['energy_efficiency_points'] != numbered:
        raise ValueError('多口执行配置与规范冻结计划不一致')
    if not isinstance(run_id,str) or not run_id or len(run_id)>128:
        raise ValueError('多口冻结运行标识无效')
    meta.update(run_id=run_id,method={key:deepcopy(config.get(key)) for key in options})
    from .energy_efficiency import freeze_no_load_method
    freeze_no_load_method(meta['method'], config, 'all_ports_verified',
                          'ordinary_efficiency_all_ports', 'per_record.no_load_connection.ports')
    from src.core.testing.energy_method import INTEGRATION_SECONDS, OBSERVATION_SECONDS, is_cn_energy
    observe = not is_cn_energy(config) or config.get('use_stability_observation') is not False
    use_long_integration = config.get('use_long_integration') is not False
    meta['method'].update(use_stability_observation=observe, use_long_integration=use_long_integration,
                          active_integration_s=INTEGRATION_SECONDS if use_long_integration else 0)
    if is_cn_energy(config):
        meta['method'].update(
            active_observation_min_s=OBSERVATION_SECONDS if observe else 0,
        )
    return dict(meta=meta,points=deepcopy(config['energy_efficiency_points']))


def enrich_multiport_record(record,context):
    result = deepcopy(record)
    point = context['points'].get(str(result.get('planned_n',result.get('n'))))
    if not point:
        raise ValueError('多口记录缺少冻结测点')
    if result.get('ac_v') != point['ac_v'] or result.get('ac_f') != point['ac_f']:
        raise ValueError('多口记录AC条件不一致')
    # Acquisition failures remain useful evidence and can never pass assessment.
    if result.get('ports') is not None:
        values = result['ports']
        expected = {p['port_id'] for p in point['ports']}
        if not isinstance(values,list) or len(values)!=len(expected) or {p.get('port_id') for p in values if isinstance(p,dict)} != expected:
            raise ValueError('多口记录测量端口集合不一致')
    result.update(test_profile='energy_efficiency',record_type='energy_efficiency',run_id=context['meta']['run_id'],task_id=context['meta']['run_id'],energy_efficiency_meta=deepcopy(context['meta']),plan_point=deepcopy(point))
    for key in ('point_id','load_percent','measurement_kind','combination_id','combination_ids','all_ports_no_load'):
        result[key]=deepcopy(point.get(key))
    return result


def assess_saved_multiport(records,meta,incomplete):
    from src.domain.energy_efficiency import assess_energy_efficiency
    from src.domain.energy_multiport import RULES_VERSION
    if meta.get('rules_version') != RULES_VERSION:
        return incomplete('多口冻结规则版本不同，禁止用新规则重判历史',records)
    if any(r.get('run_id')!=meta['run_id'] or r.get('task_id')!=meta['run_id'] or r.get('test_profile')!='energy_efficiency' or r.get('record_type')!='energy_efficiency' for r in records):
        return incomplete('多口记录身份与冻结运行不一致',records)
    try:
        result=assess_energy_efficiency(records,deepcopy(meta['product']),deepcopy(meta['standard_ids']))
    except (ValueError,KeyError,TypeError) as error:
        return incomplete('多口冻结参数无效: '+str(error),records)
    result.update(metadata=deepcopy(meta),run_id=meta['run_id'],record_count=len(records))
    return result
