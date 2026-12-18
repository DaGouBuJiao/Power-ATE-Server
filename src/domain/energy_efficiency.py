"""Versioned, pure EPS engineering comparisons; never a certification decision.

The plan fixes nameplate data and load references before acquisition. Assessment
uses measured watts, never max(observed load), and never fills missing data with
zero. Scope is deliberately limited to single-output AC-DC EPS.
"""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal, ROUND_HALF_EVEN
import math

from .efficiency_results import efficiency_number
from . import doe_vii_reference as vii

RULES_VERSION = "2026-10-29.2"
CN_PD_PF_POLICY = {
    "revision": "2026-11-02.1", "basis": "user_reference_workbook",
    "document": "研发参考表 A", "sheet": "单口PD或单路可调输出",
    "cells": ["D3:F4", "K4"], "measurement": "maximum_voltage_100_percent",
}
CC_RELEASE_MAX_VOLTAGE_V = 0.8
ENGINEERING_VOLTAGE_TOLERANCE_PCT = 20.0
_DOE = "doe_level_vi"
_EU19 = "eu_2019_1782"
_EU25 = "eu_2025_2052"
_CN_PREFIX = "cn_gb20943_2025_grade"
_SOURCES = {
    "doe": {"title": "10 CFR 430.32(w) / Appendix Z", "url": "https://www.ecfr.gov/current/title-10/chapter-II/subchapter-D/part-430"},
    "doe_status": {"title": "DOE EPS current rulemaking status", "url": "https://www.energy.gov/cmei/buildings/external-power-supplies"},
    "eu19": {"title": "Regulation (EU) 2019/1782", "url": "https://eur-lex.europa.eu/eli/reg/2019/1782/oj/eng"},
    "eu25": {"title": "Regulation (EU) 2025/2052", "url": "https://eur-lex.europa.eu/eli/reg/2025/2052"},
    "eu_faq": {"title": "European Commission EPS FAQ, January 2023, page 116", "url": "https://commission.europa.eu/system/files/2023-01/EC_FAQ_ED%20-%20JAN%202023.pdf"},
    "gb": {"title": "GB 20943-2025 official catalogue", "url": "https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=8105E9E58B8B8BDB5DF9D96119B1C60A"},
    "gb_faq": {"title": "中国标准化研究院 GB 20943-2025 实施指导（2026-10-21）", "url": "https://www.cnis.ac.cn/ynbm/zhfy/kydt/202610/t20261021_63947.html"},
}
_METHOD_LIMITATIONS = [
    "本结果为研发预评估，仅比较所测项目门限，不代表认证或整套法规合规。",
    "采集流程是否满足规定的预热、各点稳定性、仪表精度及低功率连续积分，需要独立验证；单次读数不能代替规定积分。",
    "空载在全部带载点完成后独立测量：USB-PD电源释放POWER-Z的CC下拉并核验VBUS已关闭；固定输出由操作员确认输出断线。仅采输入有功功率。",
    "CC释放、VBUS核验或固定输出断线确认均保留在原始记录中；空载积分时长、稳定性及各标准测试方法仍须独立核验。",
    "输入电压/频率记录可能是设备设定值，未代替实际输入、波形失真及环境条件验证。",
]


def list_energy_efficiency_standards():
    """Return JSON-safe public metadata, independent from mutable UI state."""
    rows = []
    for grade in (1, 2, 3):
        rows.append({
            "id": _CN_PREFIX + str(grade), "name": f"国内{grade}级（GB 20943-2025）",
            "region": "CN", "status": "future", "application_date": "2027-02-01",
            "source_status": "official_verified",
            "required_ac": {"voltage": 220.0, "frequency": 50.0},
            "supported_output_types": ["fixed", "adjustable"],
            "notes": ["2026-10-29尚未实施；国内1/2/3级不等同DOE Level VII。",
                      "已核对正式标准表1–3及附录A；用户表中的中间档要求与内置功率范围不能替代正式标准。",
                      "1级额定功率≥75 W需核验满载功率因数；各档功率分别计算效率，空载按整机最大功率。"],
            "sources": [_SOURCES["gb"], _SOURCES["gb_faq"]], "grade": grade,
        })
    for sid, name, status, date, source, voltage, frequency in (
        (_DOE, "美国 DOE Level VI（现行）", "current", "2016-02-10", "doe", 115.0, 60.0),
        (_EU19, "欧盟 ErP 2019/1782（现行）", "current", "2020-04-01", "eu19", 230.0, 50.0),
        (_EU25, "欧盟 ErP 2025/2052（未来要求）", "future", "2028-12-14", "eu25", 230.0, 50.0),
    ):
        notes = ["单路AC-DC及独立schema3多口预评估；需确认成品用途和法规适用范围。"]
        if sid == _DOE:
            notes += ["当前仍为Level VI；10%负载没有现行VI强制效率门限。",
                      "单口USB-PD按既有规则；多口已支持明确固定多电压类别，自适应多口另核完整高低档方法。"]
        elif sid == _EU19:
            notes += ["仅支持额定功率≤250 W；>10 W产品采集10%效率作披露，不设置10%合格门限。"]
        else:
            notes += ["已发布，主要要求自2028-12-14适用；10%门限区分固定与自适应。",
                      "USB-PD在端口测量并扣除规定线损；>100 W USB-PD另有至2030-12-14的效率过渡。"]
        rows.append({"id": sid, "name": name, "region": "US" if sid == _DOE else "EU",
                     "status": status, "application_date": date, "source_status": "official_verified",
                     "required_ac": {"voltage": voltage, "frequency": frequency},
                     "supported_output_types": ["fixed", "adjustable"], "notes": notes,
                     "sources": [_SOURCES[source]]})
    rows.insert(4, vii.standard_metadata())
    for row in rows:
        row["rule_revision"] = vii.REVISION if row["id"] == vii.ID else RULES_VERSION
        row["supported_output_types"] = ["fixed", "adjustable", "multiport"]
        row["multiport_support"] = (
            "reference_workbook_profiles_preassessment" if row['id'].startswith(_CN_PREFIX) else
            "official_multiple_voltage_profiles_preassessment" if row['id'] == _EU25 else
            "fixed_multiple_voltage_preassessment" if row['id'] == _DOE else
            "engineering_measurements_only")
    return deepcopy(rows)


def _positive(value, label, upper=100000):
    value = efficiency_number(value)
    if value is None or not 0 < value <= upper:
        raise ValueError(f"{label}必须为大于0且不超过{upper:g}的有限数值")
    return value


def _configuration(product, standard_ids):
    if not isinstance(standard_ids, (list, tuple)) or len(standard_ids) != 1:
        raise ValueError("每次能效测试必须且只能选择一个标准/等级")
    standard = next((s for s in list_energy_efficiency_standards() if s["id"] == standard_ids[0]), None)
    if standard is None:
        raise ValueError("未知能效标准，不能使用默认门限代替")
    if not isinstance(product, dict):
        raise ValueError("缺少产品铭牌参数")
    p = deepcopy(product)
    if p.get("category") != "external_power_supply":
        raise ValueError("本版仅支持单路AC-DC外置电源；内置电源/多口/其它产品暂不支持")
    if p.get("use_case", "general") != "general":
        raise ValueError("该专用产品用途未纳入本版规则；专用吊扇、照明、医疗等不得自动判为EPS合格")
    if p.get("output_type") not in ("fixed", "adjustable"):
        raise ValueError("输出类型只能为fixed或adjustable")
    if p.get("port_count", 1) != 1 or isinstance(p.get("port_count", 1), bool):
        raise ValueError("本版不支持多输出端口")
    if p.get("conversion", "ac_dc") != "ac_dc":
        raise ValueError("本版仅支持AC-DC电源")
    if p.get("measurement_point", "board") not in ("board", "cable_end", "usb_receptacle"):
        raise ValueError("测量位置必须为board/cable_end/usb_receptacle")
    if p.get("output_cable_supplied") is not None and not isinstance(p["output_cable_supplied"], bool):
        raise ValueError("厂家是否配输出线须为布尔值或null")
    eligible = p.get("usb_pd_eligible")
    if eligible is not None and not isinstance(eligible, bool):
        raise ValueError("USB-PD例外资格须为布尔值或null")
    if p["output_type"] == "fixed":
        profiles = [{"voltage": _positive(p.get("rated_output_voltage"), "额定输出电压", 60),
                     "current": _positive(p.get("rated_output_current"), "额定输出电流", 100)}]
    else:
        raw = p.get("output_profiles")
        if not isinstance(raw, (list, tuple)) or not 2 <= len(raw) <= 20:
            raise ValueError("可调电源须提供至少两个完整铭牌档位（包含最低、最高及最大功率档）")
        profiles = []
        for row in raw:
            if not isinstance(row, dict):
                raise ValueError("铭牌档位必须包含voltage/current")
            profiles.append({"voltage": _positive(row.get("voltage"), "档位电压", 48),
                             "current": _positive(row.get("current"), "档位电流", 100)})
        if len({r["voltage"] for r in profiles}) != len(profiles):
            raise ValueError("铭牌档位电压不能重复")
        profiles.sort(key=lambda r: r["voltage"])
        if standard["id"] in (_DOE, _EU19, _EU25) and eligible is not True:
            raise ValueError("本版可调DOE/ErP仅支持已确认资格的单口USB-PD；请确认协议及铭牌")
        if standard["id"] in (_DOE, _EU19):
            if (profiles[-1]["voltage"] > 20 or profiles[0]["voltage"] < 3.3
                    or not math.isclose(profiles[0]["current"], 3.0, abs_tol=1e-9)
                    or any(r["current"] > (3 if r["voltage"] <= 15 else 5) for r in profiles)):
                raise ValueError("本版DOE方法仅支持最低档3 A且最高≤20 V的USB-PD范围；EPR/其它协议暂不支持")
    for row in profiles:
        row["power"] = row["voltage"] * row["current"]
    total = max(row["power"] for row in profiles)
    supplied = p.get("rated_output_power")
    if supplied is not None and not math.isclose(_positive(supplied, "额定输出功率"), total, rel_tol=.005, abs_tol=.01):
        raise ValueError("整机额定功率须与完整铭牌档位的最大V×I一致")
    if standard["id"] == _EU19 and total > 250:
        raise ValueError("ErP 2019/1782的EPS适用功率不超过250 W")
    if standard["id"].startswith(_CN_PREFIX) and total > 500:
        raise ValueError("国内参考表外置电源最大为500 W，超范围不能外推公式")
    p.update(output_profiles=profiles, rated_output_power=total,
             measurement_point=p.get("measurement_point", "board"), use_case="general", port_count=1,
             usb_pd_eligible=eligible, rules_version=standard["rule_revision"])
    if p["output_type"] == "fixed":
        p.update(rated_output_voltage=profiles[0]["voltage"], rated_output_current=profiles[0]["current"])
    return p, standard


def _cn_limit(power, grade, kind):
    # User workbook: fixed basic/low and table-3 adjustable highest-voltage.
    table = {
        "low": {1: ((.52, .097), (.076, -.00104, .660), .905, .91),
                2: ((.52, .097), (.078, -.0011, .640), .89, .895),
                3: ((.517, .087), (.0834, -.0014, .609), .87, .875)},
        "basic": {1: ((.51, .170), (.065, -.0009, .704), .915, .92),
                  2: ((.51, .170), (.066, -.001, .690), .90, .905),
                  3: ((.5, .160), (.071, -.0014, .670), .88, .88)},
        "adjustable_high": {1: ((.51, .170), (.074, -.00106, .673), .91, .915),
                            2: ((.51, .170), (.076, -.0011, .653), .895, .90),
                            3: ((.5, .160), (.074, -.0012, .640), .875, .88)},
    }[kind][grade]
    if power <= 1:
        value = table[0][0] * power + table[0][1]
    elif power <= 49:
        a, b, c = table[1]
        value = a * math.log(power) + b * power + c
    else:
        value = table[2] if power <= 250 else table[3]
    # §4.1.1 explicitly rounds limit values. Do not round measured values up
    # into a pass without a separately established comparison convention.
    return float(Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_EVEN))


def _average_limit(sid, power, low, role, adjustable):
    if sid == vii.ID:
        return vii.average_limit(power, low)
    if sid.startswith(_CN_PREFIX):
        kind = ("low" if role == "minimum" else "adjustable_high") if adjustable else ("low" if low else "basic")
        return _cn_limit(power, int(sid[-1]), kind)
    if sid == _EU25:
        if power <= 1:
            return .517 * power + .091 if low else .5 * power + .169
        if power <= 49:
            return (.0834 * math.log(power) - .0011 * power + .609 if low
                    else .071 * math.log(power) - .00115 * power + .67)
        return .88 if low else .89
    if sid == _DOE and power > 250:
        return .875
    if power <= 1:
        return .517 * power + .087 if low else .5 * power + .16
    if power <= 49:
        return (.0834 * math.log(power) - .0014 * power + .609 if low
                else .071 * math.log(power) - .0014 * power + .67)
    return .87 if low else .88


def _no_load_limit(sid, power, low=False, adjustable=False):
    if sid == vii.ID:
        return vii.no_load_limit(power)
    if sid.startswith(_CN_PREFIX):
        grade = int(sid[-1])
        if grade == 1:
            return .05 if power <= 49 else .075
        if grade == 2:
            return .075 if power <= 49 else (.15 if low or adjustable or power > 250 else .10)
        return .10 if power <= 49 else (.21 if power <= 250 else .50)
    if sid == _EU25:
        return .075 if power <= 49 else .15
    return .10 if power <= 49 else (.21 if power <= 250 else .50)


def build_energy_efficiency_plan(product, standard_ids):
    """Build ordered physical points and frozen criterion metadata. Raises ValueError."""
    if isinstance(product, dict) and product.get('output_type') == 'multiport':
        from .energy_multiport import build_multiport_plan
        return build_multiport_plan(product, standard_ids, list_energy_efficiency_standards())
    if isinstance(standard_ids, (list, tuple)) and len(standard_ids) > 1:
        from .energy_multi import build_multi_plan
        return build_multi_plan(product, standard_ids, build_energy_efficiency_plan,
                                list_energy_efficiency_standards())
    p, standard = _configuration(product, standard_ids)
    sid = standard["id"]
    adaptive = p["output_type"] == "adjustable"
    profiles = p["output_profiles"]
    selected = [profiles[0]]
    if adaptive:
        selected.append(profiles[-1])
    if sid == vii.ID:
        selected = list(profiles)
    selected.sort(key=lambda row: row["voltage"], reverse=sid.startswith(_CN_PREFIX))
    points, groups, warnings = [], [], list(standard["notes"])
    for row in selected:
        role = "fixed" if not adaptive else ("minimum" if row is profiles[0] else "maximum" if row is profiles[-1] else "maximum_power")
        ref = row["current"]
        if adaptive and role == "minimum" and sid in (_DOE, _EU19, _EU25) and math.isclose(ref, 3.0, abs_tol=1e-9):
            ref = 2.0
        low = row["voltage"] <= 6 if sid == vii.ID else row["voltage"] < 6 and row["current"] >= .55
        reference_power = row["voltage"] * ref
        gid = f"{sid}:{row['voltage']:g}V"
        group = {"id": gid, "label": f"{row['voltage']:g} V / {row['current']:g} A",
                 "voltage": row["voltage"], "voltage_role": role, "rated_current": row["current"],
                 "rated_power": row["power"], "reference_current": ref, "reference_power": reference_power,
                 "low_voltage": low, "average_efficiency_min": _average_limit(sid, reference_power, low, role, adaptive),
                 "low_load_efficiency_min": None, "no_load_max_W": None, "rated_pf_min": None}
        loads = [100, 75, 50, 25]
        if sid in (_EU19, _EU25) and row["power"] > 10:
            loads.append(10)
            if sid == _EU25:
                group["low_load_efficiency_min"] = _average_limit(sid, row["power"], low, role, adaptive) - (.10 if adaptive else .06)
        if not adaptive or role == "minimum":
            no_load_power = reference_power if sid == _EU25 else p["rated_output_power"]
            group["no_load_max_W"] = _no_load_limit(sid, no_load_power, low, adaptive)
            if sid == _DOE and adaptive:
                candidates = sorted({_no_load_limit(sid, reference_power), _no_load_limit(sid, p["rated_output_power"])})
                if len(candidates) > 1:
                    group["no_load_candidate_limits_W"] = candidates
                    warnings.append("DOE自适应空载功率分档依据尚未消除歧义；候选门限间结果保留待确认，不自动通过。")
        if sid == _CN_PREFIX + "1" and p["rated_output_power"] >= 75 and (not adaptive or role == "maximum"):
            group["rated_pf_min"] = .93 if p["rated_output_power"] <= 250 else .95
            if adaptive:
                group["rated_pf_basis"] = deepcopy(CN_PD_PF_POLICY)
                group["rated_pf_point_id"] = f"{gid}:100"
                # K4 refers to F4 (highest-voltage nameplate power). This
                # resolves the usual PD case, rather than blocking every PD PF.
                # An unusual middle profile may put whole-product power in a
                # different band: retain only that concrete source conflict.
                highest_limit = None if row["power"] < 75 else .93 if row["power"] <= 250 else .95
                if highest_limit != group["rated_pf_min"]:
                    group["rated_pf_voltage_pending"] = True
                    warnings.append("最高电压档与整机最大功率的PF分档不一致，参考表公式与主表适用条件需确认。")
        groups.append(group)
        for load in loads:
            load_ref = row["current"] if load == 10 else ref
            point_id = f"{gid}:{load}"
            points.append({"point_id": point_id, "group_id": gid, "ac_v": standard["required_ac"]["voltage"],
                           "ac_f": standard["required_ac"]["frequency"], "voltage": row["voltage"],
                           "pd_v": row["voltage"] if adaptive else None,
                           "current": load_ref * load / 100, "load_percent": load,
                           "reference_current": load_ref, "rated_current": row["current"],
                           "rated_voltage": row["voltage"], "rated_power": row["power"],
                           "phase": "active", "measurement_kind": "active", "voltage_role": role,
                           "voltage_identity_tolerance_pct": ENGINEERING_VOLTAGE_TOLERANCE_PCT,
                           "load_current_tolerance_A": (load_ref * load / 100 * .01 if sid.startswith(_CN_PREFIX)
                                                        else load_ref * (.01 if load == 10 else .02)),
                           "required_measurements": ['input_power', 'output_power', 'efficiency']
                           + (['power_factor'] if load == 100 and group['rated_pf_min'] is not None else []),
                           "power_factor_min": group['rated_pf_min'] if load == 100 else None})
    # One input-only window per AC condition, after all active profiles.
    # PD ports release CC and verify VBUS off; fixed outputs require detachment.
    ac_conditions = dict.fromkeys((point["ac_v"], point["ac_f"]) for point in points)
    for ac_v, ac_f in ac_conditions:
        point_id = f"{sid}:ac:{ac_v:g}V:{ac_f:g}Hz:no_load"
        points.append({"point_id": point_id, "group_id": point_id,
                       "phase": "no_load", "measurement_kind": "no_load", "measurement_source": "ac_input_only",
                       "ac_v": ac_v, "ac_f": ac_f, "voltage": None, "pd_v": None,
                       "rated_voltage": None, "rated_current": None, "reference_current": None, "rated_power": None,
                       "current": 0.0, "load_percent": 0, "voltage_role": "cc_released" if adaptive else "detached",
                       "requires_manual_detach": not adaptive,
                       "checkpoint_kind": "energy_no_load_cc_release" if adaptive else "energy_no_load_detach"})
        for group in groups:
            if group["no_load_max_W"] is not None:
                group["no_load_point_id"] = point_id
    limitations = list(_METHOD_LIMITATIONS)
    if p["measurement_point"] == "board":
        limitations.append("当前为板端测量，未包含最终输出线缆/连接器损耗，不能直接代表成品能效。")
    if sid == _EU25 and adaptive:
        limitations.append("EU 2025 USB-PD须在端口测量并按最大电流≤3 A取0.130 Ω、>3 A取0.100 Ω扣除规定回路线损。")
    if sid.startswith(_CN_PREFIX):
        limitations.append("GB 20943-2025：23±5℃，220 V/50 Hz均±1%；满载预热30 min，CC负载按100/75/50/25/0%顺序；本软件保守采用各点设定电流±1%的控制容差。")
        limitations.append("国内厂家不配输出线且在端口测量时按额定电流扣除1.5 m参考线的I²R损耗；配线产品应在线末端测量。")
    limitations.append("工况身份守卫：实测电压偏离设定输出电压超过±20%不进入均值；此为工程数据校验，不替代各标准的电压要求。")
    if sid == vii.ID:
        points, groups = vii.dual_ac(points, groups)
    return {"schema_version": 1, "rules_version": standard["rule_revision"], "standard_ids": [sid], "standard": standard,
            "product": p, "points": points, "groups": groups, "method_limitations": limitations, "warnings": warnings,
            "pf_policy": deepcopy(CN_PD_PF_POLICY) if sid == _CN_PREFIX + "1" and adaptive else None}


def _status(checks):
    states = [row["status"] for row in checks]
    if "fail" in states:
        return "fail"
    if not states or any(value in ("incomplete", "not_applicable") for value in states):
        return "incomplete"
    return "pass"


def _check(cid, label, value, limit, unit, comparison=">=", reason="", required=True):
    if value is None:
        status = "incomplete" if required else "not_required"
    elif limit is None:
        status = "reported"
    else:
        ok = value + 1e-12 >= limit if comparison == ">=" else value <= limit + 1e-12
        status = "pass" if ok else "fail"
    return {"id": cid, "label": label, "status": status, "value": value, "limit": limit,
            "unit": unit, "comparison": comparison, "reason": reason}


def _match(record, point):
    if not isinstance(record, dict):
        return False
    planned = record.get("plan_point")
    pid = record.get("point_id", planned.get("point_id") if isinstance(planned, dict) else None)
    if pid is not None:
        return pid == point["point_id"]
    if point["measurement_kind"] == "no_load":
        return False
    acv, acf, current = (efficiency_number(record.get(k)) for k in ("ac_v", "ac_f", "cur"))
    if any(v is None for v in (acv, acf, current)):
        return False
    if not (math.isclose(acv, point["ac_v"], abs_tol=.01) and math.isclose(acf, point["ac_f"], abs_tol=.01)
            and math.isclose(current, point["current"], abs_tol=1e-6)):
        return False
    return point["pd_v"] is None or efficiency_number(record.get("pd_v")) == point["pd_v"]


def _identifier(value):
    return isinstance(value, str) and bool(value.strip())


def _run_context_error(record, standard):
    """Require provenance from the raw record, not freshly normalized product."""
    meta = record.get("energy_efficiency_meta")
    if not isinstance(meta, dict):
        return "缺少有效的冻结运行元数据，不能按新版规则评价旧记录"
    run_id, meta_run = record.get("run_id"), meta.get("run_id")
    if not _identifier(run_id) or not _identifier(meta_run) or run_id != meta_run:
        return "记录run与冻结元数据run缺失或不一致"
    frozen_standard = meta.get("standard")
    if (meta.get("rules_version") != standard["rule_revision"] or not isinstance(frozen_standard, dict)
            or frozen_standard.get("rule_revision") != standard["rule_revision"]):
        return "冻结规则版本缺失或过期；旧连接态空载记录不能按新版规则自动评价"
    if frozen_standard.get("id") != standard["id"] or meta.get("standard_ids") != [standard["id"]]:
        return "冻结标准与当前评价标准不一致"
    return ""


def _evidence_run_ids(record):
    run_id = record.get('run_id')
    owners = {run_id} if _identifier(run_id) else set()
    continuation = record.get('continuation')
    if (isinstance(continuation, dict) and continuation.get('kind') == 'no_load_only'
            and continuation.get('source_run_id') == record.get('run_id')
            and _identifier(continuation.get('task_id'))):
        owners.add(continuation['task_id'])
    return owners


def _cc_voltage_valid(sample):
    value = efficiency_number(sample.get('voltage_v')) if isinstance(sample, dict) else None
    return value is not None and abs(value) <= CC_RELEASE_MAX_VOLTAGE_V


def _no_load_connection_error(record, product=None):
    if record.get("measurement_kind") != "no_load" or record.get("measurement_source") != "ac_input_only":
        return "缺少独立空载输入测量标识；仅设定0 A不能替代空载核验"
    if record.get("measurement_method") != "integration":
        return "空载需要完整输入功率积分窗口，瞬时读数不能参与空载门限评价"
    meta = record.get('energy_efficiency_meta')
    method = meta.get('method') if isinstance(meta, dict) else None
    ordinary = isinstance(method, dict) and method.get('use_long_no_load_integration') is False
    if ordinary:
        seconds = efficiency_number(method.get('ordinary_no_load_integration_s'))
        if (record.get('no_load_acquisition_policy') != 'ordinary_efficiency'
                or method.get('no_load_acquisition_policy') != 'ordinary_efficiency'
                or seconds is None or not 1 <= seconds <= 120
                or any(efficiency_number(record.get(key)) != seconds
                       for key in ('integration_s', 'measurement_duration_s'))):
            return '普通效率空载的积分时间或采集来源与冻结方法不一致'
    elif any((efficiency_number(record.get(field)) or 0) < 300
             for field in ('integration_s', 'measurement_duration_s')):
        return "空载积分设定及实际测量时长均须为不少于300秒的有限值"
    proof = record.get("no_load_connection")
    if not isinstance(proof, dict):
        return "缺少本次运行的CC释放核验或输出断线确认"
    electronic_load = ordinary and isinstance(product, dict) and product.get('output_type') == 'fixed'
    if electronic_load:
        if (proof.get('state') != 'load_off_acknowledged'
                or proof.get('source') != 'electronic_load_command_ack'
                or proof.get('output_off_ack') is not True or proof.get('current_zero_ack') is not True):
            return '普通效率固定输出空载缺少电子负载OFF/0A确认'
    elif proof.get('state') == 'cc_released_verified':
        if (not isinstance(product, dict) or product.get('output_type') != 'adjustable'
                or proof.get('source') != 'km003c_usb_adc'
                or (not ordinary and (proof.get('checkpoint_kind') != 'energy_no_load_cc_release'
                    or efficiency_number(proof.get('threshold_v')) != CC_RELEASE_MAX_VOLTAGE_V))):
            return 'CC释放核验的产品类型、来源或电压门槛无效'
        release = proof.get('release')
        samples = release.get('samples') if isinstance(release, dict) else None
        if (not isinstance(release, dict) or release.get('status') != 'verified'
                or release.get('method') != 'pdm_close_vbus_verified'
                or not isinstance(samples, list) or len(samples) < 3
                or not all(_cc_voltage_valid(sample) for sample in samples)):
            return '缺少CC释放后的连续低压核验证据'
        if any(not isinstance(proof.get(key), dict) or proof[key].get('status') != 'measured'
               or proof[key].get('source') != 'km003c_usb_adc' or not _cc_voltage_valid(proof[key])
               for key in ('before', 'after')):
            return '空载积分前后VBUS未确认关闭，不能评价空载功耗'
        during = proof.get('during')
        if (proof.get('monitor_interval_s') != 5 or not isinstance(during, list) or not during
                or any(not isinstance(sample, dict) or sample.get('status') != 'measured'
                       or sample.get('source') != 'km003c_usb_adc' or not _cc_voltage_valid(sample)
                       for sample in during)):
            return '缺少空载积分期间的持续低VBUS核验，不能评价空载功耗'
    elif (ordinary or proof.get("state") != "operator_confirmed_detached" or proof.get("source") != "operator_checkpoint"
          or proof.get("checkpoint_kind") != "energy_no_load_detach" or not _identifier(proof.get("checkpoint_id"))):
        return "空载CC释放核验或断线确认无效"
    if not _identifier(proof.get("run_id")) or proof["run_id"] not in _evidence_run_ids(record):
        return "空载状态证据不属于本次运行或其空载续测"
    if not electronic_load:
        confirmed_at = proof.get("confirmed_at")
        try:
            stamp = datetime.fromisoformat(confirmed_at.replace("Z", "+00:00")) if isinstance(confirmed_at, str) else None
            if stamp is None or stamp.tzinfo is None or stamp.utcoffset() is None:
                return "空载断线确认时间缺失或无有效时区"
        except (ValueError, TypeError, OverflowError):
            return "空载断线确认时间缺失或无有效时区"
    if record.get("pd_v") is not None:
        return "独立断线空载不能携带协商电压档位"
    # The acquisition stores DC quantities as None. A detached fixed supply can
    # still produce voltage: Vout is irrelevant to this input-only criterion.
    # A positive output current/power, however, contradicts the declaration.
    for field in ("iout", "pout"):
        if record.get(field) is not None and efficiency_number(record[field]) != 0:
            return "断线空载应只采输入有功功率，不能沿用非零输出电流/功率读数"
    return ""


def _measured(record, point, product, sid):
    status = str(record.get("measurement_status", "")).lower()
    quality = record.get("quality")
    bad_quality = (quality is False
                   or (isinstance(quality, str) and quality in ("failed", "invalid", "bad", "suspect"))
                   or (isinstance(quality, dict) and (quality.get("ok") is False or quality.get("valid") is False)))
    if (record.get("valid") is False or record.get("converged") is False
            or status not in ("", "ok", "success", "completed", "valid", "measured", "pass")
            or bad_quality or record.get("error") or record.get("error_reason") or record.get("failure_reason")):
        return None, "该点采集失败、未收敛或质量无效"
    for field, target in (("ac_v", point["ac_v"]), ("ac_f", point["ac_f"])):
        value = efficiency_number(record.get(field))
        if value is None or not math.isclose(value, target, rel_tol=.01):
            return None, "输入电压/频率缺失或不符合本标准工况"
    set_current = efficiency_number(record.get("cur", point["current"]))
    if set_current is None or not math.isclose(set_current, point["current"], abs_tol=1e-6):
        return None, "冻结工况与负载设定不一致"
    if point["pd_v"] is not None and efficiency_number(record.get("pd_v")) != point["pd_v"]:
        return None, "协议电压档位缺失或不符合冻结工况"
    pin = efficiency_number(record.get("pin"))
    if pin is None or pin < 0 or (point["load_percent"] and pin <= 0):
        return None, "输入有功功率缺失或无效"
    if point["load_percent"] == 0:
        reason = _no_load_connection_error(record, product)
        if reason:
            return None, reason
        return {"pin": pin, "efficiency": None, "pf": None}, ""
    voltage, current = efficiency_number(record.get("vout")), efficiency_number(record.get("iout"))
    if voltage is None or current is None or voltage <= 0 or current < 0:
        return None, "输出电压/电流缺失或无效"
    if abs(voltage - point["voltage"]) > point["voltage"] * point["voltage_identity_tolerance_pct"] / 100 + 1e-9:
        return None, "实测输出电压与铭牌/协议档位不一致，未通过工程工况身份校验"
    tolerance = point["load_current_tolerance_A"]
    if abs(current - point["current"]) > tolerance + 1e-9:
        return None, "实测负载电流超出本负载点容差"
    vi_product = voltage * current
    reported_pout = efficiency_number(record.get("pout"))
    if reported_pout is None or reported_pout < 0:
        return None, "缺少有效的实测输出有功功率，不能用平均V×平均I代替窗口平均功率"
    if not math.isclose(reported_pout, vi_product, rel_tol=.03, abs_tol=.01):
        return None, "输出功率与实测V×I不一致或无效"
    # Mean(v*i) from a sampled/integrated window is not mean(v)*mean(i).
    pout = reported_pout
    if pout > pin * (1 + 1e-9):
        return None, "测量得到效率超过100%，应检查采集/单位"
    corrected = pout
    if sid.startswith(_CN_PREFIX) and product["measurement_point"] == "usb_receptacle":
        if product.get("output_cable_supplied") is not False:
            return None, "国内端口测量需确认厂家不配输出线才可采用参考线损；配线产品应测线末端"
        rated_current = point["rated_current"]
        resistance = .170 if rated_current <= 3 else .110 if rated_current <= 6 else .750 / rated_current
        corrected -= current * current * resistance
    if sid == _EU25 and product["output_type"] == "adjustable":
        if product["measurement_point"] != "usb_receptacle":
            return None, "未来ErP USB-PD需要端口测量及规定线损修正，当前测量位置不能确定修正"
        max_current = max(r["current"] for r in product["output_profiles"])
        corrected -= current * current * (.130 if max_current <= 3 else .100)
    if corrected < 0:
        return None, "线损修正后输出功率为负，测量无效"
    pf = efficiency_number(record.get("pf"))
    if pf is not None and not 0 <= pf <= 1:
        pf = None
    return {"pin": pin, "pout": pout, "corrected_pout": corrected, "efficiency": corrected / pin, "pf": pf}, ""


def assess_energy_efficiency(records, product, standard_ids):
    """Compare complete frozen groups. Bad/missing points can never turn green."""
    try:
        plan = build_energy_efficiency_plan(product, standard_ids)
    except (ValueError, TypeError) as error:
        return {"status": "not_applicable", "threshold_status": "not_applicable", "compliance_status": "not_assessed",
                "groups": [], "checks": [], "method_limitations": list(_METHOD_LIMITATIONS), "warnings": [str(error)],
                "missing_points": [], "invalid_records": [], "product": deepcopy(product), "standard": None}
    if plan.get('schema_version') == 3:
        from .energy_multiport import assess_multiport
        return assess_multiport(records, product, standard_ids, list_energy_efficiency_standards())
    if plan.get('schema_version') == 2:
        from .energy_multi import assess_multi
        return assess_multi(records, product, standard_ids, build_energy_efficiency_plan,
                            assess_energy_efficiency)
    result = {key: deepcopy(plan[key]) for key in ("standard", "product", "method_limitations", "warnings", "rules_version")}
    result.update(groups=[], checks=[], missing_points=[], invalid_records=[], compliance_status="not_assessed")
    raw = records if isinstance(records, (list, tuple)) else []
    run_ids = set()
    for row in raw:
        if not isinstance(row, dict):
            continue
        meta = row.get("energy_efficiency_meta")
        run_id = row.get("run_id") or (meta.get("run_id") if isinstance(meta, dict) else None)
        if run_id is not None:
            run_ids.add(str(run_id))
    if len(run_ids) > 1:
        result["warnings"].append("记录来自多个测试run，禁止拼接为一次四点平均")
        raw = []
    values, pf_policies = {}, {}
    for point in plan["points"]:
        candidates = [row for row in raw if _match(row, point)]
        if len(candidates) != 1:
            reason = "缺少该工况" if not candidates else "该工况有重复记录，须先明确有效采样或重测记录"
            if not candidates and point["measurement_kind"] == "no_load":
                reason = "缺少独立断线空载工况；旧档位0 A记录不能替代"
            result["missing_points"].append({"point_id": point["point_id"], "reason": reason})
            continue
        reason = _run_context_error(candidates[0], plan["standard"])
        value = None
        if not reason:
            value, reason = _measured(candidates[0], point, plan["product"], plan["standard"]["id"])
        if value is None:
            result["invalid_records"].append({"point_id": point["point_id"], "reason": reason})
        else:
            values[point["point_id"]] = value
            pf_policies[point["point_id"]] = candidates[0]["energy_efficiency_meta"].get("pf_policy")
    for frozen_group in plan["groups"]:
        group = deepcopy(frozen_group)
        gid = group["id"]
        point_rows = [p for p in plan["points"] if p["group_id"] == gid]
        four = [values.get(f"{gid}:{load}") for load in (100, 75, 50, 25)]
        average = sum(row["efficiency"] for row in four) / 4 if all(row is not None for row in four) else None
        checks = [_check("average_efficiency", "四点平均效率", None if average is None else average * 100,
                         group["average_efficiency_min"] * 100, "%", reason="η25、η50、η75、η100算术平均；10%不参与")]
        if any(row["load_percent"] == 10 for row in point_rows):
            value = values.get(f"{gid}:10")
            limit = group["low_load_efficiency_min"]
            checks.append(_check("low_load_efficiency", "10%负载效率", None if value is None else value["efficiency"] * 100,
                                 None if limit is None else limit * 100, "%", reason="仅披露、无门限" if limit is None else "独立于四点平均"))
        if group["no_load_max_W"] is not None:
            no_load_point_id = group["no_load_point_id"]
            point_rows.extend(p for p in plan["points"] if p["point_id"] == no_load_point_id)
            value = values.get(no_load_point_id)
            measured_pin = None if value is None else value["pin"]
            reason = next((item["reason"] for item in result["invalid_records"] + result["missing_points"]
                           if item["point_id"] == no_load_point_id), "输出状态核验后，仅测AC输入有功功率")
            check = _check("no_load_power", "空载输入有功功率", measured_pin, group["no_load_max_W"], "W", "<=", reason=reason)
            check["point_id"] = no_load_point_id
            candidates = group.get("no_load_candidate_limits_W")
            if candidates and value is not None:
                check["candidate_limits"] = candidates
                check["reason"] = "DOE跨功率段自适应空载分档需确认；该判定是保守研发处理"
                check["status"] = "pass" if value["pin"] <= min(candidates) else "fail" if value["pin"] > max(candidates) else "incomplete"
            checks.append(check)
        if group["rated_pf_min"] is not None:
            value = values.get(f"{gid}:100")
            pf = None if value is None else value["pf"]
            pf_check = _check("rated_power_factor", "额定负载功率因数", pf, group["rated_pf_min"], "", ">=")
            if group.get("rated_pf_basis"):
                pf_check["point_id"] = group["rated_pf_point_id"]
                pf_check["reason"] = "按参考文件最高电压档100%负载PF判定"
                if pf_check["status"] == "pass" and pf_policies.get(f"{gid}:100") != plan["pf_policy"]:
                    pf_check.update(status="incomplete", reason="旧记录未冻结本版PF选点依据，不能自动改判为通过")
            if group.get("rated_pf_voltage_pending"):
                pf_check.update(status="incomplete", reason="最高电压档功率与整机最大功率的PF分档冲突，需确认适用条件")
            checks.append(pf_check)
        group.update(checks=checks, points=[dict(p, measured=values.get(p["point_id"])) for p in point_rows], status=_status(checks))
        result["groups"].append(group)
        result["checks"].extend(dict(c, group_id=gid) for c in checks)
    result["threshold_status"] = _status(result["checks"])
    # Even a numerically complete group cannot cover a missing required point.
    if (result["missing_points"] or result["invalid_records"]) and result["threshold_status"] == "pass":
        result["threshold_status"] = "incomplete"
    result["status"] = result["threshold_status"]
    return result
