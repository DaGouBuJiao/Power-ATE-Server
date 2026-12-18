from src.domain.energy_efficiency import build_energy_efficiency_plan, assess_energy_efficiency


def product():
    return dict(output_type='multiport', rated_power_w=60, ports=[dict(id=p, rated_voltage_v=20, rated_current_a=3) for p in ('port1','port2')], output_combinations=[dict(id='both', ports=[dict(port_id=p, voltage_v=20,current_a=3) for p in ('port1','port2')])])


def test_shared_rating_derates_and_all_ports_no_load():
    p = build_energy_efficiency_plan(product(), ['doe_level_vi'])
    assert p['schema_version'] == 3
    assert p['points'][0]['derating_factor'] == .5
    assert sum(c['voltage']*c['current'] for c in p['points'][0]['ports']) == 60
    assert p['points'][-1]['all_ports_no_load']
    assert len(p['points'][-1]['ports']) == 2
    assert assess_energy_efficiency([], product(), ['doe_level_vi'])['status'] == 'incomplete'


def test_duplicate_physical_combinations_deduplicate():
    p = product()
    p['output_combinations'].append(dict(p['output_combinations'][0], id='same'))
    assert len(build_energy_efficiency_plan(p,['doe_level_vi'])['points']) == 5

import pytest


@pytest.mark.parametrize('voltage,current', [(10,30),(21,15),(48,7)])
def test_instrument_limits_reject_before_any_io(voltage,current):
    p=product()
    p['ports'][0].update(rated_voltage_v=voltage,rated_current_a=current)
    with pytest.raises(ValueError,match='15A|300W'):
        build_energy_efficiency_plan(p,['doe_level_vi'])
