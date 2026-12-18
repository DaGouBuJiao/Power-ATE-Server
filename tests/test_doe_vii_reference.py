from copy import deepcopy
import pytest
from src.domain import doe_vii_reference as vii
from src.domain.energy_efficiency import build_energy_efficiency_plan, assess_energy_efficiency, list_energy_efficiency_standards
from tests.unit.test_energy_efficiency_rules import fixed, pd, measurements
from src.core.efficiency_judge import _DEFAULT_THRESHOLDS, _pw

@pytest.mark.parametrize("power", [.1, 1, 1.001, 49, 49.001, 250, 251])
@pytest.mark.parametrize("low", [True, False])
def test_workbook_thresholds(power, low):
    assert vii.average_limit(power, low) == pytest.approx(_pw(power, _DEFAULT_THRESHOLDS['doe_eff']['low' if low else 'high']))
    assert vii.no_load_limit(power) == (.075 if power <= 49 else .15)

def test_dual_ac_and_missing_ac_incomplete():
    product = fixed()
    plan = build_energy_efficiency_plan(product, [vii.ID])
    assert len({p['point_id'] for p in plan['points']}) == len(plan['points']) == 10
    rows = measurements(plan)
    assert assess_energy_efficiency(rows, product, [vii.ID])['status'] == 'pass'
    assert assess_energy_efficiency([r for r in rows if r['ac_v'] == 115], product, [vii.ID])['status'] == 'incomplete'
    for group in plan['groups']:
        point = next(p for p in plan['points'] if p['point_id'] == group['no_load_point_id'])
        assert point['ac_v'] == group['ac_v']

def test_six_volt_small_current_and_no_two_amp_exception():
    plan = build_energy_efficiency_plan(fixed(6, .1), [vii.ID])
    assert all(g['low_voltage'] for g in plan['groups'])
    plan = build_energy_efficiency_plan(pd(), [vii.ID])
    assert all(g['reference_current'] == 3 for g in plan['groups'] if g['voltage'] == 5)
    assert {p['load_percent'] for p in plan['points']} == {0,25,50,75,100}

def test_vi_identity_and_original_revision_stay_intact():
    catalog = {s['id']: s for s in list_energy_efficiency_standards()}
    assert 'selectable' not in catalog['doe_level_vi']
    assert catalog[vii.ID]['source_status'] == 'user_reference_workbook'
    plan = build_energy_efficiency_plan(pd(), ['doe_level_vi'])
    assert plan['rules_version'] == '2026-10-29.2'
    assert all(g['reference_current'] == 2 for g in plan['groups'] if g['voltage'] == 5)
    assert {p['ac_v'] for p in plan['points']} == {115}
    assert plan['standard']['id'] == 'doe_level_vi'


def test_middle_nameplate_profile_failure_is_not_omitted():
    product = pd()
    product['output_profiles'].insert(1, dict(voltage=9, current=3))
    plan = build_energy_efficiency_plan(product, [vii.ID])
    assert len(plan['points']) == 26
    assert {(g['ac_v'], g['voltage']) for g in plan['groups']} == {(ac, v) for ac in (115, 230) for v in (5,9,20)}
    rows = measurements(plan)
    # This fixture's no-load proof is fixed-output; omit those checks to focus
    # on an explicit failing middle active group, which must dominate incomplete.
    for row in rows:
        if row['vout'] == 9:
            row['pin'] = row['pout'] / .5
    result = assess_energy_efficiency(rows, product, [vii.ID])
    assert result['status'] == 'fail'
    averages = [c for c in result['checks'] if c['id'] == 'average_efficiency']
    assert sum(c['status'] == 'fail' for c in averages) == 2
    assert sum(c['status'] == 'pass' for c in averages) == 4
