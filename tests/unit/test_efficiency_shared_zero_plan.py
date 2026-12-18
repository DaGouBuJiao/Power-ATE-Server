"""Shared CC-off acquisition preserves identities and uses evidence for integration."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace

import pytest

from src.api.test_routes.efficiency_parameters import parse_efficiency_parameters
from src.core.testing.efficiency_plan import (
    build_efficiency_plan, integration_reason, partition_efficiency_plan,
)
from tests.unit import test_efficiency_workflow_refactor as workflow_fixtures
from tests.unit.test_efficiency_workflow_refactor import WorkflowEngine, config


@pytest.fixture(autouse=True)
def isolated_clock(monkeypatch):
    return workflow_fixtures.dependencies.__wrapped__(monkeypatch)


def pd_config(**changes):
    return config(use_pd=True, fast_charge_protocol='pd',
        vf_groups=[(1, 90, 60), (2, 230, 50)], pd_v_list=[5, 20],
        currents=[0, 1], pd_table=[{'v': 5, 'fullLoad': 3}, {'v': 20, 'fullLoad': 3}],
        **changes)


def test_shared_plan_retains_original_point_numbers_and_all_ac_specific_zero_identities():
    cfg = pd_config()
    original = deepcopy(cfg)
    points = build_efficiency_plan(cfg)
    assert [point.n for point in points] == [1, 2, 3, 4, 5, 7]
    loaded, no_load = partition_efficiency_plan(cfg, points)
    assert [point.n for point in loaded] == [1, 3, 5, 7]
    assert [point.n for point in no_load] == [2, 4]
    assert {(point.ac_v, point.ac_f) for point in no_load} == {(90, 60), (230, 50)}
    for point, original_numbers in zip(no_load, ([2, 6], [4, 8])):
        fields = point.record_fields()
        assert fields['shared_no_load'] and fields['no_load']
        assert fields['no_load_mode'] == 'km003c_cc_off'
        assert fields['target_voltage'] == fields['target_current'] == 0
        assert [row['planned_n'] for row in fields['applies_to_groups']] == original_numbers
        assert {row['pd_v'] for row in fields['applies_to_groups']} == {5, 20}
    assert cfg == original


def test_duplicate_ac_slots_and_duplicate_zero_values_share_but_different_frequencies_do_not():
    cfg = pd_config()
    cfg.update(vf_groups=[(7, 115, 60), (8, 115, 60), (9, 115, 50)], currents=[0, 0, 1])
    points = build_efficiency_plan(cfg)
    no_load = [point for point in points if point.shared_no_load]
    assert len(points) == 8 and len(no_load) == 2
    assert Counter((point.ac_v, point.ac_f) for point in points if point.current > 0) == {
        (115, 60): 4, (115, 50): 2}
    groups_by_ac = {(point.ac_v, point.ac_f): point.record_fields()['applies_to_groups'] for point in no_load}
    assert len(groups_by_ac[115, 60]) == 8
    assert len(groups_by_ac[115, 50]) == 4
    assert {row['group_number'] for row in groups_by_ac[115, 60]} == {7, 8}
    assert {row['group_index'] for row in groups_by_ac[115, 60]} == {0, 1}


def test_repeated_voltage_group_identity_and_groups_without_zero_selection_remain_covered():
    cfg = pd_config()
    cfg.update(vf_groups=[(1, 90, 60)], pd_v_list=[20, 20, 5], pd_groups=[
        {'id': 'twenty-a', 'v': 20, 'full_load': 3.25, 'currents': [0, 1]},
        {'id': 'twenty-b', 'v': 20, 'full_load': 2.25, 'currents': [0, .5]},
        {'id': 'five', 'v': 5, 'full_load': 3, 'currents': [.3]},
    ])
    points = build_efficiency_plan(cfg)
    assert len(points) == 4
    shared = next(point for point in points if point.shared_no_load)
    applicable = shared.record_fields()['applies_to_groups']
    assert {(row['pd_group_id'], row['pd_v']) for row in applicable} == {
        ('twenty-a', 20), ('twenty-b', 20), ('five', 5)}
    assert [row['planned_n'] for row in applicable if row['pd_group_id'].startswith('twenty')] == [2, 4]
    assert next(row for row in applicable if row['pd_group_id'] == 'five')['planned_n'] is None
    assert [(point.n, point.pd_group_id) for point in points if point.current] == [
        (1, 'twenty-a'), (3, 'twenty-b'), (5, 'five')]


@pytest.mark.parametrize('protocol', ['qc', 'ufcs'])
def test_non_pd_zero_points_remain_distinct_and_use_late_input_integration(protocol):
    cfg = pd_config()
    cfg.update(fast_charge_protocol=protocol, ufcs_full_load=3, qc_table=deepcopy(cfg['pd_table']))
    points = build_efficiency_plan(cfg)
    ordinary, late = partition_efficiency_plan(cfg, points)
    assert len(points) == 8 and len(ordinary) == len(late) == 4
    assert all(point.current > 0 for point in ordinary)
    assert all(point.current == 0 for point in late)
    assert {point.n for point in ordinary + late} == {point.n for point in points}
    assert not any(point.shared_no_load for point in points)
    assert len([point for point in points if point.current == 0]) == 4


def test_api_count_and_shared_plan_length_agree_with_duplicate_group_selection():
    data = {'vf_groups': [[1, 90, 60], [2, 90, 60], [3, 230, 50]],
            'use_pd': True, 'pd_v_list': [20, 20], 'currents': [0, .3], 'pd_groups': [
                {'id': 'a', 'v': 20, 'full_load': 2.25, 'currents': [0, 2.25]},
                {'id': 'b', 'v': 20, 'full_load': 3.25, 'currents': [0, 0, .81, 3.25]}]}
    cfg = parse_efficiency_parameters(data)
    points = build_efficiency_plan(cfg)
    assert cfg['total'] == len(points) == 11
    assert sum(len(point.applies_to_groups) for point in points if point.shared_no_load) == 9


@pytest.mark.parametrize('protocol', ['pd', 'qc', 'ufcs'])
def test_low_ratio_low_current_and_low_power_are_not_integration_evidence(protocol):
    cfg = pd_config()
    cfg.update(fast_charge_protocol=protocol, currents=[.01, .3, .75, 3],
               qc_table=deepcopy(cfg['pd_table']), ufcs_full_load=3)
    points = build_efficiency_plan(cfg)
    ordinary, late = partition_efficiency_plan(cfg, points)
    assert ordinary == points and late == ()
    assert all(integration_reason(cfg, point) is None for point in points)


def test_explicit_fixed_window_still_puts_every_point_in_integration_phase():
    cfg = pd_config()
    cfg.update(use_pm_integ=True, pm_integ_s=7, use_integ=False)
    points = build_efficiency_plan(cfg)
    ordinary, late = partition_efficiency_plan(cfg, points)
    assert ordinary == () and late == points
    assert all(integration_reason(cfg, point) for point in points)


def test_display_progress_never_rewrites_the_original_identity_or_shared_origins():
    shared = next(point for point in build_efficiency_plan(pd_config()) if point.shared_no_load)
    visible = replace(shared, display_index=5, display_total=6)
    assert '第5/6点' in visible.context and '共享空载' in visible.context
    assert visible.n == shared.n == 2
    assert visible.record_fields() == shared.record_fields()
    assert [row['planned_n'] for row in visible.record_fields()['applies_to_groups']] == [2, 6]


def test_one_acquisition_and_one_record_per_ac_shared_zero_with_no_fabricated_efficiency(monkeypatch):
    from src.core.testing import efficiency_no_load
    acquired = []
    def no_load(engine, cfg, point, setup):
        acquired.append((point.ac_v, point.ac_f, point.n))
        return {'measurement_kind': 'no_load', 'measurement_status': 'valid',
                'measurement_source': 'ac_input_only', 'pin': .044,
                'vout': None, 'iout': None, 'pout': None, 'eff': None,
                'no_load_connection': {'state': 'cc_released_verified'}}
    monkeypatch.setattr(efficiency_no_load, 'acquire_pd_no_load', no_load)
    engine = WorkflowEngine().run_direct(pd_config())
    rows = [event[0] for event in engine.emitted('data')]
    shared = [row for row in rows if row.get('shared_no_load')]
    assert acquired == [(90, 60, 2), (230, 50, 4)]
    assert len(engine.acquisitions) == 4 and len(rows) == 6 and len(shared) == 2
    assert sorted(row['planned_n'] for row in rows) == [1, 2, 3, 4, 5, 7]
    assert all(row['planned_n'] == row['n'] for row in rows)
    for row in shared:
        assert row['pin'] == .044 and all(row[name] is None for name in ('eff', 'pout', 'vout', 'iout'))
        assert row['target_voltage'] == row['target_current'] == 0
        assert len(row['applies_to_groups']) == 2
    assert engine.emitted('progress')[-1] == (6, 6)
    assert engine.emitted('done') == [(0,)]
