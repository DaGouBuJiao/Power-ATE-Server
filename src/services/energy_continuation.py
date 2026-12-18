"""Continue only missing no-load points from one server-owned frozen run."""
import copy
import json
import math


def _signature(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def prepare_no_load_continuation(records, params, source_run_id):
    """Return acquisition config and old provenance without rewriting any row.

    The HTTP caller supplies only a run identity. Ratings, points and original
    rows always come from the server's current record repository and params.
    """
    if not isinstance(source_run_id, str) or not source_run_id.strip() or len(source_run_id) > 128:
        raise ValueError('必须指定要补测空载的原运行编号')
    if not records:
        raise ValueError('没有可继续的七级能效记录')
    metas = [row.get('energy_efficiency_meta') for row in records if isinstance(row, dict)]
    if (len(metas) != len(records) or any(not isinstance(meta, dict) for meta in metas)
            or len({_signature(meta) for meta in metas}) != 1):
        raise ValueError('已有记录不属于同一份冻结计划，不能补测')
    meta = copy.deepcopy(metas[0])
    if meta.get('run_id') != source_run_id:
        raise ValueError('运行已改变，请刷新当前记录后重试')
    if any(row.get('run_id') != source_run_id or row.get('task_id') != source_run_id
           or row.get('test_profile') != 'energy_efficiency' for row in records):
        raise ValueError('已有记录的来源运行不一致，不能补测')
    if not isinstance(params, dict) or not params.get('energy_efficiency_points'):
        # Last-parameter snapshots are in memory. A server restart may lose
        # them, while each saved measurement retains its immutable provenance.
        # Rebuild only from that server-owned provenance and validate every
        # acquired point against the resulting same-revision plan below.
        from src.services.energy_efficiency import _OPTIONS, prepare_energy_efficiency
        method = meta.get('method')
        if meta.get('schema_version') not in (1, 2) or not isinstance(method, dict):
            raise ValueError('原记录缺少可恢复的冻结采集方法')
        seed = {key: copy.deepcopy(value) for key, value in method.items() if key in _OPTIONS}
        seed.update(product=copy.deepcopy(meta.get('product')),
                    standard_ids=copy.deepcopy(meta.get('standard_ids')))
        params, _ = prepare_energy_efficiency(seed)
    plan = params.get('energy_efficiency_plan')
    points = params.get('energy_efficiency_points')
    if (params.get('test_profile') != 'energy_efficiency' or not isinstance(plan, dict)
            or not isinstance(points, dict) or not params.get('energy_no_load_points')):
        raise ValueError('原测试参数或空载计划缺失，不能补测')
    for key in ('product', 'standard_ids', 'standard', 'rules_version'):
        if _signature(plan.get(key)) != _signature(meta.get(key)):
            raise ValueError('当前参数与原冻结计划不一致，不能补测')
    if _signature(params.get('product')) != _signature(meta.get('product')):
        raise ValueError('当前被测电源参数与原记录不一致，不能补测')
    active = {number: point for number, point in points.items()
              if point.get('measurement_kind') == 'active'}
    no_load = {number: point for number, point in points.items()
               if point.get('measurement_kind') == 'no_load'}
    if not active or not no_load:
        raise ValueError('原冻结计划缺少带载或空载测点')
    if any(row.get('measurement_kind') != 'active' for row in records):
        raise ValueError('这轮已经存在空载记录，不能重复补测')
    numbers = [str(row.get('planned_n', row.get('n'))) for row in records]
    if len(set(numbers)) != len(numbers) or set(numbers) != set(active):
        raise ValueError('带载测点尚未全部完成，不能只补测空载')
    for row, number in zip(records, numbers):
        if _signature(row.get('plan_point')) != _signature(active[number]):
            raise ValueError('已有测点与原冻结计划不一致，不能补测')
        if row.get('measurement_status') == 'failed' or row.get('error_reason'):
            raise ValueError('带载测点存在失败，不能只补测空载')
        if any(isinstance(row.get(key), bool) or not isinstance(row.get(key), (int, float))
               or not math.isfinite(row[key]) or row[key] <= 0 for key in ('pin', 'pout', 'eff')):
            raise ValueError('带载测点缺少有效功率或效率，不能只补测空载')
    planned_no_load = [point for point in points.values() if point.get('measurement_kind') == 'no_load']
    if sorted(_signature(point) for point in planned_no_load) != sorted(
            _signature(point) for point in params['energy_no_load_points']):
        raise ValueError('原空载工况与冻结测点不一致，不能补测')
    config = copy.deepcopy(params)
    method = meta.get('method', {})
    config['use_long_no_load_integration'] = method.get('use_long_no_load_integration', True)
    for key in ('no_load_integration_s', 'use_pm_integ', 'pm_integ_s', 'integ_wait'):
        if key in method:
            config[key] = copy.deepcopy(method[key])
    config.update(energy_no_load_only=True,
                  energy_continuation={'kind': 'no_load_only', 'source_run_id': source_run_id},
                  energy_completed_points=[int(number) for number in numbers],
                  energy_execution_order=max(int(row.get('execution_order', 0)) for row in records))
    context = {'meta': meta, 'points': copy.deepcopy(points)}
    return config, context
