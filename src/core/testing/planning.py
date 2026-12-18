"""Pure efficiency point ordering, independent of hardware and threads."""
def _sort_vf_groups(vf_groups):
    """效率测试执行顺序: 按输入电压从小到大编排 (同电压按频率升序), 保留原配置组号。

    输入: [(组号, V, Hz), ...] (来自 parse_vf_groups)
    排序稳定: 同 (V, Hz) 的组保持原相对顺序。
    """
    return sorted(vf_groups, key=lambda g: (g[1], g[2]))

def _eff_power_proxy(pd_v, cur, use_pd):
    """效率测试排序的功率代理: PD 档用 pd_v×cur, 适配器档用 cur (输出电压固定, 功率∝电流)。
    用户要求「功率大优先」: 无需真实瓦数, 只需一个与功率同单调的排序可用量。"""
    if use_pd and pd_v is not None:
        return (pd_v or 0.0) * (cur or 0.0)
    return cur or 0.0

def _ordered_eff_points(vf_groups, pd_v_list, currents, pd_currents, use_pd):
    """效率测试执行顺序重排 (修复143): 功率大的点优先测, 功率优先级高于输入电压;
    同功率下输入电压低优先、频率升序, 平局保持原配置顺序 (稳定排序)。

    排序两级 (档位聚簇 + 档内电流降序):
      * 档位 (AC组 × PD电压): 按该档最大功率代理降序 — 大功率档位整体先测,
        保证「功率优先级高于输入电压」(高功率档位无论输入电压高低都提前);
        同峰值功率档位再按输入电压升序、频率升序。
      * 档内电流: 按功率代理降序 — 同档内大功率点先测。
    同一 (AC组, PD档) 的电流点保持连续, 避免测试中因功率穿插频繁切档/重协商。

    输入: vf_groups=[(组号,V,Hz)], pd_v_list=[pd_v|None], currents=[A],
          pd_currents={pd_v:[A]}(可空), use_pd=bool
    返回: 全局扁平点列表 [(gi, grp_no, v, f, pd_v, cur), ...], 按执行顺序排布。
          功率代理: PD 档 pd_v×cur, 适配器档(None) cur。"""
    def _curs_of(pdv):
        if use_pd and pdv is not None and pd_currents and pdv in pd_currents:
            return list(pd_currents[pdv])
        return list(currents)

    # 档位分组: key = (gi, grp_no, v, f, pd_v) + 档内电流列表 + 峰值功率
    groups = []
    for gi, (grp_no, v, f) in enumerate(vf_groups):
        for pdv in pd_v_list:
            curs = _curs_of(pdv)
            if not curs:
                continue
            peak = max((_eff_power_proxy(pdv, c, use_pd) for c in curs), default=0.0)
            groups.append((gi, grp_no, v, f, pdv, curs, peak))
    # 档位排序: 主 历史档峰值功率降序, 次 输入电压升序、频率升序 (稳定)
    groups.sort(key=lambda g: (-g[6], g[2], g[3]))
    # 展开: 档内电流按功率代理降序
    points = []
    for gi, grp_no, v, f, pdv, curs, _peak in groups:
        scurs = sorted(curs, key=lambda c: -_eff_power_proxy(pdv, c, use_pd))
        for cur in scurs:
            points.append((gi, grp_no, v, f, pdv, cur))
    return points
