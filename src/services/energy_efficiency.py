"""Energy-test planning and immutable run provenance; no instrument I/O."""
import copy
import json

from src.api.test_routes.efficiency_parameters import parse_efficiency_parameters
from src.core.testing.efficiency_plan import build_efficiency_plan, finite_number


KIND = 'energy_efficiency'


class NoLoadCheckpointRejected(ValueError):
    """Application-level conflict; HTTP does not import execution internals."""
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


_OPTIONS = frozenset((
    'use_warmup', 'warmup_min_time', 'use_integ', 'use_pm_integ', 'integ_wait',
    'pm_integ_s', 'use_thd_pf', 'stability_interval', 'stability_threshold',
    'settle_delay', 'window_size', 'convergence_threshold', 'pin_pout_std',
    'max_timeout', 'check_trend',
    'no_load_integration_s', 'use_stability_observation', 'use_long_integration',
    'use_long_no_load_integration',
))


def _key(ac_v, ac_f, pd_v, current):
    return (round(float(ac_v), 8), round(float(ac_f), 8),
            None if pd_v is None else round(float(pd_v), 8), round(float(current), 10))


def prepare_energy_efficiency(data):
    """Translate a standard-owned plan to the existing safe efficiency flow."""
    from src.domain.energy_efficiency import build_energy_efficiency_plan
    if not isinstance(data, dict):
        raise ValueError('七级能效测试参数必须是对象')
    unknown = set(data) - _OPTIONS - {'standard_ids', 'product', 'test_profile', 'fast_mode'}
    if unknown:
        raise ValueError('七级能效工况由标准生成，不接受参数: %s' % '、'.join(sorted(unknown)))
    if data.get('test_profile', KIND) != KIND:
        raise ValueError('test_profile 必须为 energy_efficiency')
    if data.get('fast_mode', False) is not False:
        raise ValueError('七级能效测试不支持快速模式')
    use_stability_observation = data.get('use_stability_observation', True)
    if not isinstance(use_stability_observation, bool):
        raise ValueError('稳态观察开关 use_stability_observation 必须为布尔值')
    use_long_integration = data.get('use_long_integration', True)
    if not isinstance(use_long_integration, bool):
        raise ValueError('带载固定积分开关 use_long_integration 必须为布尔值')
    use_long_no_load_integration = data.get('use_long_no_load_integration', True)
    if not isinstance(use_long_no_load_integration, bool):
        raise ValueError('空载固定积分开关 use_long_no_load_integration 必须为布尔值')
    if isinstance(data.get('product'), dict) and data['product'].get('output_type') == 'multiport':
        from .energy_multiport import prepare_multiport
        return prepare_multiport(data, _OPTIONS)
    standard_ids = data.get('standard_ids')
    if isinstance(standard_ids, list) and len(standard_ids) > 1:
        from .energy_multi import prepare_multi
        return prepare_multi(data, prepare_energy_efficiency)
    if not isinstance(standard_ids, list) or len(standard_ids) != 1:
        raise ValueError('每次七级能效测试必须选择一个标准')
    plan = build_energy_efficiency_plan(data.get('product'), standard_ids)
    domestic = standard_ids[0].startswith('cn_gb20943_2025_grade')
    if domestic and data.get('use_warmup', True) is not False:
        finite_number(data.get('warmup_min_time', 1800), '国内标准预热时间', minimum=1800)
    points = [point for point in plan['points'] if point['measurement_kind'] == 'active']
    no_load_points = [point for point in plan['points'] if point['measurement_kind'] == 'no_load']
    if not points:
        raise ValueError('所选标准没有可执行测点')
    adjustable = plan['product']['output_type'] == 'adjustable'
    groups, voltages, currents = [], [], []
    mapped, domain_points = {}, {}
    for point in points:
        ac = (point['ac_v'], point['ac_f'])
        if ac not in groups:
            groups.append(ac)
        voltage, current = point['voltage'], point['current']
        if voltage not in voltages:
            voltages.append(voltage)
        if current not in currents:
            currents.append(current)
        values = mapped.setdefault(voltage, [])
        if current not in values:
            values.append(current)
        key = _key(*ac, voltage if adjustable else None, current)
        if key in domain_points:
            raise ValueError('标准计划含重复工况，无法唯一标识测点')
        domain_points[key] = copy.deepcopy(point)
    no_load_seconds = finite_number(data.get('no_load_integration_s', 300), '标准空载积分时间', minimum=300)
    if no_load_seconds > 3600 or int(no_load_seconds) != no_load_seconds:
        raise ValueError('标准空载积分时间必须为300~3600秒整数')
    seed = {key: copy.deepcopy(value) for key, value in data.items()
            if key in _OPTIONS and key != 'no_load_integration_s'}
    seed.setdefault('use_warmup', True)
    seed.setdefault('warmup_min_time', 1800)
    if domestic:
        # Generic UI options do not disable standard-owned energy windows/PF.
        seed.update(use_integ=True, use_pm_integ=False, use_thd_pf=True)
    seed.update(vf_groups=[[i, *group] for i, group in enumerate(groups, 1)],
                currents=currents, use_pd=adjustable, fast_charge_protocol='pd',
                fast_mode=False, load_mode='custom')
    if adjustable:
        seed.update(pd_v_list=voltages, pd_currents=mapped,
                    pd_table=[{'v': item['voltage'], 'fullLoad': item['current']}
                              for item in plan['product']['output_profiles']])
        if domestic:
            # Peak nameplate power may be at an intermediate voltage, even
            # though mandatory active-efficiency groups use only the extremes.
            warm = max(plan['product']['output_profiles'], key=lambda row: row['power'])
            seed.update(warmup_pd_voltage=warm['voltage'], warmup_pd_current=warm['current'])
        else:
            warm = max(points, key=lambda point: point['rated_power'])
            seed.update(warmup_pd_voltage=warm['voltage'], warmup_pd_current=warm['rated_current'])
    else:
        seed['full_load_current'] = plan['product']['rated_output_current']
    config = parse_efficiency_parameters(seed)
    config['use_stability_observation'] = use_stability_observation
    config['use_long_integration'] = use_long_integration if domestic else True
    config['use_long_no_load_integration'] = use_long_no_load_integration
    if any(group.get('rated_pf_min') is not None for group in plan['groups']):
        config['use_thd_pf'] = True
    # The frozen standard's voltage order takes precedence over the ordinary
    # efficiency flow's peak-power scheduling (these orders can differ).
    config.update(test_profile=KIND, standard_ids=copy.deepcopy(standard_ids),
                  energy_efficiency_plan=copy.deepcopy(plan))
    numbered = {}
    for point in build_efficiency_plan(config):
        source = domain_points.get(_key(point.ac_v, point.ac_f, point.pd_v, point.current))
        if source is None:
            raise ValueError('标准计划与采集计划不一致，测试未启动')
        numbered[str(point.n)] = source
    if len(numbered) != len(points):
        raise ValueError('标准计划与采集计划测点数量不一致，测试未启动')
    active_count = len(numbered)
    for index, point in enumerate(no_load_points, active_count + 1):
        numbered[str(index)] = copy.deepcopy(point)
    config.update(test_profile=KIND, standard_ids=copy.deepcopy(standard_ids),
                  product=copy.deepcopy(plan['product']),
                  energy_efficiency_plan=copy.deepcopy(plan), energy_efficiency_points=numbered,
                  energy_no_load_points=copy.deepcopy(no_load_points),
                  no_load_integration_s=int(no_load_seconds), total=len(numbered))
    return config, copy.deepcopy(plan)


def freeze_no_load_method(method, config, standard_policy, ordinary_policy, evidence):
    use_long = config.get('use_long_no_load_integration') is not False
    method.update(use_long_no_load_integration=use_long,
                  no_load_acquisition_policy='standard_long_integration' if use_long else 'ordinary_efficiency',
                  output_disconnection_policy=standard_policy if use_long else ordinary_policy,
                  output_disconnection_evidence=evidence)
    if not use_long:
        from src.core.testing.efficiency_no_load import ordinary_no_load_seconds
        method.update(ordinary_no_load_integration_s=ordinary_no_load_seconds(config), no_load_settle_s=0)


def freeze_run_context(run_id, config):
    plan = config['energy_efficiency_plan']
    if plan.get('schema_version') == 3:
        from .energy_multiport import freeze_multiport_context
        return freeze_multiport_context(run_id, config, _OPTIONS)
    if plan.get('schema_version') == 2:
        from .energy_multi import freeze_multi_context
        return freeze_multi_context(run_id, config, _OPTIONS)
    metadata = {key: copy.deepcopy(plan.get(key)) for key in (
        'standard_ids', 'standard', 'rules_version', 'product', 'method_limitations', 'warnings', 'pf_policy')}
    metadata.update(schema_version=1, run_id=run_id,
                    method={key: copy.deepcopy(config.get(key)) for key in _OPTIONS})
    metadata['method']['use_stability_observation'] = True
    metadata['method']['use_long_integration'] = True
    if config['standard_ids'][0].startswith('cn_gb20943_2025_grade'):
        metadata['method']['use_stability_observation'] = config.get('use_stability_observation') is not False
        use_long_integration = config.get('use_long_integration') is not False
        metadata['method']['use_long_integration'] = use_long_integration
        from src.core.testing.energy_method import CN_METHOD_REVISION, OBSERVATION_SECONDS, INTEGRATION_SECONDS
        metadata['method'].update(acquisition_policy=CN_METHOD_REVISION,
                                  active_observation_min_s=(
                                      0 if config.get('use_stability_observation') is False else OBSERVATION_SECONDS),
                                  active_integration_s=INTEGRATION_SECONDS if use_long_integration else 0,
                                  no_load_settle_s=60, integration_deferral=False)
    freeze_no_load_method(metadata['method'], config,
                          'km003c_cc_release_vbus_verified' if config.get('use_pd') else 'run_bound_operator_checkpoint',
                          'km003c_cc_release_vbus_verified' if config.get('use_pd') else 'electronic_load_off_zero',
                          'per_record.no_load_connection')
    return {'meta': metadata, 'points': copy.deepcopy(config['energy_efficiency_points'])}


def enrich_energy_record(record, context):
    """Attach planned conditions to both success and failed acquisition records."""
    if context.get('meta', {}).get('schema_version') == 3:
        from .energy_multiport import enrich_multiport_record
        return enrich_multiport_record(record, context)
    result = copy.deepcopy(record)
    number = str(result.get('planned_n', result.get('n')))
    point = context['points'].get(number)
    if point is None:
        raise ValueError('七级能效记录缺少对应的冻结测点')
    expected = _key(point['ac_v'], point['ac_f'], point.get('pd_v'), point['current'])
    actual = _key(result.get('ac_v'), result.get('ac_f'), result.get('pd_v'), result.get('cur'))
    if expected != actual:
        raise ValueError('七级能效记录工况与冻结测点不一致')
    result.update(test_profile=KIND, record_type=KIND, run_id=context['meta']['run_id'],
                  task_id=context['meta']['run_id'],
                  energy_efficiency_meta=copy.deepcopy(context['meta']), plan_point=copy.deepcopy(point))
    for key in ('point_id', 'load_percent', 'reference_current', 'rated_current',
                'rated_voltage', 'rated_power', 'measurement_kind', 'voltage_role', 'group_id', 'phase'):
        result[key] = copy.deepcopy(point.get(key))
    return result


def no_load_checkpoint_snapshot(engine):
    from src.core.testing.energy_no_load_checkpoint import snapshot
    return snapshot(engine)


def confirm_no_load_checkpoint(engine, run_id, checkpoint_id):
    from src.core.testing.energy_no_load_checkpoint import confirm, CheckpointRejected
    try:
        return confirm(engine, run_id, checkpoint_id)
    except CheckpointRejected as error:
        raise NoLoadCheckpointRejected(str(error), error.code) from error


def _incomplete(reason, records, **extra):
    return {'status': 'incomplete', 'threshold_status': 'incomplete',
            'compliance_status': 'not_assessed', 'reason': reason, 'checks': [], 'groups': [],
            'method_limitations': ['本结果仅作研发阈值比对，不代替完整法规测试方法及认证。'],
            'record_count': len(records), **extra}


def assess_saved_records(records):
    """Assessment always uses one saved run's frozen product and standard."""
    from src.domain.energy_efficiency import assess_energy_efficiency, list_energy_efficiency_standards
    if not records:
        return _incomplete('尚无七级能效测试记录', records)
    metas = [row.get('energy_efficiency_meta') if isinstance(row, dict) else None for row in records]
    if any(not isinstance(meta, dict) or not isinstance(meta.get('run_id'), str)
           or not meta['run_id'] or len(meta['run_id']) > 128 for meta in metas):
        return _incomplete('记录缺少冻结的标准、额定参数或运行标识，不能判定', records)
    identities = {meta['run_id'] for meta in metas}
    if len(identities) != 1:
        return _incomplete('记录来自多次运行，禁止拼接计算能效结论', records,
                           run_ids=sorted(identities))
    try:
        signatures = {json.dumps(meta, sort_keys=True, ensure_ascii=False, allow_nan=False) for meta in metas}
    except (TypeError, ValueError):
        return _incomplete('冻结的测试元数据无效', records)
    if len(signatures) != 1:
        return _incomplete('同一次运行的标准或额定参数不一致，不能判定', records)
    meta = metas[0]
    if meta.get('schema_version') == 3:
        from .energy_multiport import assess_saved_multiport
        return _annotate_debug_method(assess_saved_multiport(records, meta, _incomplete), meta)
    if meta.get('schema_version') == 2:
        from .energy_multi import assess_saved_multi
        return _annotate_debug_method(assess_saved_multi(records, meta, _incomplete), meta)
    standard_ids = meta.get('standard_ids')
    frozen_standard = meta.get('standard')
    if (meta.get('schema_version') != 1 or not isinstance(standard_ids, list) or len(standard_ids) != 1
            or not isinstance(standard_ids[0], str)
            or not isinstance(frozen_standard, dict) or frozen_standard.get('id') != standard_ids[0]):
        return _incomplete('冻结的标准身份或元数据版本无效，不能判定', records)
    current = next((item for item in list_energy_efficiency_standards() if item['id'] == standard_ids[0]), None)
    if (current is None or not frozen_standard.get('rule_revision')
            or frozen_standard['rule_revision'] != current.get('rule_revision')):
        return _incomplete('记录的规则版本与当前版本不一致，禁止自动套用新规则重判历史结果', records,
                           metadata=copy.deepcopy(meta))
    if any(row.get('run_id') not in (None, meta['run_id']) for row in records):
        return _incomplete('记录的运行标识与冻结元数据不一致', records)
    if any(row.get('task_id') not in (None, meta['run_id']) for row in records):
        return _incomplete('记录的任务标识与冻结元数据不一致', records)
    if any(row.get('record_type') not in (None, KIND) or row.get('test_profile') not in (None, KIND)
           for row in records):
        return _incomplete('记录类型或测试方案不属于七级能效，不能混合判定', records)
    try:
        result = assess_energy_efficiency(copy.deepcopy(records), copy.deepcopy(meta.get('product')),
                                          copy.deepcopy(meta.get('standard_ids')))
    except (ValueError, TypeError, KeyError) as error:
        return _incomplete('冻结参数无法用于判定: %s' % error, records)
    result = copy.deepcopy(result)
    result.update(run_id=meta['run_id'], metadata=copy.deepcopy(meta), record_count=len(records))
    return _annotate_debug_method(result, meta)


def _annotate_debug_method(result, meta):
    method = meta.get('method')
    if not isinstance(method, dict):
        return result
    limitations = []
    if method.get('use_warmup') is False:
        limitations.append('调试运行已跳过满载预热，仅供研发阈值比对，不能用于正式符合性判定。')
    if method.get('active_observation_min_s') == 0 and method.get('use_stability_observation') is False:
        limitations.append('调试运行已跳过国标带载测点的300秒稳态观察，仅供研发阈值比对，不能用于正式符合性判定。')
    if method.get('active_integration_s') == 0 and method.get('use_long_integration') is False:
        limitations.append('调试运行已跳过带载测点的固定300秒积分，仅供研发阈值比对，不能用于正式符合性判定。')
    if method.get('use_long_no_load_integration') is False:
        limitations.append('调试运行采用普通效率空载采集，仅供研发阈值比对，不能用于正式符合性判定。')
    if limitations:
        for assessment in [result, *result.get('assessments', [])]:
            assessment['compliance_status'] = 'not_assessed'
            assessment.setdefault('method_limitations', []).extend(limitations)
    return result
