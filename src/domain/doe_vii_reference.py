"""User workbook DOE VII comparison; no regulatory compliance claim."""
from copy import deepcopy
import math

ID = "doe_level_vii"
REVISION = "doe-vii-workbook-2026-11-17.1"


def standard_metadata():
    return dict(selectable=True, required_acs=[dict(voltage=115.0, frequency=60.0), dict(voltage=230.0, frequency=50.0)], id=ID, name="美国 DOE Level VII", region="US", status="reference",
                application_date=None, source_status="user_reference_workbook",
                required_ac=dict(voltage=115.0, frequency=60.0),
                sources=[dict(title="研发参考表 B")],
                notes=["用户工作簿研发门限，不表示现行美国法规或认证合规。",
                       "115 V/60 Hz及230 V/50 Hz均须完成；空载按独立测量结果比较。"])


def average_limit(power, low):
    if power <= 1:
        return .517 * power + .091 if low else .5 * power + .169
    if power <= 49:
        return (.0834 * math.log(power) - .0011 * power + .609 if low
                else .071 * math.log(power) - .00115 * power + .67)
    return .88 if low else .89


def no_load_limit(power):
    return .075 if power <= 49 else .15


def dual_ac(points, groups):
    """Give every AC branch independent point/group identities, including no-load."""
    all_points, all_groups = [], []
    for voltage, frequency in ((115.0, 60.0), (230.0, 50.0)):
        suffix = f":ac:{voltage:g}V:{frequency:g}Hz"
        identity = {point["point_id"]: (point["group_id"] + suffix + ":" + str(point["load_percent"]) if point["phase"] == "active" else point["point_id"] + suffix) for point in points}
        group_identity = {group["id"]: group["id"] + suffix for group in groups}
        for original in points:
            point = deepcopy(original)
            point.update(point_id=identity[point["point_id"]], ac_v=voltage, ac_f=frequency)
            point["group_id"] = group_identity.get(point["group_id"], identity.get(point["group_id"], point["group_id"] + suffix))
            all_points.append(point)
        for original in groups:
            group = deepcopy(original)
            group["id"] = group_identity[group["id"]]
            group["label"] += f" / {voltage:g} V {frequency:g} Hz"
            group.update(ac_v=voltage, ac_f=frequency)
            if "point_ids" in group:
                group["point_ids"] = [identity[pid] for pid in group["point_ids"]]
            if "no_load_point_id" in group:
                group["no_load_point_id"] = identity[group["no_load_point_id"]]
            all_groups.append(group)
    all_points.sort(key=lambda point: point["phase"] == "no_load")
    return all_points, all_groups
