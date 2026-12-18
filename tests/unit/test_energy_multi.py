"""Multi-standard measurement coverage, provenance, and independent verdicts."""
from copy import deepcopy
from itertools import combinations

import pytest

from src.domain.energy_efficiency import build_energy_efficiency_plan, list_energy_efficiency_standards
from src.services.energy_efficiency import prepare_energy_efficiency, freeze_run_context, enrich_energy_record, assess_saved_records
from src.core.testing.efficiency_plan import build_efficiency_plan

IDS = [item['id'] for item in list_energy_efficiency_standards()]
CN = IDS[:3]
PD = dict(category='external_power_supply', output_type='adjustable', usb_pd_eligible=True,
          output_profiles=[dict(voltage=5, current=3), dict(voltage=9, current=3), dict(voltage=20, current=3.25)],
          measurement_point='usb_receptacle', output_cable_supplied=False)
FIXED = dict(category='external_power_supply', output_type='fixed', rated_output_voltage=12,
             rated_output_current=3.5, measurement_point='cable_end', output_cable_supplied=True)


def acquired(ids=IDS, eta=.99):
    config, plan = prepare_energy_efficiency(dict(product=FIXED, standard_ids=ids))
    context = freeze_run_context('multi-fixture-run', config)
    rows = []
    for number, point in context['points'].items():
        no_load = point['measurement_kind'] == 'no_load'
        pout = None if no_load else 12 * point['current']
        raw = dict(n=int(number), planned_n=int(number), ac_v=point['ac_v'], ac_f=point['ac_f'],
                   pd_v=None, cur=point['current'], iout=None if no_load else point['current'],
                   vout=None if no_load else 12, pout=pout, pin=.02 if no_load else pout / eta,
                   eff=None if no_load else eta * 100, pf=.99, valid=True, measurement_status='ok')
        if no_load:
            raw.update(measurement_source='ac_input_only', measurement_method='integration',
                       integration_s=300, measurement_duration_s=300, no_load_connection={
                           'state': 'operator_confirmed_detached', 'source': 'operator_checkpoint',
                           'checkpoint_kind': 'energy_no_load_detach', 'run_id': 'multi-fixture-run',
                           'checkpoint_id': 'physical-detach-fixture', 'confirmed_at': '2026-11-02T12:00:00+08:00'})
        rows.append(enrich_energy_record(raw, context))
    return config, plan, rows


@pytest.mark.parametrize('count', range(2, len(IDS) + 1))
def test_every_selected_standard_retains_its_own_complete_physical_requirements(count):
    for selection in combinations(IDS, count):
        config, plan = prepare_energy_efficiency(dict(product=PD, standard_ids=list(selection)))
        executed = build_efficiency_plan(config)
        assert len(executed) == sum(point['measurement_kind'] == 'active' for point in plan['points'])
        assert len(plan['points']) == config['total']
        assert len({point['point_id'] for point in plan['points']}) == config['total']
        for sid in selection:
            original = build_energy_efficiency_plan(PD, [sid])
            mapped = {point['standard_point_ids'][sid]: point for point in plan['points'] if sid in point['standard_ids']}
            assert set(mapped) == {point['point_id'] for point in original['points']}
            for point in original['points']:
                shared = mapped[point['point_id']]
                for key in ['ac_v', 'ac_f', 'voltage', 'pd_v', 'current', 'load_percent', 'reference_current', 'measurement_kind']:
                    assert shared[key] == point[key]
        for point, record in zip((p for p in plan['points'] if p['measurement_kind'] == 'active'), executed):
            assert record.ac_v == point['ac_v'] and record.ac_f == point['ac_f']
            assert record.pd_v == point['pd_v'] and record.current == point['current']


def test_identical_conditions_share_acquisition_without_sharing_thresholds():
    _, cn = prepare_energy_efficiency(dict(product=PD, standard_ids=CN))
    assert len(cn['points']) == 9 and cn['source_point_count'] == 27
    assert all(point['standard_ids'] == CN for point in cn['points'])
    _, all_standards = prepare_energy_efficiency(dict(product=PD, standard_ids=IDS))
    assert len(all_standards['points']) == 45 and all_standards['source_point_count'] == 84
    assert {(p['ac_v'], p['ac_f']) for p in all_standards['points']} == {(220, 50), (115, 60), (230, 50)}
    five_volt = [p for p in all_standards['points'] if p['voltage'] == 5 and p['load_percent'] == 100]
    assert {(p['ac_v'], p['current']) for p in five_volt} == {(220, 3), (115, 2), (115, 3), (230, 2), (230, 3)}


def test_complete_frozen_multi_records_are_assessed_per_standard_without_mutation():
    _, _, rows = acquired()
    before = deepcopy(rows)
    result = assess_saved_records(rows)
    assert result['threshold_status'] == 'pass'
    assert len(result['assessments']) == 7
    assert all(item['threshold_status'] == 'pass' for item in result['assessments'])
    assert rows == before


def test_grade_thresholds_are_independent_even_when_every_point_is_shared():
    _, _, rows = acquired(CN, eta=.905)
    result = assess_saved_records(rows)
    statuses = {item['standard']['id']: item['threshold_status'] for item in result['assessments']}
    assert statuses == {CN[0]: 'fail', CN[1]: 'pass', CN[2]: 'pass'}
    assert result['threshold_status'] == 'fail'


def test_ten_percent_can_be_reported_for_current_eu_and_fail_future_eu():
    _, _, rows = acquired(['eu_2019_1782', 'eu_2025_2052'])
    point = next(row for row in rows if row['load_percent'] == 10)
    point['pin'] = point['pout'] / .5
    point['eff'] = 50
    result = assess_saved_records(rows)
    assert [value['threshold_status'] for value in result['assessments']] == ['pass', 'fail']


def test_missing_point_only_makes_its_requiring_standards_incomplete():
    _, _, rows = acquired()
    rows = [row for row in rows if not (row['ac_v'] == 115 and row['load_percent'] == 25)]
    result = assess_saved_records(rows)
    statuses = {value['standard']['id']: value['threshold_status'] for value in result['assessments']}
    assert statuses['doe_level_vi'] == 'incomplete'
    assert statuses['doe_level_vii'] == 'incomplete'
    assert all(value == 'pass' for key, value in statuses.items() if key not in ('doe_level_vi', 'doe_level_vii'))
    assert result['threshold_status'] == 'incomplete'


@pytest.mark.parametrize('mutation', ['run', 'standard', 'point', 'version', 'extra_point'])
def test_tampered_provenance_cannot_be_reconstructed_into_a_pass(mutation):
    _, _, rows = acquired()
    if mutation == 'run': rows[0]['run_id'] = 'another-run'
    if mutation == 'standard': rows[0]['energy_efficiency_meta']['standard_ids'] = IDS[:-1]
    if mutation == 'point': rows[0]['plan_point']['standard_point_ids'] = {}
    if mutation == 'version': rows[0]['energy_efficiency_meta']['standards'][0]['rule_revision'] = 'future'
    if mutation == 'extra_point': rows.append(dict(rows[0], point_id='unknown-point'))
    assert assess_saved_records(rows)['threshold_status'] == 'incomplete'


@pytest.mark.parametrize('ids', [[], [IDS[0], IDS[0]], [IDS[0], 'unknown'], IDS + ['unknown']])
def test_invalid_selection_is_rejected_before_execution(ids):
    with pytest.raises(ValueError): prepare_energy_efficiency(dict(product=FIXED, standard_ids=ids))


def test_modified_explicit_plan_is_rejected_and_ordinary_plans_are_not_affected():
    config, _ = prepare_energy_efficiency(dict(product=PD, standard_ids=IDS))
    config['energy_efficiency_explicit_points'][0]['current'] = 99
    with pytest.raises(ValueError): build_efficiency_plan(config)
    ordinary = dict(vf_groups=[[1, 115, 60]], currents=[1, .5], use_pd=False)
    assert [point.current for point in build_efficiency_plan(ordinary)] == [1, .5]


@pytest.mark.parametrize('power,limit', [(65, None), (74.99, None), (75, .93), (250, .93), (250.01, .95)])
def test_multi_plan_makes_grade_one_pf_visible_only_at_required_rated_point(power, limit):
    product = dict(FIXED, rated_output_voltage=20, rated_output_current=power / 20)
    config, plan = prepare_energy_efficiency(dict(product=product, standard_ids=CN, use_thd_pf=False))
    pf_points = [point for point in plan['points'] if 'power_factor' in point.get('required_measurements', [])]
    assert len(pf_points) == (1 if limit else 0)
    if limit:
        assert config['use_thd_pf'] is True
        assert pf_points[0]['load_percent'] == 100 and pf_points[0]['power_factor_min'] == limit
    assert [point['ac_v'] for point in plan['points'] if point['measurement_kind'] == 'no_load'] == [220]


def test_vii_multi_preserves_independent_versions_and_vi_identity():
    ids = ['doe_level_vi', 'eu_2019_1782', 'doe_level_vii']
    _, plan, rows = acquired(ids)
    assert plan['rules_version'] == '2026-10-29.2'
    versions = {s['id']: s['rule_revision'] for s in plan['standards']}
    assert versions['doe_level_vi'] == '2026-10-29.2'
    assert versions['doe_level_vii'] != versions['doe_level_vi']
    result = assess_saved_records(rows)
    assert result['threshold_status'] == 'pass'
    assert {c['standard']['id']: c['rules_version'] for c in result['assessments']} == versions
    tampered = deepcopy(rows)
    meta = tampered[0]['energy_efficiency_meta']
    for standard in meta['standards']:
        if standard['id'] == 'doe_level_vi':
            standard['id'] = 'doe_level_vii'
    assert assess_saved_records(tampered)['threshold_status'] == 'incomplete'
