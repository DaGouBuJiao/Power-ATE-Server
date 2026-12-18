"""Independent GB workbook oracle and multiport dynamic-power regressions."""
import copy
import pytest
from src.domain.energy_efficiency import build_energy_efficiency_plan
from src.services.energy_efficiency import prepare_energy_efficiency,freeze_run_context,enrich_energy_record,assess_saved_records
from tests.test_energy_multiport_service import no_load_acquisition, run_records


def cn_product():
    ports=[]
    for n,power in enumerate((100,100,30,30),1):
        rows=[dict(voltage=5,current=3),dict(voltage=9,current=3),dict(voltage=15,current=3 if power==100 else 2),dict(voltage=20,current=power/20)]
        ports.append(dict(id='port'+str(n),output_type='adjustable',rated_voltage_v=20,rated_current_a=5 if power==100 else 3,output_profiles=rows,measurement_point='cable_end',output_cable_supplied=True))
    return dict(output_type='multiport',rated_power_w=100,ports=ports,output_combinations=[])


def acquire(product,ids):
    config,plan=prepare_energy_efficiency(dict(product=product,standard_ids=ids))
    ctx=freeze_run_context('cnrun',config)
    rows=[]
    for n,point in ctx['points'].items():
        row=dict(n=int(n),ac_v=point['ac_v'],ac_f=point['ac_f'],measurement_status='valid',pf=.95)
        if point['measurement_kind']=='active':
            row['ports']=[dict(port_id=p['port_id'],voltage=p['voltage'],current=p['current'],power=p['voltage']*p['current']) for p in point['ports']]
            row['pout']=sum(p['power'] for p in row['ports'])
            row['pin']=row['pout']/.93
        else:
            row.update(pin=.04,no_load_connection=dict(ports={p['id']:dict(verified=True) for p in product['ports']}))
            row.update(no_load_acquisition(ctx['meta']['method']))
        rows.append(enrich_energy_record(row,ctx))
    return config,rows


def test_workbook_100w_four_port_example_and_b2_single_ports():
    plan=build_energy_efficiency_plan(cn_product(),['cn_gb20943_2025_grade1'])
    all_point=next(p for p in plan['points'] if p.get('combination_id')=='cn:all')
    channels={c['port_id']:c for c in all_point['ports']}
    assert channels['port1']['voltage']==15
    assert channels['port3']['voltage']==5
    assert channels['port1']['current']==pytest.approx(100*100/260/15)
    assert channels['port3']['current']==pytest.approx(100*30/260/5)
    assert plan['cn_combination_ids']==['cn:all','cn:single:port1','cn:single:port2']
    assert len(plan['points'])==13
    assert sum(p['voltage']*p['current'] for p in all_point['ports'])==pytest.approx(100)


@pytest.mark.parametrize('grade,eff,noload,pf',[(1,90.5,.075,.93),(2,88.5,.125,None),(3,86,.3,None)])
def test_three_cn_grades_have_own_multiple_output_thresholds(grade,eff,noload,pf):
    _,rows=acquire(cn_product(),['cn_gb20943_2025_grade'+str(grade)])
    result=assess_saved_records(rows)
    assert result['status']=='pass',result
    checks=result['checks']
    assert all(c['limit']==eff for c in checks if c['id'].startswith('avg:'))
    assert next(c for c in checks if c['id']=='no_load')['limit']==noload
    assert len([c for c in checks if c['id'].startswith('pf:')])==(3 if pf else 0)
    assert result['compliance_status']=='not_assessed'


def test_cn_pf_failure_and_missing_profile_are_not_green():
    p=cn_product()
    _,rows=acquire(p,['cn_gb20943_2025_grade1'])
    rows[0]['pf']=.9
    assert assess_saved_records(rows)['status']=='fail'
    p['ports'][0].pop('output_profiles')
    p['output_combinations']=[dict(id='manual',ports=[dict(port_id='port1',voltage_v=20,current_a=5)])]
    _,rows=acquire(p,['cn_gb20943_2025_grade1'])
    assert assess_saved_records(rows)['status']=='incomplete'


def test_time_weighted_port_power_preferred_over_mean_v_times_mean_i():
    _,rows=run_records()
    for row in rows:
        if row['measurement_kind']=='active':
            for port in row['ports']:port['power']=port['voltage']*port['current']*.98
            row['pout']=sum(p['power'] for p in row['ports'])
    result=assess_saved_records(rows)
    assert result['checks'][0]['value']==pytest.approx(88.2)
    assert all(p['power_basis']=='time_weighted_mean_vi' for p in result['measured_points'].values() if 'power_basis' in p)
    rows[0]['pout']+=1
    assert assess_saved_records(rows)['status']=='incomplete'


def test_cn_debug_warmup_opt_out_keeps_the_standard_plan():
    seed = dict(product=cn_product(), standard_ids=['cn_gb20943_2025_grade1'])
    normal, plan = prepare_energy_efficiency(seed)
    debug, debug_plan = prepare_energy_efficiency(dict(seed, use_warmup=False))
    assert normal['use_warmup'] is True and normal['warmup_min_time'] == 1800
    assert debug['use_warmup'] is False
    assert debug_plan == plan
