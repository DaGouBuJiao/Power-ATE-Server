import copy
import math
import pytest
from openpyxl import Workbook
from src.domain.energy_efficiency import assess_energy_efficiency
from src.domain.energy_multiport import doe_multiple_voltage_limit
from src.services.energy_efficiency import prepare_energy_efficiency,freeze_run_context,enrich_energy_record,assess_saved_records
from src.report.energy_efficiency import append_energy_worksheets


def fixed_product():
    return dict(output_type='multiport',regulatory_category='multiple_voltage',rated_power_w=60,ports=[dict(id='port1',output_type='fixed',rated_voltage_v=20,rated_current_a=3),dict(id='port2',output_type='fixed',rated_voltage_v=10,rated_current_a=3)],output_combinations=[dict(id='both',ports=[dict(port_id='port1',voltage_v=20,current_a=3),dict(port_id='port2',voltage_v=10,current_a=3)])])


def no_load_acquisition(method):
    use_long = method['use_long_no_load_integration']
    seconds = method['no_load_integration_s' if use_long else 'ordinary_no_load_integration_s']
    return dict(measurement_source='ac_input_only', measurement_method='integration',
                integration_s=seconds, measurement_duration_s=seconds,
                standard_method=dict(use_long_no_load_integration=use_long, integration_s=seconds,
                                     no_load_acquisition_policy=method['no_load_acquisition_policy']))


def run_records(ids=None, product=None, **options):
    config,plan=prepare_energy_efficiency(dict(product=product or fixed_product(),standard_ids=ids or ['doe_level_vi'],use_warmup=False,**options))
    context=freeze_run_context('run1',config)
    rows=[]
    for number,point in context['points'].items():
        row=dict(n=int(number),ac_v=point['ac_v'],ac_f=point['ac_f'],measurement_status='valid',pf=.95)
        if point['measurement_kind']=='active':
            row['ports']=[dict(port_id=c['port_id'],voltage=c['voltage'],current=c['current']) for c in point['ports']]
            row['pin']=sum(c['voltage']*c['current'] for c in row['ports'])/.9
        else:
            row.update(pin=.1,no_load_connection=dict(ports={p['id']:dict(verified=True) for p in config['product']['ports']}))
            row.update(no_load_acquisition(context['meta']['method']))
        rows.append(enrich_energy_record(row,context))
    return config,rows


@pytest.mark.parametrize('long_window', [True, False])
def test_frozen_no_load_method_rejects_window_substitution(long_window):
    _, rows = run_records(use_long_no_load_integration=long_window, integ_wait=20)
    assert assess_saved_records(rows)['status'] == 'pass'
    record = rows[-1]
    competing_window = 20 if long_window else 300
    record.update(integration_s=competing_window, measurement_duration_s=competing_window)
    record['standard_method']['integration_s'] = competing_window
    result = assess_saved_records(rows)
    assert result['status'] == 'incomplete'
    assert '采集策略与冻结方法不一致' in result['invalid_records'][0]['reason']


def test_legacy_no_load_record_still_assessed_without_new_method_fields():
    _, rows = run_records()
    for row in rows:
        method = row['energy_efficiency_meta']['method']
        method.pop('use_long_no_load_integration')
        method.pop('no_load_acquisition_policy')
    for key in ('integration_s', 'measurement_duration_s', 'standard_method'):
        rows[-1].pop(key)
    assert assess_saved_records(rows)['status'] == 'pass'

def test_cable_drop_is_not_a_fake_voltage_failure_or_nominal_power():
    _,rows=run_records()
    for row in rows:
        if row['plan_point']['measurement_kind']=='active':
            for channel in row['ports']:
                channel['voltage']*=.88
            row['pin']=sum(c['voltage']*c['current'] for c in row['ports'])/.9
    result=assess_saved_records(rows)
    assert not result['invalid_records']
    assert result['status']=='pass'


def test_doe_multiple_voltage_pass_uses_sum_vi_and_once_pin():
    config,rows=run_records()
    result=assess_saved_records(rows)
    assert result['status']=='pass',result
    assert result['compliance_status']=='not_assessed'
    assert result['metadata']['method']['use_warmup'] is False
    assert any('跳过满载预热' in note for note in result['method_limitations'])
    assert all(any('跳过满载预热' in note for note in item['method_limitations'])
               for item in result['assessments'])
    assert result['checks'][0]['value']==pytest.approx(90)
    assert result['checks'][0]['limit']==86
    rows[0]['pout']=999999 # redundant summary cannot influence sum(VI)
    assert assess_saved_records(rows)['status']=='pass'


@pytest.mark.parametrize('power,limit',[(1,.564),(49,.075*math.log(49)+.561),(49.01,.86)])
def test_doe_category_boundaries(power,limit):
    assert doe_multiple_voltage_limit(power)==pytest.approx(limit)


@pytest.mark.parametrize('damage', ['missing','duplicate','nan','mixed_run','snapshot','off_missing','off_false','failed','missing_pf'])
def test_bad_evidence_never_passes(damage):
    _,rows=run_records()
    if damage=='missing': rows.pop(0)
    elif damage=='duplicate': rows.append(copy.deepcopy(rows[0]))
    elif damage=='nan': rows[0]['ports'][0]['current']=float('nan')
    elif damage=='mixed_run': rows[0]['run_id']='other'
    elif damage=='snapshot': rows[0]['plan_point']['ports'][0]['voltage']=19
    elif damage=='off_missing': rows[-1]['no_load_connection']['ports'].pop('port1')
    elif damage=='off_false': rows[-1]['no_load_connection']['ports']['port1']['verified']=False
    elif damage=='failed': rows[0]['measurement_status']='failed'
    elif damage=='missing_pf': rows[0].pop('pf')
    assert assess_saved_records(rows)['status']=='incomplete'


def test_fail_and_unknown_standard_are_independent():
    _,rows=run_records(['doe_level_vi','eu_2019_1782'])
    for row in rows:
        if row['measurement_kind']=='active':row['pin']*=2
    result=assess_saved_records(rows)
    by_id={a['standard_id']:a for a in result['assessments']}
    assert by_id['doe_level_vi']['status']=='fail'
    assert by_id['eu_2019_1782']['status']=='incomplete'
    assert result['status']=='fail'
    book = Workbook()
    append_energy_worksheets(book, rows, result)
    report = list(book['七级能效测试'].values)
    assert any('DOE Level VI' in (standard or '') and '所测门限不通过' in outcome
               for _, standard, outcome in report)
    assert any('2019/1782' in (standard or '') and '数据不完整' in outcome
               for _, standard, outcome in report)


def test_freeze_and_report_show_multiport_measurements_and_limits():
    config,rows=run_records()
    original=copy.deepcopy(rows[0]['energy_efficiency_meta'])
    config['product']['rated_power_w']=10
    assert rows[0]['energy_efficiency_meta']==original
    result=assess_saved_records(rows)
    book=Workbook()
    book.remove(book.active)
    append_energy_worksheets(book,rows,result)
    assert book.sheetnames == ['七级能效测试']
    sheet = book.active
    assert tuple(cell.value for cell in sheet[1]) == ('测试项目', '判定标准', '判定结果')
    values = list(sheet.values)[1:]
    average = next((standard, outcome) for item, standard, outcome in values if '平均效率' in item)
    assert '86%' in average[0].replace(' ', '')
    assert '90%' in average[1].replace(' ', '') and '所测门限通过' in average[1]
    no_load = next((standard, outcome) for item, standard, outcome in values if '整机全端口空载' in item)
    assert '0.3W' in no_load[0].replace(' ', '')
    assert '0.1W' in no_load[1].replace(' ', '') and '所测门限通过' in no_load[1]
    text = '\n'.join(str(cell) for row in values for cell in row)
    assert '115V' in text.replace(' ', '') and '60Hz' in text.replace(' ', '')
    assert 'port1' in text and 'port2' in text
    assert '记录[1].ports.' not in text and '各端口实测V/I' not in text


def test_old_rule_version_cannot_be_rejudged():
    _,rows=run_records()
    for row in rows:row['energy_efficiency_meta']['rules_version']='old'
    assert assess_saved_records(rows)['status']=='incomplete'


def test_duplicate_physical_combination_keeps_each_criterion():
    product = fixed_product()
    product['output_combinations'].append(copy.deepcopy(product['output_combinations'][0]))
    product['output_combinations'][1]['id'] = 'same_physics'
    config, rows = run_records(product=product)
    assert len(rows) == 5
    assert config['energy_efficiency_points']['1']['combination_ids'] == ['both','same_physics']
    result = assess_saved_records(rows)
    assert result['status'] == 'pass'
    assert {c['id'] for c in result['checks']} == {'avg:both','avg:same_physics','no_load'}


@pytest.mark.parametrize('change', ['meta_points','meta_standards','meta_rules','record_type'])
def test_consistent_tampering_cannot_bypass_canonical_plan(change):
    _, rows = run_records()
    for row in rows:
        if change=='meta_points': row['energy_efficiency_meta']['points'][0]['ports'][0]['current'] = .001
        elif change=='meta_standards': row['energy_efficiency_meta']['standards'][0]['name'] = 'changed'
        elif change=='meta_rules': row['energy_efficiency_meta']['rules_version'] = 'future'
        elif change=='record_type': row['record_type'] = 'efficiency'
    assert assess_saved_records(rows)['status'] == 'incomplete'


def test_config_points_cannot_change_at_freeze():
    config,_ = prepare_energy_efficiency(dict(product=fixed_product(), standard_ids=['doe_level_vi']))
    config['energy_efficiency_points']['1']['ports'][0]['current'] = .001
    with pytest.raises(ValueError, match='冻结计划'):
        freeze_run_context('run1', config)


def test_lower_reference_current_does_not_masquerade_as_doe_full_load():
    product = fixed_product()
    product['output_combinations'][0]['ports'][0]['current_a'] = 1
    _, rows = run_records(product=product)
    assert assess_saved_records(rows)['status'] == 'incomplete'
