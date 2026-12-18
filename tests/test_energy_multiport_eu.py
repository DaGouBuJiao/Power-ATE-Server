import copy
import math
import pytest

from src.domain.energy_efficiency import build_energy_efficiency_plan
from src.domain.energy_multiport_eu import eu_average_limit, eu_light_limit
from src.services.energy_efficiency import prepare_energy_efficiency, assess_saved_records
from tests.test_energy_multiport_cn import acquire


def product():
    return dict(output_type='multiport', regulatory_category='multiple_voltage', rated_power_w=100,
                ports=[dict(id=pid, output_type='adjustable', rated_voltage_v=20, rated_current_a=5,
                            measurement_point='port', output_cable_supplied=False,
                            output_profiles=[dict(voltage=5, current=3), dict(voltage=9, current=3),
                                             dict(voltage=15, current=3), dict(voltage=20, current=5)])
                       for pid in ('port1', 'port2')], output_combinations=[])


def test_true_profiles_low_two_amp_average_and_three_amp_light_are_separate():
    plan = build_energy_efficiency_plan(product(), ['eu_2025_2052'])
    assert len(plan['points']) == 11
    groups = {cid: [p for p in plan['points'] if cid in p.get('combination_ids', [])]
              for cid in ('eu:minimum', 'eu:maximum', 'eu:minimum:light', 'eu:maximum:light')}
    assert [p['load_percent'] for p in groups['eu:minimum']] == [100, 75, 50, 25]
    assert groups['eu:minimum'][0]['ports'][0]['current'] == 2
    assert groups['eu:minimum'][0]['reference_power'] == 20
    assert groups['eu:minimum:light'][0]['ports'][0]['current'] == pytest.approx(.3)
    assert groups['eu:minimum:light'][0]['reference_power'] == 30
    assert groups['eu:maximum'][0]['derating_factor'] == .5
    assert groups['eu:maximum'][0]['ports'][0]['current'] == 2.5
    assert groups['eu:maximum'][0]['reference_power'] == 100
    assert plan['points'][-1]['all_ports_no_load']


def test_eu_multiport_can_pass_actual_efficiency_measures_without_claiming_certification():
    _, rows = acquire(product(), ['eu_2025_2052'])
    result = assess_saved_records(rows)
    assert result['status'] == 'pass', result
    assert result['compliance_status'] == 'not_assessed'
    checks = {c['id']: c for c in result['checks']}
    assert checks['avg:eu:minimum']['limit'] == pytest.approx((.078*math.log(20)-.0013*20+.64)*100)
    assert checks['light:eu:minimum']['limit'] == pytest.approx((.078*math.log(30)-.0013*30+.54)*100)
    assert checks['avg:eu:maximum']['limit'] == 88
    assert checks['light:eu:maximum']['limit'] == 78
    assert checks['no_load']['limit'] == pytest.approx(.1)  # Two adaptive outputs, low reference 20 W.
    assert checks['avg:eu:maximum']['value'] < 93  # Mandatory per-port cable correction.


def test_failed_light_point_not_hidden_in_four_point_average():
    _, rows = acquire(product(), ['eu_2025_2052'])
    light = next(r for r in rows if r['combination_id'] == 'eu:minimum:light')
    light['pin'] *= 2
    result = assess_saved_records(rows)
    assert result['status'] == 'fail'
    assert next(c for c in result['checks'] if c['id'] == 'light:eu:minimum')['status'] == 'fail'
    assert next(c for c in result['checks'] if c['id'] == 'avg:eu:minimum')['status'] == 'pass'


@pytest.mark.parametrize('mutation', ['missing_profiles', 'one_high_profile', 'cable_end', 'category_unknown'])
def test_unknown_physical_information_never_becomes_eu_pass(mutation):
    p = product()
    if mutation == 'missing_profiles':
        p['ports'][0].pop('output_profiles')
    elif mutation == 'one_high_profile':
        p['ports'][0]['output_profiles'] = [dict(voltage=20, current=5)]
    elif mutation == 'cable_end':
        p['ports'][0]['measurement_point'] = 'cable_end'
    else:
        p.pop('regulatory_category')
    p['output_combinations'] = [dict(id='manual', ports=[dict(port_id='port1', voltage_v=20, current_a=5)])]
    _, rows = acquire(p, ['eu_2025_2052'])
    assert assess_saved_records(rows)['status'] == 'incomplete'


def test_no_light_when_nameplate_power_is_at_most_ten_watts():
    p = product()
    p['rated_power_w'] = 10
    for port in p['ports']:
        port.update(rated_voltage_v=9, rated_current_a=.5,
                    output_profiles=[dict(voltage=5, current=.5), dict(voltage=9, current=.5)])
    plan = build_energy_efficiency_plan(p, ['eu_2025_2052'])
    assert not any(point['load_percent'] == 10 for point in plan['points'])
    assert eu_light_limit(10, True) is None


def test_specific_low_reference_and_shared_capacity_conflict_remains_explicit():
    p = product()
    p['rated_power_w'] = 20
    _, rows = acquire(p, ['eu_2025_2052'])
    result = assess_saved_records(rows)
    assert result['status'] == 'incomplete'
    assert '2A' in result['assessments'][0]['reason']


def test_partial_port_power_and_bad_quality_do_not_pass():
    _, rows = acquire(product(), ['eu_2025_2052'])
    bad = copy.deepcopy(rows)
    bad[0]['ports'][0].pop('power')
    assert assess_saved_records(bad)['status'] == 'incomplete'
    rows[0]['converged'] = False
    assert assess_saved_records(rows)['status'] == 'incomplete'


@pytest.mark.parametrize('voltage', [4.5, 49])
def test_launch_rejects_pd_voltage_outside_hardware_before_io(voltage):
    p = product()
    p['ports'][0].update(rated_voltage_v=voltage, rated_current_a=1,
                         output_profiles=[dict(voltage=voltage, current=1), dict(voltage=voltage-.1, current=1)])
    with pytest.raises(ValueError, match='台架范围'):
        prepare_energy_efficiency(dict(product=p, standard_ids=['eu_2025_2052']))


def test_eu_multiple_voltage_formula_is_not_single_port_formula():
    assert eu_average_limit(1) == pytest.approx(.564)
    assert eu_average_limit(49) == pytest.approx(.078*math.log(49)-.0013*49+.64)
    assert eu_average_limit(50) == .88
