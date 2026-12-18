# -*- coding: utf-8 -*-
"""Finite OCP decisions and bounded decimal-index current grids.

The legacy starting-current and fine-window functions remain compatible entry
points. The executable scanner requires fresh multi-sample evidence before it
uses these decisions; a missing voltage is never a successful nontrip probe.
"""
from decimal import Decimal, ROUND_CEILING
import math
from typing import Optional

from src.utils.logger import log as _log

# OCP 两级扫描的步进常量（与 test_engine._ocp_test_loop 保持一致）
# 起始电流基于额定电流(见 compute_start_from_rated), 故粗扫用 0.1A 即可快速逼近;
# 精扫 0.01A + 回退确认得到 ±0.01A 精度。
COARSE_STEP = 0.1   # A 粗扫步进
FINE_STEP = 0.01    # A 精扫步进（±0.01A 精度）

# 常见 PD 电压（用于 KM003C 重启检测; 含 EPR 高压档 36/48V, tuple 防止误改）
PD_VOLTAGES = (5, 9, 12, 15, 20, 28, 36, 48)

# 电压突变阈值：大于该值视为可能的 KM003C 重启（而非逐渐下降）
RESTART_VOLTAGE_CHANGE = 3.0  # V

# 重启检测时：当前电压接近另一个 PD 电压的容差
RESTART_MATCH_TOLERANCE = 1.5  # V


def compute_drop_threshold(v_no_load: float, ocp_threshold_pct: float) -> float:
    """计算 OCP 掉电判定阈值。

    当 Vout 跌落到空载电压的 (ocp_threshold_pct / 100) 以下时判定为 OCP 触发。
    与 test_engine.py 原逻辑等价：drop_threshold = v_no_load * (pct / 100.0)。
    """
    # 参数守卫: 非正阈值下 OCP 永不触发 (收敛到 0, 与负阈值语义一致, 防止非法配置)
    percentage = finite_voltage(ocp_threshold_pct)
    if finite_voltage(v_no_load) is None or percentage is None or not 0 < percentage <= 100:
        return 0.0
    return v_no_load * (percentage / 100.0)


def compute_pd_voltage_tolerance(pdv: float) -> float:
    """计算 PD 协商电压的容差：10% 或 1V，取较大值。

    与 test_engine.py 原逻辑等价：voltage_tolerance = max(pdv * 0.1, 1.0)。
    """
    return max(pdv * 0.1, 1.0)


def is_ocp_triggered(v_now: Optional[float], drop_threshold: float) -> bool:
    """判定当前电压是否已触发 OCP（Vout < 阈值）。

    与 test_engine.py 原逻辑等价：v_now is not None and v_now < drop_threshold。
    v_now 为 None（读取失败）时不判定为触发。
    """
    return (finite_voltage(v_now) is not None and finite_voltage(drop_threshold) is not None
            and drop_threshold > 0 and v_now < drop_threshold)


def finite_voltage(value):
    """Missing, negative and nonfinite readings never become a valid voltage."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        voltage = float(value)
    except (ValueError, OverflowError):
        return None
    return voltage if math.isfinite(voltage) and voltage >= 0 else None


def current_grid(start, end, step, limit=500):
    """Closed decimal-index grid, including a clipped endpoint when necessary.

    Build the complete bounded grid before issuing any current commands. Repeated
    float additions may miss an endpoint or exceed it; this grid does neither.
    """
    values = (start, end, step)
    if any(finite_voltage(v) is None for v in values):
        raise ValueError('扫描电流与步进必须为有限数值')
    if start < 0 or end < start or end > 30 or step <= 0:
        raise ValueError('扫描区间或步进无效')
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError('扫描步数上限无效')
    low, high, delta = map(lambda v: Decimal(str(v)), values)
    intervals = int(((high - low) / delta).to_integral_value(rounding=ROUND_CEILING))
    if intervals + 1 > limit:
        raise ValueError('扫描区间需要%d步，超过剩余步数上限%d' % (intervals + 1, limit))
    return tuple(float(min(high, low + delta * index)) for index in range(intervals + 1))


def pd_voltage_matches(v_no_load: float, pdv: float) -> bool:
    """判定实测空载电压是否匹配请求的 PD 电压（在容差内）。"""
    if finite_voltage(v_no_load) is None or finite_voltage(pdv) is None or pdv <= 0:
        return False
    tolerance = compute_pd_voltage_tolerance(pdv)
    return abs(v_no_load - pdv) <= tolerance


def detect_km003c_restart(v_now: Optional[float],
                           v_prev: Optional[float],
                           pdv: Optional[float]) -> bool:
    """检测 KM003C 可能重启：电压突然跳变到另一个 PD 电压。

    真正的重启特征：电压从接近目标值突然跳变到另一个 PD 电压（变化 > 3V），
    且新电压接近某个不同于 pdv 的常见 PD 电压（容差 1.5V）。

    与 test_engine.py 2778-2784 行逻辑一致。任一输入为 None 时不判定。
    """
    if (finite_voltage(v_now) is None or finite_voltage(v_prev) is None
            or finite_voltage(pdv) is None):
        return False
    if not pd_voltage_matches(v_prev, pdv):
        return False  # 已处于降压/折返，不能据相邻降压样本推断从目标档重启。
    if abs(v_now - v_prev) <= RESTART_VOLTAGE_CHANGE:
        return False  # 电压变化不大，非重启特征
    # 检查是否接近另一个 PD 电压
    for other_pd_v in PD_VOLTAGES:
        if other_pd_v != pdv and abs(v_now - other_pd_v) < RESTART_MATCH_TOLERANCE:
            return True
    return False


# ----------------------------------------------------------------------------
#  两级自适应扫描 + 额定电流起始点，从 _ocp_test_loop 抽取为纯函数以便回归。
#  起始电流由额定电流决定(compute_start_from_rated); 粗扫触发 → 回退一个粗扫
#  步进作为精扫起始; 精扫上限收敛到粗扫触发点。
# ----------------------------------------------------------------------------


def compute_start_from_rated(rated_current, factor: float = 1.0) -> float:
    """按额定电流计算 OCP 扫描起始电流。

    OCP 触发点通常高于额定电流(实测≈1.2×)，故从 额定×factor 起始、0.1A 粗扫
    即可快速逼近，省去从固定 1A 起步的多余扫描。下限 0.1A。
    """
    if isinstance(rated_current, bool) or isinstance(factor, bool):
        return 0.1
    try:
        start = float(rated_current) * float(factor)
    except (TypeError, ValueError, OverflowError):
        _log('[OCP] compute_start_from_rated: 额定电流非法, 回退 0.1A (rated=%r factor=%r)'
             % (rated_current, factor))
        return 0.1
    return max(0.1, start) if math.isfinite(start) else 0.1


def fine_scan_start(coarse_trigger: Optional[float],
                    coarse_step: float = COARSE_STEP) -> float:
    """两级扫描：粗扫触发后，精扫阶段的起始电流。

    回退一个粗扫步进到“上一个未触发点”，下限 0。等价于：
        fine_start = max(0.0, coarse_trigger - coarse_step)
    粗扫未触发 (None) 时返回 0.0。
    """
    if coarse_trigger is None:
        return 0.0
    return max(0.0, coarse_trigger - coarse_step)


def fine_scan_end(coarse_trigger: Optional[float], max_current: float) -> float:
    """两级扫描：精扫阶段的电流上限。

    上限收敛到粗扫触发点（缩小搜索区间），且不超过 max_current；若粗扫未触发
    则回退到 max_current。
    """
    if coarse_trigger is None:
        return max_current
    return min(coarse_trigger, max_current)
