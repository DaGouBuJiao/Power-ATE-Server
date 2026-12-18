"""Standards boundary cases; synthetic watts only, no hardware or application I/O."""
from copy import deepcopy
import math

import pytest

from src.domain.energy_efficiency import (
    assess_energy_efficiency, build_energy_efficiency_plan, list_energy_efficiency_standards,
)


def fixed(voltage=12, current=3.5, **extra):
    return dict(category="external_power_supply", output_type="fixed", rated_output_voltage=voltage,
                rated_output_current=current, measurement_point="cable_end", **extra)


def pd(high_voltage=20, high_current=2.25, **extra):
    return dict(category="external_power_supply", output_type="adjustable", usb_pd_eligible=True,
                output_profiles=[{"voltage": 5, "current": 3}, {"voltage": high_voltage, "current": high_current}],
                measurement_point="usb_receptacle", output_cable_supplied=False, **extra)


def measurements(plan, eta=.96, no_load=.02, pf=.98):
    rows = []
    meta = {key: deepcopy(plan[key]) for key in ("rules_version", "standard", "standard_ids", "product")}
    meta.update(schema_version=1, run_id="rules-run")
    meta['pf_policy'] = deepcopy(plan.get('pf_policy'))
    for point in plan["points"]:
        current = point["current"]
        detached = point["measurement_kind"] == "no_load"
        pout = None if detached else point["voltage"] * current
        row = dict(point_id=point["point_id"], ac_v=point["ac_v"], ac_f=point["ac_f"],
                   pd_v=point["pd_v"], cur=current, iout=None if detached else current, vout=point["voltage"],
                   pout=pout, pin=no_load if detached else pout / eta, pf=None if detached else pf,
                   measurement_kind=point["measurement_kind"], load_percent=point["load_percent"],
                   run_id=meta["run_id"], energy_efficiency_meta=deepcopy(meta),
                   measurement_status="ok", valid=True)
        if detached:
            row.update(measurement_source="ac_input_only", measurement_method="integration",
                       integration_s=300, measurement_duration_s=300, eff=None, no_load_connection={
                "state": "operator_confirmed_detached", "source": "operator_checkpoint",
                "checkpoint_kind": "energy_no_load_detach", "run_id": meta["run_id"],
                "checkpoint_id": "rules-detach-checkpoint", "confirmed_at": "2026-10-29T12:00:00+08:00"})
        rows.append(row)
    return rows


@pytest.mark.parametrize('product', [fixed(), pd()])
@pytest.mark.parametrize('ratio,accepted', [(0.8, True), (1.2, True), (0.799, False), (1.201, False)])
def test_engineering_voltage_guard_matches_configured_twenty_percent(product, ratio, accepted):
    plan = build_energy_efficiency_plan(product, ['doe_level_vi'])
    rows = measurements(plan)
    point = next(p for p in plan['points'] if p['measurement_kind'] == 'active')
    assert point['voltage_identity_tolerance_pct'] == 20.0
    row = next(r for r in rows if r['point_id'] == point['point_id'])
    row['vout'] = point['voltage'] * ratio
    row['pout'] = row['vout'] * row['iout']
    row['pin'] = row['pout'] / .96
    assessment = assess_energy_efficiency(rows, product, ['doe_level_vi'])
    invalid_ids = {r['point_id'] for r in assessment['invalid_records']}
    assert (point['point_id'] not in invalid_ids) is accepted


def test_catalog_dates_and_no_fictional_doe_vii():
    catalog = {row["id"]: row for row in list_energy_efficiency_standards()}
    assert catalog["doe_level_vi"]["status"] == "current"
    assert catalog["eu_2025_2052"]["application_date"] == "2028-12-14"
    assert catalog["cn_gb20943_2025_grade1"]["application_date"] == "2027-02-01"
    assert len(catalog) == 7
    assert all(row["rule_revision"] for row in catalog.values())
    catalog["doe_level_vi"]["name"] = "mutated"
    assert all(row["name"] != "mutated" for row in list_energy_efficiency_standards())


@pytest.mark.parametrize("sid", ["doe_level_vi", "eu_2019_1782", "eu_2025_2052", "cn_gb20943_2025_grade1"])
def test_no_records_and_missing_quarter_load_never_pass(sid):
    product = fixed()
    plan = build_energy_efficiency_plan(product, [sid])
    assert assess_energy_efficiency([], product, [sid])["status"] == "incomplete"
    data = [r for r in measurements(plan) if not r["point_id"].endswith(":25")]
    assert assess_energy_efficiency(data, product, [sid])["status"] == "incomplete"


@pytest.mark.parametrize("invalid", [None, True, "NaN", float("nan"), float("inf"), "ERROR"])
def test_bad_input_watts_cannot_become_zero_or_pass(invalid):
    product = fixed()
    plan = build_energy_efficiency_plan(product, ["doe_level_vi"])
    data = measurements(plan)
    data[0]["pin"] = invalid
    result = assess_energy_efficiency(data, product, ["doe_level_vi"])
    assert result["status"] == "incomplete"
    assert result["invalid_records"]


def test_four_efficiencies_are_arithmetic_mean_and_ten_percent_is_excluded():
    product = fixed()
    sid = "eu_2019_1782"
    plan = build_energy_efficiency_plan(product, [sid])
    data = measurements(plan)
    efficiencies = {100: .94, 75: .93, 50: .92, 25: .91, 10: .40}
    for row in data:
        load = row["load_percent"]
        if load:
            row["pin"] = row["pout"] / efficiencies[load]
    result = assess_energy_efficiency(data, product, [sid])
    assert result["groups"][0]["checks"][0]["value"] == pytest.approx(92.5)
    assert result["groups"][0]["checks"][1]["status"] == "reported"
    assert result["status"] == "pass"
    assert result["compliance_status"] == "not_assessed"
    assert result["method_limitations"]


def test_same_raw_points_future_eu_can_fail_ten_percent_current_eu_reports_it():
    product = fixed()
    sid = "eu_2025_2052"
    plan = build_energy_efficiency_plan(product, [sid])
    data = measurements(plan)
    low = next(row for row in data if row["point_id"].endswith(":10"))
    low["pin"] = low["pout"] / .50
    result = assess_energy_efficiency(data, product, [sid])
    assert result["status"] == "fail"
    assert next(c for c in result["checks"] if c["id"] == "low_load_efficiency")["status"] == "fail"


def test_zero_watt_empty_load_is_valid_but_missing_empty_load_is_not():
    product = fixed()
    sid = "doe_level_vi"
    plan = build_energy_efficiency_plan(product, [sid])
    data = measurements(plan, no_load=0)
    assert assess_energy_efficiency(data, product, [sid])["status"] == "pass"
    assert assess_energy_efficiency(data[:-1], product, [sid])["status"] == "incomplete"
    data[-1]["pin"] = .101
    assert assess_energy_efficiency(data, product, [sid])["status"] == "fail"


@pytest.mark.parametrize("power,limit", [(49, .1), (49.001, .21), (250, .21), (250.01, .5)])
def test_doe_empty_load_power_boundaries(power, limit):
    plan = build_energy_efficiency_plan(fixed(20, power / 20), ["doe_level_vi"])
    assert plan["groups"][0]["no_load_max_W"] == limit


def test_current_threshold_550ma_and_6v_low_voltage_boundary():
    low = build_energy_efficiency_plan(fixed(5, .55), ["doe_level_vi"])["groups"][0]
    basic = build_energy_efficiency_plan(fixed(5, .549), ["doe_level_vi"])["groups"][0]
    six = build_energy_efficiency_plan(fixed(6, .55), ["doe_level_vi"])["groups"][0]
    assert low["low_voltage"] is True
    assert basic["low_voltage"] is False
    assert six["low_voltage"] is False


def test_pd_low_reference_not_whole_adapter_power_and_ten_percent_uses_nameplate():
    product = pd()
    eu = build_energy_efficiency_plan(product, ["eu_2025_2052"])
    low = next(group for group in eu["groups"] if group["voltage_role"] == "minimum")
    assert low["rated_power"] == 15
    assert low["reference_power"] == 10
    assert low["average_efficiency_min"] == pytest.approx(.0834 * math.log(10) - .0011 * 10 + .609)
    assert low["low_load_efficiency_min"] == pytest.approx(.0834 * math.log(15) - .0011 * 15 + .509)
    assert next(p for p in eu["points"] if p["voltage"] == 5 and p["load_percent"] == 100)["current"] == 2
    assert next(p for p in eu["points"] if p["voltage"] == 5 and p["load_percent"] == 10)["current"] == pytest.approx(.3)
    cn = build_energy_efficiency_plan(product, ["cn_gb20943_2025_grade1"])
    assert [g["voltage"] for g in cn["groups"]] == [20, 5]
    assert cn["groups"][1]["reference_current"] == 3
    assert cn["groups"][1]["average_efficiency_min"] == .850
    assert len(cn["points"]) == 9


def test_domestic_adjustable_uses_table3_even_when_minimum_is_not_low_voltage():
    product = pd()
    product["output_profiles"] = [{"voltage": 12, "current": 2}, {"voltage": 20, "current": 2}]
    plan = build_energy_efficiency_plan(product, ["cn_gb20943_2025_grade1"])
    low = plan["groups"][1]
    assert low["low_voltage"] is False
    # Table 3 minimum-voltage column; not fixed-output table 2.
    assert low["average_efficiency_min"] == .877
    assert low["average_efficiency_min"] != build_energy_efficiency_plan(fixed(12, 2), ["cn_gb20943_2025_grade1"])["groups"][0]["average_efficiency_min"]


def test_domestic_only_extreme_voltages_even_with_intermediate_full_power():
    product = pd(20, 2.25)
    product["output_profiles"].insert(1, {"voltage": 15, "current": 3})
    plan = build_energy_efficiency_plan(product, ["cn_gb20943_2025_grade1"])
    assert [g["voltage"] for g in plan["groups"]] == [20, 5]


def test_domestic_pf_75w_boundary_and_missing_measurement():
    sid = "cn_gb20943_2025_grade1"
    assert build_energy_efficiency_plan(fixed(20, 74.99 / 20), [sid])["groups"][0]["rated_pf_min"] is None
    product = fixed(20, 75 / 20)
    plan = build_energy_efficiency_plan(product, [sid])
    assert plan["groups"][0]["rated_pf_min"] == .93
    rows = measurements(plan)
    rows[0].pop("pf")
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"
    rows[0]["pf"] = .9299
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "fail"


def test_domestic_pd_pf_reference_file_selects_highest_voltage_full_load():
    product = pd(20, 5)
    sid = "cn_gb20943_2025_grade1"
    plan = build_energy_efficiency_plan(product, [sid])
    result = assess_energy_efficiency(measurements(plan), product, [sid])
    assert result["status"] == "pass"
    check = next(c for c in result['checks'] if c['id'] == 'rated_power_factor')
    assert check['status'] == 'pass' and check['limit'] == .93
    assert check['point_id'].endswith('20V:100')
    assert result['compliance_status'] == 'not_assessed'


@pytest.mark.parametrize('power,limit', [(75, .93), (250, .93), (250.001, .95), (500, .95)])
@pytest.mark.parametrize('offset,status', [(0, 'pass'), (-.0001, 'fail')])
def test_domestic_pd_pf_workbook_power_boundaries(power, limit, offset, status):
    product, sid = pd(20, power / 20), 'cn_gb20943_2025_grade1'
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan, pf=.1)
    # Only highest voltage at 100%, rather than an average of four load PFs.
    next(r for r in rows if r['pd_v'] == 20 and r['load_percent'] == 100)['pf'] = limit + offset
    check = next(c for c in assess_energy_efficiency(rows, product, [sid])['checks'] if c['id'] == 'rated_power_factor')
    assert check['limit'] == limit and check['status'] == status


@pytest.mark.parametrize('invalid', [None, float('nan'), True, 1.001, -.01])
def test_domestic_pd_missing_or_invalid_pf_never_passes(invalid):
    product, sid = pd(20, 5), 'cn_gb20943_2025_grade1'
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan)
    next(r for r in rows if r['pd_v'] == 20 and r['load_percent'] == 100)['pf'] = invalid
    check = next(c for c in assess_energy_efficiency(rows, product, [sid])['checks'] if c['id'] == 'rated_power_factor')
    assert check['status'] == 'incomplete'


def test_domestic_pd_pf_policy_does_not_rewrite_old_history():
    product, sid = pd(20, 5), 'cn_gb20943_2025_grade1'
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan)
    for row in rows:
        row['energy_efficiency_meta'].pop('pf_policy', None)
    result = assess_energy_efficiency(rows, product, [sid])
    check = next(c for c in result['checks'] if c['id'] == 'rated_power_factor')
    assert check['status'] == 'incomplete' and '旧记录' in check['reason']


@pytest.mark.parametrize('middle,highest', [(300, 200), (100, 60)])
def test_pd_middle_power_band_conflict_keeps_a_specific_unresolved_check(middle, highest):
    product, sid = pd(20, highest / 20), 'cn_gb20943_2025_grade1'
    product['output_profiles'].insert(1, dict(voltage=15, current=middle / 15))
    plan = build_energy_efficiency_plan(product, [sid])
    result = assess_energy_efficiency(measurements(plan), product, [sid])
    check = next(c for c in result['checks'] if c['id'] == 'rated_power_factor')
    assert check['status'] == 'incomplete' and '分档冲突' in check['reason']


def test_low_power_and_other_grades_have_no_external_pf_limit():
    for grade, power in ((1, 74.999), (2, 100), (3, 100)):
        product, sid = pd(20, power / 20), 'cn_gb20943_2025_grade' + str(grade)
        plan = build_energy_efficiency_plan(product, [sid])
        assert all(g['rated_pf_min'] is None for g in plan['groups'])


def test_domestic_current_tolerance_is_one_percent_of_rated():
    product = fixed(20, 2)
    sid = "cn_gb20943_2025_grade1"
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan)
    rows[0].update(iout=2.03, pout=40.6, pin=43)
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


def test_domestic_limit_is_rounded_not_measured_value():
    product = fixed(12, 2)
    sid = "cn_gb20943_2025_grade1"
    plan = build_energy_efficiency_plan(product, [sid])
    assert plan["groups"][0]["average_efficiency_min"] == .889
    assert assess_energy_efficiency(measurements(plan, eta=.88899), product, [sid])["status"] == "fail"


def test_future_eu_and_domestic_cable_loss_not_subtracted_from_raw_records():
    product = pd()
    for sid, resistance, expected_full_current in (("eu_2025_2052", .130, 2), ("cn_gb20943_2025_grade1", .170, 3)):
        plan = build_energy_efficiency_plan(product, [sid])
        rows = measurements(plan)
        before = deepcopy(rows)
        result = assess_energy_efficiency(rows, product, [sid])
        low = next(g for g in result["groups"] if g["voltage"] == 5)
        full = next(p for p in low["points"] if p["load_percent"] == 100)
        assert full["measured"]["corrected_pout"] == pytest.approx(5 * expected_full_current - expected_full_current ** 2 * resistance)
        assert rows == before


def test_future_eu_port_requirement_does_not_silently_double_correct_cable_end():
    product = pd()
    product["measurement_point"] = "cable_end"
    sid = "eu_2025_2052"
    plan = build_energy_efficiency_plan(product, [sid])
    assert assess_energy_efficiency(measurements(plan), product, [sid])["status"] == "incomplete"


@pytest.mark.parametrize("no_load,status", [(.09, "pass"), (.15, "incomplete"), (.22, "fail")])
def test_doe_cross_segment_adaptive_no_load_ambiguity_is_explicit(no_load, status):
    product = pd(20, 3.25)
    sid = "doe_level_vi"
    plan = build_energy_efficiency_plan(product, [sid])
    result = assess_energy_efficiency(measurements(plan, no_load=no_load), product, [sid])
    assert result["status"] == status


def test_duplicate_different_input_and_mixed_run_are_not_combined():
    product = fixed()
    sid = "doe_level_vi"
    plan = build_energy_efficiency_plan(product, [sid])
    data = measurements(plan)
    assert assess_energy_efficiency(data + [deepcopy(data[0])], product, [sid])["status"] == "incomplete"
    data[0]["ac_v"] = 230
    assert assess_energy_efficiency(data, product, [sid])["status"] == "incomplete"
    data = measurements(plan)
    data[0]["run_id"], data[1]["run_id"] = "one", "two"
    assert assess_energy_efficiency(data, product, [sid])["status"] == "incomplete"


def test_integrated_pout_takes_precedence_over_product_of_average_voltage_current():
    product = fixed()
    sid = "eu_2025_2052"
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan, eta=.90)
    for row in rows:
        if row["cur"]:
            row["pout"] *= .98
    result = assess_energy_efficiency(rows, product, [sid])
    assert result["groups"][0]["checks"][0]["value"] == pytest.approx(88.2)
    assert result["status"] == "fail"


@pytest.mark.parametrize("adaptive", [False, True])
def test_wrong_actual_voltage_cannot_impersonate_a_valid_nameplate_point(adaptive):
    product = pd() if adaptive else fixed()
    sid = "doe_level_vi"
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan)
    rows[0]["vout"] /= 2
    rows[0]["pout"] /= 2
    rows[0]["pin"] /= 2
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


@pytest.mark.parametrize("field,value", [("converged", False), ("quality", {"ok": False}),
                                         ("quality", "suspect"), ("measurement_status", "pending"),
                                         ("error", "TIMEOUT"), ("error_reason", "reading failed")])
def test_unconverged_or_pending_samples_are_not_pass(field, value):
    product = fixed()
    sid = "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[0][field] = value
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


def test_missing_window_output_power_is_not_reconstructed_as_mean_v_times_mean_i():
    product = fixed()
    sid = "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[0].pop("pout")
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


def test_malformed_optional_metadata_does_not_crash_assessment():
    product = fixed()
    sid = "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[0].update(plan_point="bad", energy_efficiency_meta="bad")
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


@pytest.mark.parametrize("sid", [row["id"] for row in list_energy_efficiency_standards()])
@pytest.mark.parametrize("product", [fixed(), pd()])
def test_detached_no_load_is_once_per_ac_after_all_active_profiles(sid, product):
    plan = build_energy_efficiency_plan(product, [sid])
    empty = [point for point in plan["points"] if point["measurement_kind"] == "no_load"]
    assert len(empty) == (2 if sid == "doe_level_vii" else 1)
    for no_load in empty:
        branch = [p for p in plan["points"] if p["ac_v"] == no_load["ac_v"]]
        assert branch[-1] == no_load
        assert all(p["phase"] == "active" for p in branch[:-1])
    point = empty[0]
    assert point["phase"] == "no_load"
    assert point["measurement_source"] == "ac_input_only"
    adaptive = product['output_type'] == 'adjustable'
    assert point["requires_manual_detach"] is (not adaptive)
    assert point["checkpoint_kind"] == ("energy_no_load_cc_release" if adaptive else "energy_no_load_detach")
    assert point["current"] == point["load_percent"] == 0
    for field in ("voltage", "pd_v", "rated_voltage", "rated_current", "reference_current", "rated_power"):
        assert point[field] is None
    references = [group["no_load_point_id"] for group in plan["groups"] if group["no_load_max_W"] is not None]
    assert references and set(references) == {p["point_id"] for p in empty}


@pytest.mark.parametrize("vout", [None, 0, 12])
def test_no_load_input_only_accepts_zero_watts_and_does_not_gate_output_voltage(vout):
    product, sid = fixed(), "doe_level_vi"
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan, no_load=0)
    rows[-1]["vout"] = vout
    result = assess_energy_efficiency(rows, product, [sid])
    assert result["status"] == "pass"
    assert result["compliance_status"] == "not_assessed"
    check = next(check for check in result["checks"] if check["id"] == "no_load_power")
    assert check["value"] == 0
    assert check["point_id"] == plan["points"][-1]["point_id"]


def automatic_cc_rows():
    product, sid = pd(), 'doe_level_vi'
    rows = measurements(build_energy_efficiency_plan(product, [sid]), no_load=.02)
    sample = {'status': 'measured', 'source': 'km003c_usb_adc', 'voltage_v': -.005}
    rows[-1]['no_load_connection'] = {
        'state': 'cc_released_verified', 'source': 'km003c_usb_adc',
        'checkpoint_kind': 'energy_no_load_cc_release', 'run_id': rows[-1]['run_id'],
        'confirmed_at': '2026-10-30T12:00:00+08:00', 'threshold_v': .8,
        'before': deepcopy(sample), 'after': deepcopy(sample),
        'release': {'status': 'verified', 'method': 'pdm_close_vbus_verified',
                    'samples': [{'voltage_v': -.005}] * 3},
        'monitor_interval_s': 5, 'during': [deepcopy(sample)],
    }
    return product, sid, rows


def test_automatic_cc_proof_allows_pd_no_load_without_claiming_physical_detachment():
    product, sid, rows = automatic_cc_rows()
    result = assess_energy_efficiency(rows, product, [sid])
    check = next(check for check in result['checks'] if check['id'] == 'no_load_power')
    assert check['status'] == 'pass' and check['value'] == .02
    assert rows[-1]['no_load_connection']['state'] == 'cc_released_verified'


@pytest.mark.parametrize('field,value', [
    ('source', 'pd_status'), ('run_id', 'wrong-run'), ('threshold_v', 5.8),
    ('before', {'status': 'unavailable', 'voltage_v': 0}),
    ('after', {'status': 'measured', 'source': 'km003c_usb_adc', 'voltage_v': 5}),
    ('during', []), ('during', [{'status': 'measured', 'source': 'km003c_usb_adc', 'voltage_v': 5}]),
    ('release', {'status': 'verified', 'method': 'pdm_close_vbus_verified', 'samples': []}),
])
def test_missing_or_failed_cc_evidence_cannot_pass(field, value):
    product, sid, rows = automatic_cc_rows()
    rows[-1]['no_load_connection'][field] = value
    result = assess_energy_efficiency(rows, product, [sid])
    assert next(check for check in result['checks'] if check['id'] == 'no_load_power')['status'] == 'incomplete'


def test_no_load_continuation_binds_new_execution_evidence_to_original_records():
    product, sid, rows = automatic_cc_rows()
    row = rows[-1]
    row['continuation'] = {'kind': 'no_load_only', 'source_run_id': row['run_id'],
                           'task_id': 'new-execution', 'started_at': '2026-10-30T11:55:00+08:00'}
    row['no_load_connection']['run_id'] = 'new-execution'
    result = assess_energy_efficiency(rows, product, [sid])
    assert next(check for check in result['checks'] if check['id'] == 'no_load_power')['status'] == 'pass'
    row['continuation']['source_run_id'] = 'unrelated-source'
    result = assess_energy_efficiency(rows, product, [sid])
    assert next(check for check in result['checks'] if check['id'] == 'no_load_power')['status'] == 'incomplete'


@pytest.mark.parametrize("field,value", [
    ("state", "attached"), ("state", ""), ("source", "client_claim"),
    ("checkpoint_kind", "other"), ("checkpoint_id", " "), ("checkpoint_id", None),
    ("run_id", "previous-run"), ("run_id", ""),
    ("confirmed_at", None), ("confirmed_at", "not-a-date"),
    ("confirmed_at", "2026-10-29T12:00:00"), ("confirmed_at", "2026-02-30T12:00:00Z"),
])
def test_no_load_requires_current_run_operator_detach_evidence(field, value):
    product, sid = fixed(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[-1]["no_load_connection"][field] = value
    result = assess_energy_efficiency(rows, product, [sid])
    assert result["status"] == "incomplete"
    check = next(check for check in result["checks"] if check["id"] == "no_load_power")
    assert check["status"] == "incomplete"
    assert check["reason"]


@pytest.mark.parametrize("proof", [None, False, "confirmed", {}])
def test_missing_or_unstructured_no_load_confirmation_never_passes(proof):
    product, sid = pd(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[-1]["no_load_connection"] = proof
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


@pytest.mark.parametrize("field,value", [
    ("measurement_kind", "active"), ("measurement_source", "load_and_powerz"),
    ("pd_v", 5), ("iout", .01), ("pout", .05),
    ("pin", None), ("pin", -.001), ("pin", math.nan), ("pin", math.inf),
    ("pin", True), ("converged", False), ("measurement_status", "failed"),
])
def test_attached_or_invalid_no_load_data_cannot_pass(field, value):
    product, sid = pd(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[-1][field] = value
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


@pytest.mark.parametrize("field,value", [
    ("measurement_method", None), ("measurement_method", "steady"),
    ("integration_s", None), ("integration_s", 299.999), ("integration_s", math.nan),
    ("integration_s", math.inf), ("integration_s", True),
    ("measurement_duration_s", None), ("measurement_duration_s", 299.999),
    ("measurement_duration_s", math.nan), ("measurement_duration_s", math.inf),
    ("measurement_duration_s", True),
])
def test_no_load_attestation_does_not_replace_a_complete_five_minute_input_window(field, value):
    product, sid = fixed(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[-1][field] = value
    result = assess_energy_efficiency(rows, product, [sid])
    assert result["status"] == "incomplete"
    check = next(check for check in result["checks"] if check["id"] == "no_load_power")
    assert check["status"] == "incomplete"
    assert "积分" in check["reason"]


def test_valid_input_window_does_not_require_a_fabricated_convergence_decision():
    product, sid = fixed(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    rows[-1].update(converged=None, integration_s=301, measurement_duration_s=301.2)
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "pass"


@pytest.mark.parametrize("identity", ["legacy", "no_id", "wrong_ac", "duplicate"])
def test_no_load_cannot_match_legacy_zero_amp_or_wrong_ac_records(identity):
    product, sid = pd(), "doe_level_vi"
    plan = build_energy_efficiency_plan(product, [sid])
    rows = measurements(plan)
    if identity == "legacy":
        rows[-1]["point_id"] = plan["groups"][0]["id"] + ":0"
    elif identity == "no_id":
        rows[-1].pop("point_id")
    elif identity == "wrong_ac":
        rows[-1]["ac_v"] = 230
    else:
        rows.append(deepcopy(rows[-1]))
    result = assess_energy_efficiency(rows, product, [sid])
    assert result["status"] == "incomplete"
    assert next(check for check in result["checks"] if check["id"] == "no_load_power")["status"] == "incomplete"


@pytest.mark.parametrize("target", ["active", "no_load"])
@pytest.mark.parametrize("change", ["missing_run", "missing_meta_run", "different_meta_run", "old_revision", "old_rules"])
def test_old_or_unbound_run_metadata_cannot_be_reinterpreted_by_new_rules(target, change):
    product, sid = fixed(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]))
    row = rows[0] if target == "active" else rows[-1]
    if change == "missing_run":
        row.pop("run_id")
    elif change == "missing_meta_run":
        row["energy_efficiency_meta"].pop("run_id")
    elif change == "different_meta_run":
        row["energy_efficiency_meta"]["run_id"] = "other-run"
    elif change == "old_revision":
        row["energy_efficiency_meta"]["standard"]["rule_revision"] = "2026-10-29.1"
    else:
        row["energy_efficiency_meta"]["rules_version"] = "2026-10-29.1"
    assert assess_energy_efficiency(rows, product, [sid])["status"] == "incomplete"


def test_no_load_proof_stays_outside_frozen_metadata_and_active_failure_is_preserved():
    product, sid = fixed(), "doe_level_vi"
    rows = measurements(build_energy_efficiency_plan(product, [sid]), no_load=.2)
    assert all(row["energy_efficiency_meta"] == rows[0]["energy_efficiency_meta"] for row in rows)
    result = assess_energy_efficiency(rows[1:], product, [sid])
    assert result["status"] == "fail"
    assert result["missing_points"]
    assert next(check for check in result["checks"] if check["id"] == "no_load_power")["status"] == "fail"


@pytest.mark.parametrize("product,ids", [
    (fixed(), []), (fixed(), ["unknown_standard"]), (fixed(), ["doe_level_vi", "unknown_standard"]),
    (fixed(use_case="dc_ceiling_fan"), ["doe_level_vi"]),
    (dict(category="built_in", output_type="fixed", rated_output_voltage=12, rated_output_current=3), ["eu_2019_1782"]),
    (fixed(20, 13), ["eu_2019_1782"]), (fixed(20, 26), ["cn_gb20943_2025_grade1"]),
    (pd(28, 3), ["doe_level_vi"]),
])
def test_invalid_or_unsupported_scope_is_not_default_pass(product, ids):
    with pytest.raises(ValueError):
        build_energy_efficiency_plan(product, ids)
    assert assess_energy_efficiency([], product, ids)["status"] == "not_applicable"
