"""Multiport plans and explicit fixed multiple-voltage DOE comparisons."""
from copy import deepcopy
import hashlib
import json
import math

# Identity guard follows the existing test-wide setting; this is not a
# regulatory output-voltage-performance threshold.
OUTPUT_IDENTITY_TOLERANCE = .20

RULES_VERSION = "multiport-engineering-5"
MAX_PORT_CURRENT_A = 15.0
MAX_PORT_POWER_W = 300.0


def positive(value, label):
    if isinstance(value, bool):
        raise ValueError(label)
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(label) from None
    if not math.isfinite(value) or not 0 < value <= 100000:
        raise ValueError(label)
    return value


def _validate_no_load_acquisition(row, method):
    # Older multiport runs did not freeze a no-load policy or stamp an
    # acquisition method on their records.
    if not isinstance(method, dict) or 'no_load_acquisition_policy' not in method:
        return
    use_long = method.get('use_long_no_load_integration')
    policy = 'standard_long_integration' if use_long else 'ordinary_efficiency'
    seconds = method.get('no_load_integration_s' if use_long else 'ordinary_no_load_integration_s')
    low, high = (300, 3600) if use_long else (1, 120)
    actual = row.get('standard_method')
    if (not isinstance(use_long, bool) or method['no_load_acquisition_policy'] != policy
            or type(seconds) is not int or not low <= seconds <= high
            or row.get('measurement_source') != 'ac_input_only'
            or row.get('measurement_method') != 'integration'
            or not isinstance(actual, dict)
            or actual.get('use_long_no_load_integration') is not use_long
            or actual.get('no_load_acquisition_policy') != policy
            or actual.get('integration_s') != seconds
            or row.get('integration_s') != seconds
            or row.get('measurement_duration_s') != seconds):
        raise ValueError('多口空载积分时间或采集策略与冻结方法不一致')


def build_multiport_plan(product, standard_ids, catalogue):
    from .energy_multi import selected_ids
    ids = selected_ids(standard_ids, catalogue)
    p = deepcopy(product)
    power = positive(p.get('rated_power_w'), '整机总额定功率必须为正数')
    ports = p.get('ports')
    if not isinstance(ports, list) or not 2 <= len(ports) <= 4:
        raise ValueError('多口产品需要2至4个端口')
    by_id = {}
    for port in ports:
        if not isinstance(port, dict):
            raise ValueError('端口必须是对象')
        if port.get('output_type', 'adjustable') not in ('fixed','adjustable'):
            raise ValueError('端口输出类型无效')
        pid = port.get('id')
        if pid not in ('port1', 'port2', 'port3', 'port4') or pid in by_id:
            raise ValueError('端口ID必须唯一且为port1至port4')
        positive(port.get('rated_voltage_v'), '端口额定电压无效')
        positive(port.get('rated_current_a'), '端口额定电流无效')
        if float(port['rated_current_a']) > MAX_PORT_CURRENT_A:
            raise ValueError('端口额定电流超过台架15A上限')
        if float(port['rated_voltage_v']) * float(port['rated_current_a']) > MAX_PORT_POWER_W:
            raise ValueError('端口额定功率超过台架300W上限')
        by_id[pid] = port
    from .energy_multiport_cn import CN_PREFIX, CN_MULTI_POLICY, cn_combinations
    generated = cn_combinations(p) if any(s.startswith(CN_PREFIX) for s in ids) else []
    from .energy_multiport_eu import EU_ID, EU_POLICY, eu_combinations
    eu_generated, eu_method = eu_combinations(p) if EU_ID in ids else ([], {})
    combinations = p.get('output_combinations', [])
    if not isinstance(combinations, list) or not combinations and not generated and not eu_generated:
        raise ValueError('必须声明输出组合')
    if any(isinstance(c,dict) and str(c.get('id','')).startswith(('cn:', 'eu:')) for c in combinations):
        raise ValueError('cn:/eu:组合ID为标准自动生成保留前缀')
    combinations = deepcopy(combinations) + generated + eu_generated
    points, signatures, combination_ids = [], {}, set()
    standards = [deepcopy(s) for s in catalogue if s['id'] in ids]
    if len(combinations)>100:
        raise ValueError('输出组合最多100组')
    for combination in combinations:
        if not isinstance(combination,dict) or not isinstance(combination.get('ports'),list):
            raise ValueError('输出组合必须包含端口列表')
        cid = combination.get('id')
        if not isinstance(cid, str) or not cid or cid in combination_ids:
            raise ValueError('组合ID必须唯一')
        combination_ids.add(cid)
        outputs, seen = [], set()
        for output in combination.get('ports', []):
            if not isinstance(output,dict):
                raise ValueError('组合端口必须是对象')
            pid = output.get('port_id')
            if pid not in by_id or pid in seen:
                raise ValueError('组合端口无效或重复')
            seen.add(pid)
            v = positive(output.get('voltage_v'), '组合电压无效')
            i = positive(output.get('current_a'), '组合电流无效')
            if v > float(by_id[pid]['rated_voltage_v']) or i > float(by_id[pid]['rated_current_a']):
                raise ValueError('组合超出端口额定值')
            if by_id[pid].get('output_type') == 'fixed' and v != float(by_id[pid]['rated_voltage_v']):
                raise ValueError('固定输出组合电压必须等于端口铭牌电压')
            if i > MAX_PORT_CURRENT_A or v * i > MAX_PORT_POWER_W:
                raise ValueError('组合超出台架单口15A/300W上限')
            outputs.append(dict(port_id=pid, voltage=v, reference_current=i))
        if not outputs:
            raise ValueError('组合不能为空')
        total = sum(o['voltage'] * o['reference_current'] for o in outputs)
        derating = min(1.0, power / total)
        for standard in standards:
            domestic = standard['id'].startswith(CN_PREFIX)
            if combination.get('cn_generated') and not domestic or domestic and generated and not combination.get('cn_generated'):
                continue
            if combination.get('eu_generated') and standard['id'] != EU_ID or standard['id'] == EU_ID and eu_generated and not combination.get('eu_generated'):
                continue
            for ac in standard.get('required_acs', [standard['required_ac']]):
                for percent in combination.get('load_percents', (100, 75, 50, 25)):
                    channels = [dict(o, current=o['reference_current'] * derating * percent / 100) for o in sorted(outputs, key=lambda o:o['port_id'])]
                    condition = dict(ac_v=ac['voltage'], ac_f=ac['frequency'], load_percent=percent, ports=channels, measurement_kind='active')
                    signature = json.dumps(condition, sort_keys=True)
                    if signature in signatures:
                        if cid not in signatures[signature]['combination_ids']:
                            signatures[signature]['combination_ids'].append(cid)
                        continue
                    point = dict(condition, point_id='mp:'+hashlib.sha256(signature.encode()).hexdigest()[:24], combination_id=cid, combination_ids=[cid], derating_factor=derating, reference_power=total*derating, current_tolerance_fraction=.01 if percent == 10 else .02, required_measurements=['pin','ports','pf'])
                    signatures[signature] = point
                    points.append(point)
    for ac_v, ac_f in sorted({(ac['voltage'], ac['frequency']) for s in standards
                             for ac in s.get('required_acs', [s['required_ac']])}):
        points.append(dict(point_id=f'mp:no_load:{ac_v}:{ac_f}', ac_v=ac_v, ac_f=ac_f, measurement_kind='no_load', load_percent=0, ports=[dict(port_id=pid, current=0) for pid in sorted(by_id)], all_ports_no_load=True, required_measurements=['pin','no_load_connection']))
    return dict(schema_version=3, rules_version=RULES_VERSION, product=p, standard_ids=ids, standards=standards, standard={'id':'multiport','name':'多口工程测量'}, points=points, groups=[], warnings=['仅已覆盖类别给出研发门限比对；国内多口按用户参考表，完整法规未评估'], method_limitations=['各口独立测量，总输出功率为各口同窗口时间加权功率之和，输入功率仅测一次。'], regulatory_status='engineering_only', cn_multiport_policy=deepcopy(CN_MULTI_POLICY) if generated else None, cn_combination_ids=[c['id'] for c in generated], eu_multiport_policy=deepcopy(EU_POLICY) if EU_ID in ids else None, eu_multiport_method=deepcopy(eu_method))



def doe_multiple_voltage_limit(power):
    """10 CFR 430.32(w)(1)(ii), separate multiple-voltage EPS category."""
    if power <= 1:
        return .497 * power + .067
    if power <= 49:
        return .075 * math.log(power) + .561
    return .860


def assess_multiport(records, product, standard_ids, catalogue):
    from .energy_efficiency import _check, _status
    plan = build_multiport_plan(product, standard_ids, catalogue)
    result = dict(plan, status='incomplete', threshold_status='incomplete', compliance_status='not_assessed', checks=[], assessments=[], missing_points=[], invalid_records=[])
    expected = {p['point_id']:p for p in plan['points']}
    measured = {}
    metas = []
    for row in records if isinstance(records,(list,tuple)) else []:
        if not isinstance(row,dict):
            result['invalid_records'].append(dict(reason='记录非对象')); continue
        pid = row.get('point_id')
        try:
            if pid not in expected or pid in measured:
                raise ValueError('未知或重复测点')
            point = expected[pid]
            meta = row.get('energy_efficiency_meta')
            if not isinstance(meta,dict) or meta.get('schema_version')!=3 or meta.get('rules_version')!=RULES_VERSION or meta.get('product')!=product or meta.get('standard_ids')!=plan['standard_ids']:
                raise ValueError('缺少一致冻结元数据')
            if any(meta.get(key) != plan[key] for key in plan):
                raise ValueError('冻结计划或标准元数据与规则不一致')
            if not meta.get('run_id') or row.get('run_id')!=meta['run_id'] or row.get('task_id')!=meta['run_id']:
                raise ValueError('运行身份不一致')
            metas.append(json.dumps(meta,sort_keys=True,allow_nan=False))
            if row.get('plan_point')!=point or row.get('ac_v')!=point['ac_v'] or row.get('ac_f')!=point['ac_f']:
                raise ValueError('测量与冻结计划不一致')
            if row.get('measurement_status') != 'valid':
                raise ValueError('测量未成功')
            quality = row.get('quality')
            if row.get('valid') is False or row.get('converged') is False or row.get('error') or row.get('error_reason') or row.get('failure_reason') or quality is False or isinstance(quality,dict) and (quality.get('ok') is False or quality.get('valid') is False):
                raise ValueError('采集未收敛或质量失败')
            pin = positive(row.get('pin'),'输入有功功率无效') if point['measurement_kind']=='active' else finite_nonnegative(row.get('pin'),'空载输入无效')
            if point['measurement_kind']=='no_load':
                _validate_no_load_acquisition(row, meta.get('method'))
                connection = row.get('no_load_connection',{}).get('ports',{})
                if set(connection)!={p['id'] for p in product['ports']} or any(not isinstance(v,dict) or v.get('verified') is not True for v in connection.values()):
                    raise ValueError('缺少全部端口断载核验')
                value = dict(pin=pin)
            else:
                channels = row.get('ports')
                if not isinstance(channels,list) or len(channels)!=len(point['ports']):
                    raise ValueError('缺少端口独立测量')
                by_id={c['port_id']:c for c in channels}
                if len(by_id)!=len(channels) or set(by_id)!={p['port_id'] for p in point['ports']}:
                    raise ValueError('端口集合不一致')
                pout=0
                power_available = ['power' in c for c in channels]
                if any(power_available) and not all(power_available):
                    raise ValueError('各口时间加权功率字段不完整')
                measured_channels=[]
                for target in point['ports']:
                    channel=by_id[target['port_id']]
                    v=positive(channel.get('voltage'),'端口实测电压无效')
                    i=finite_nonnegative(channel.get('current'),'端口实测电流无效')
                    if abs(i-target['current']) > point['current_tolerance_fraction']*target['reference_current']*point['derating_factor'] + 1e-9:
                        raise ValueError('端口电流偏离计划超过额定降额电流容差')
                    if abs(v-target['voltage']) > OUTPUT_IDENTITY_TOLERANCE*target['voltage']:
                        raise ValueError('端口实测电压偏离计划超过20%身份守卫')
                    watts = finite_nonnegative(channel['power'],'端口时间加权功率无效') if all(power_available) else v*i
                    pout += watts
                    measured_channels.append(dict(port_id=target['port_id'], voltage=v,current=i,power=watts))
                if all(power_available) and row.get('pout') is not None and not math.isclose(finite_nonnegative(row['pout'],'整机输出功率无效'),pout,rel_tol=1e-6,abs_tol=1e-6):
                    raise ValueError('总Pout与各口同窗口功率之和不一致')
                if pout>pin:
                    raise ValueError('总输出功率超过输入功率')
                pf=finite_nonnegative(row.get('pf'),'输入PF无效')
                if pf>1:
                    raise ValueError('PF超过1')
                value=dict(pin=pin,pout=pout,efficiency=pout/pin*100,pf=pf,ports=measured_channels,power_basis='time_weighted_mean_vi' if all(power_available) else 'legacy_mean_v_times_mean_i')
            measured[pid]=value
        except (ValueError,TypeError,KeyError,AttributeError) as error:
            result['invalid_records'].append(dict(point_id=pid,reason=str(error)))
    if len(set(metas))>1:
        result['invalid_records'].append(dict(reason='冻结上下文不一致，禁止混合运行'))
    result['missing_points']=[dict(point_id=pid,reason='缺少有效记录') for pid in expected if pid not in measured]
    complete=not result['invalid_records'] and not result['missing_points']
    fixed=all(p.get('output_type')=='fixed' for p in product['ports'])
    all_ids={p['id'] for p in product['ports']}
    # Different simultaneous voltages distinguish this category from a multi-bus single-voltage EPS.
    nameplates = {p['id']: p for p in product['ports']}
    category=(product.get('regulatory_category')=='multiple_voltage' and fixed and
              all({p['port_id'] for p in c['ports']}==all_ids and len({float(p['voltage_v']) for p in c['ports']})>1 and
                  all(float(p['current_a']) == float(nameplates[p['port_id']]['rated_current_a']) for p in c['ports'])
                  for c in product['output_combinations']))
    for sid in plan['standard_ids']:
        supported=sid=='doe_level_vi' and category
        child=dict(standard_id=sid,status='incomplete',threshold_status='incomplete',compliance_status='not_assessed',checks=[])
        if sid.startswith('cn_gb20943_2025_grade'):
            from .energy_multiport_cn import assess_cn_multiport
            child = assess_cn_multiport(sid, plan, measured, complete)
        elif sid == 'eu_2025_2052':
            from .energy_multiport_eu import assess_eu_multiport
            child = assess_eu_multiport(plan, measured, complete)
        elif not supported:
            if sid == 'doe_level_vii':
                child['reason']='DOE VII用户参考表未给出多口分类门限；已保留双AC组合测量，不能套用DOE VI多电压门限判定VII'
            elif sid == 'doe_level_vi':
                child['reason']='DOE自适应多口需完整最高/最低铭牌档位及每口最低档2A特殊参考；当前非固定多电压类别覆盖未实现，不套用单口门限'
            else:
                child['reason']='此多口法规类别及完整测试方法尚未实现，不等于法规不适用或没有要求'
        else:
            limit=doe_multiple_voltage_limit(float(product['rated_power_w']))*100
            combinations={}
            for point in plan['points']:
                if point['measurement_kind']=='active' and point['ac_v']==115 and point['ac_f']==60:
                    for cid in point['combination_ids']:
                        combinations.setdefault(cid,[]).append(point)
            for cid,points in combinations.items():
                values=[measured.get(p['point_id'],{}).get('efficiency') for p in points]
                avg=sum(values)/4 if len(values)==4 and all(v is not None for v in values) else None
                child['checks'].append(_check('avg:'+cid,'DOE多电压组合'+cid+'平均效率',avg,limit,'%'))
            no_load=[p for p in plan['points'] if p['measurement_kind']=='no_load' and p['ac_v']==115 and p['ac_f']==60]
            for point in no_load:
                child['checks'].append(_check('no_load','整机全端口空载功率',measured.get(point['point_id'],{}).get('pin'),.3,'W','<='))
            child['status']=child['threshold_status']=_status(child['checks']) if complete else 'incomplete'
            child['reason']='DOE固定多电压EPS研发门限比对；PF仅记录，无此类别PF门限；完整方法/认证未评估'
        result['assessments'].append(child)
        result['checks'].extend(child['checks'])
    statuses=[c['status'] for c in result['assessments']]
    applicable=[s for s in statuses if s!='not_applicable']
    status='not_applicable' if not applicable else 'fail' if 'fail' in applicable else 'incomplete' if 'incomplete' in applicable or not complete else 'pass'
    result.update(status=status,threshold_status=status,reason='按标准独立判定；完整法规符合性未评估',measured_points=measured)
    return result


def finite_nonnegative(value,label):
    if isinstance(value,bool):
        raise ValueError(label)
    try:
        value=float(value)
    except (TypeError,ValueError):
        raise ValueError(label) from None
    if not math.isfinite(value) or value<0:
        raise ValueError(label)
    return value
