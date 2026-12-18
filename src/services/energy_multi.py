"""Compose independent standard plans into one explicitly enumerated run."""
from copy import deepcopy


def prepare_multi(data, prepare_single):
    from src.domain.energy_efficiency import build_energy_efficiency_plan, list_energy_efficiency_standards
    from src.domain.energy_multi import selected_ids
    from src.core.testing.efficiency_plan import build_efficiency_plan
    ids = selected_ids(data.get('standard_ids'), list_energy_efficiency_standards())
    children = [prepare_single(dict(deepcopy(data), standard_ids=[sid]))[0] for sid in ids]
    plan = build_energy_efficiency_plan(data.get('product'), ids)
    config = deepcopy(children[0])
    from .energy_efficiency import freeze_run_context
    methods = {sid: freeze_run_context('plan-only', child)['meta']['method']
               for sid, child in zip(ids, children)}
    active = [point for point in plan['points'] if point['measurement_kind'] == 'active']
    no_load = [point for point in plan['points'] if point['measurement_kind'] == 'no_load']
    groups = list(dict.fromkeys((point['ac_v'], point['ac_f']) for point in active))
    config.update(use_long_integration=data.get('use_long_integration', True),
                  standard_ids=ids, product=deepcopy(plan['product']), energy_efficiency_plan=deepcopy(plan),
                  energy_standard_methods=methods,
                  vf_groups=[[i, *group] for i, group in enumerate(groups, 1)],
                  energy_efficiency_explicit_points=deepcopy(active),
                  energy_efficiency_points={str(i): deepcopy(point) for i, point in enumerate(active + no_load, 1)},
                  energy_no_load_points=deepcopy(no_load), total=len(active) + len(no_load),
                  use_thd_pf=any(child.get('use_thd_pf', True) for child in children))
    if len(build_efficiency_plan(config)) != len(active):
        raise ValueError('多标准计划与执行计划测点数量不一致')
    return config, deepcopy(plan)


def freeze_multi_context(run_id, config, options):
    plan = config['energy_efficiency_plan']
    metadata = {key: deepcopy(plan.get(key)) for key in (
        'standard_ids', 'standard', 'standards', 'rules_version', 'product',
        'method_limitations', 'warnings', 'pf_policies')}
    metadata.update(schema_version=2, run_id=run_id,
                    method={key: deepcopy(config.get(key)) for key in options})
    metadata['methods_by_standard'] = deepcopy(config.get('energy_standard_methods', {}))
    for method in metadata['methods_by_standard'].values():
        if method.get('acquisition_policy'):
            metadata['method'].update(deepcopy(method))
            break
    from .energy_efficiency import freeze_no_load_method
    freeze_no_load_method(metadata['method'], config,
                          'km003c_cc_release_vbus_verified' if config.get('use_pd') else 'run_bound_operator_checkpoint',
                          'km003c_cc_release_vbus_verified' if config.get('use_pd') else 'electronic_load_off_zero',
                          'per_record.no_load_connection')
    return {'meta': metadata, 'points': deepcopy(config['energy_efficiency_points'])}


def assess_saved_multi(records, meta, incomplete):
    from src.domain.energy_efficiency import assess_energy_efficiency
    try:
        result = assess_energy_efficiency(deepcopy(records), deepcopy(meta.get('product')),
                                          deepcopy(meta.get('standard_ids')))
    except (ValueError, TypeError, KeyError) as error:
        return incomplete('冻结的多标准参数无法用于判定: %s' % error, records)
    result.update(run_id=meta['run_id'], metadata=deepcopy(meta), record_count=len(records))
    return result
