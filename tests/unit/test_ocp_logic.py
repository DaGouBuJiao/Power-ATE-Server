# -*- coding: utf-8 -*-
"""OCP 纯决策逻辑的单元测试（无需硬件）。

覆盖 src/core/ocp_logic.py 的触发判定、阈值计算、PD 电压容差与 KM003C 重启检测。
这些不变量原内联于 test_engine._ocp_test_loop，现抽取后可回归。
"""
import math

import pytest

from src.core.ocp_logic import (
    COARSE_STEP, FINE_STEP,
    compute_drop_threshold, compute_pd_voltage_tolerance, is_ocp_triggered,
    pd_voltage_matches, detect_km003c_restart, compute_start_from_rated,
    fine_scan_start, fine_scan_end,
)


class TestDropThreshold:
    """掉电判定阈值 = 空载电压 × (阈值百分比 / 100)。"""

    def test_basic_20pct(self):
        # v_no_load=5.0V, 阈值20% → 1.0V
        assert compute_drop_threshold(5.0, 20) == pytest.approx(1.0)

    def test_higher_threshold_more_sensitive(self):
        # 阈值百分比越高 → 阈值电压越高 → OCP 触发越早（更敏感）
        assert compute_drop_threshold(5.0, 50) > compute_drop_threshold(5.0, 20)

    def test_zero_no_load(self):
        assert compute_drop_threshold(0.0, 20) == 0.0

    def test_communicaton_md_verified_value(self):
        # communicaton.md 记录的实机值: v_no_load≈0.0661, 阈值20% → 0.01322
        assert compute_drop_threshold(0.066113767, 20) == pytest.approx(0.0132227534, rel=1e-6)


class TestPdVoltageTolerance:
    """PD 电压容差 = max(pdv × 0.1, 1.0)。"""

    def test_high_voltage_uses_10pct(self):
        # 20V → 2.0V (>1.0)
        assert compute_pd_voltage_tolerance(20) == pytest.approx(2.0)

    def test_low_voltage_uses_1v_floor(self):
        # 5V → 0.5V, 但 floor=1.0 → 1.0
        assert compute_pd_voltage_tolerance(5) == pytest.approx(1.0)

    def test_boundary_10v(self):
        # 10V → 1.0V, 恰好等于 floor
        assert compute_pd_voltage_tolerance(10) == pytest.approx(1.0)


class TestIsOcpTriggered:
    """OCP 触发判定：v_now 不为 None 且 v_now < drop_threshold。"""

    def test_triggered_when_below_threshold(self):
        assert is_ocp_triggered(0.5, 1.0) is True

    def test_not_triggered_when_above_threshold(self):
        assert is_ocp_triggered(1.5, 1.0) is False

    def test_not_triggered_at_exact_threshold(self):
        # v_now == drop_threshold 不触发（严格小于）
        assert is_ocp_triggered(1.0, 1.0) is False

    def test_none_voltage_not_triggered(self):
        # 读取失败（None）不判定为触发
        assert is_ocp_triggered(None, 1.0) is False

    @pytest.mark.parametrize('value', [True, -1, math.nan, math.inf, '1'])
    def test_invalid_voltage_or_threshold_never_triggers(self, value):
        assert is_ocp_triggered(value, 1) is False
        assert is_ocp_triggered(0, value) is False

    @pytest.mark.parametrize('value', [True, -1, math.nan, math.inf, '1'])
    def test_invalid_baseline_never_creates_nonfinite_threshold(self, value):
        assert compute_drop_threshold(value, 20) == 0


class TestPdVoltageMatches:
    def test_match_within_tolerance(self):
        # 请求 9V, 实测 9.5V, 容差 1.0V → 匹配
        assert pd_voltage_matches(9.5, 9) is True

    def test_mismatch_beyond_tolerance(self):
        # 请求 9V, 实测 5V, 容差 1.0V → 不匹配（KM003C 重启场景）
        assert pd_voltage_matches(5.0, 9) is False

    def test_exact_match(self):
        assert pd_voltage_matches(9.0, 9) is True


class TestDetectKm003cRestart:
    """KM003C 重启检测：电压突变 > 3V 且接近另一个 PD 电压。"""

    def test_restart_to_other_pd_voltage(self):
        # 请求 9V, 电压从 9.0 跳变到 5.0（变化 4V > 3V, 接近 5V）→ 重启
        assert detect_km003c_restart(5.0, 9.0, 9) is True

    def test_gradual_drop_not_restart(self):
        # 电压从 9.0 降到 8.5（变化 0.5V < 3V）→ 非重启（正常 OCP 跌落）
        assert detect_km003c_restart(8.5, 9.0, 9) is False

    def test_jump_to_non_pd_voltage_not_restart(self):
        # 电压跳变到 7.0（变化 2V < 3V）→ 非重启；跳到 13.5（变化 4.5V, 不接近任何 PD 电压）→ 非重启
        assert detect_km003c_restart(13.5, 9.0, 9) is False

    def test_none_inputs_not_restart(self):
        assert detect_km003c_restart(None, 9.0, 9) is False
        assert detect_km003c_restart(5.0, None, 9) is False
        assert detect_km003c_restart(5.0, 9.0, None) is False

    def test_restart_to_12v(self):
        # 请求 5V, 电压从 5.0 跳到 12.0 → 重启
        assert detect_km003c_restart(12.0, 5.0, 5) is True


class TestScanConstants:
    """两级扫描步进常量与 test_engine 保持一致。"""

    def test_coarse_step(self):
        assert COARSE_STEP == 0.1

    def test_fine_step(self):
        assert FINE_STEP == 0.01

    def test_steps_strictly_narrowing(self):
        # 两级扫描的核心不变量：粗扫步进 > 精扫步进
        assert COARSE_STEP > FINE_STEP


class TestComputeStartFromRated:
    """按额定电流计算起始电流 = 额定 × factor, 下限 0.1A。"""

    def test_factor_one_returns_rated(self):
        assert compute_start_from_rated(3.0, 1.0) == pytest.approx(3.0)
        assert compute_start_from_rated(5.0) == pytest.approx(5.0)

    def test_custom_factor(self):
        assert compute_start_from_rated(3.0, 0.9) == pytest.approx(2.7)

    def test_floor_at_0_1(self):
        assert compute_start_from_rated(0.0, 1.0) == 0.1
        assert compute_start_from_rated(0.05, 1.0) == 0.1

    def test_invalid_returns_floor(self):
        assert compute_start_from_rated(None) == 0.1
        assert compute_start_from_rated('x') == 0.1


class TestMidScanStartRemoved:
    """两级扫描已移除中调: mid_scan_start / MID_STEP 不应再导出。"""

    def test_mid_symbols_gone(self):
        import src.core.ocp_logic as ol
        assert not hasattr(ol, 'mid_scan_start')
        assert not hasattr(ol, 'MID_STEP')


class TestFineScanStart:
    """两级扫描：粗扫触发后精扫起始 = 回退一个粗扫步进（下限 0）。"""

    def test_falls_back_one_coarse_step(self):
        # 粗扫在 3.6A 触发 → 精扫从 3.5A 起（回退 0.1A）
        assert fine_scan_start(3.6, 0.1) == pytest.approx(3.5)

    def test_default_coarse_step(self):
        # 默认步进 = COARSE_STEP(0.1)
        assert fine_scan_start(5.0) == pytest.approx(4.9)

    def test_floor_at_zero(self):
        assert fine_scan_start(0.05, 0.1) == 0.0

    def test_custom_step(self):
        assert fine_scan_start(5.0, 0.5) == pytest.approx(4.5)


class TestFineScanEnd:
    """精调上限收敛到粗调触发点；粗调未触发则回退到 max_current。"""

    def test_uses_coarse_trigger(self):
        assert fine_scan_end(5.0, 10.0) == pytest.approx(5.0)

    def test_falls_back_to_max_current_when_no_coarse(self):
        assert fine_scan_end(None, 10.0) == pytest.approx(10.0)


class TestTwoLevelScanNarrowingInvariant:
    """两级扫描的“精扫区间收敛到粗扫触发点”不变量。"""

    def test_fine_window_within_one_coarse_step(self):
        coarse_trigger = 3.6
        fine_start = fine_scan_start(coarse_trigger, COARSE_STEP)
        fine_end = fine_scan_end(coarse_trigger, 10.0)
        assert fine_start <= fine_end == coarse_trigger
        assert (fine_end - fine_start) == pytest.approx(COARSE_STEP)


class TestScanRefactorEquivalence:
    """回归护栏：抽取函数必须与 _ocp_test_loop 原内联公式逐位等价。"""

    @pytest.mark.parametrize('ct,cs', [(3.6, 0.1), (0.05, 0.1), (0.1, 0.1), (12.34, 0.1)])
    def test_fine_start_matches_inline_formula(self, ct, cs):
        assert fine_scan_start(ct, cs) == max(0.0, ct - cs)

    @pytest.mark.parametrize('ct,mc', [(5.0, 10.0), (None, 10.0), (0.0, 8.0)])
    def test_fine_end_matches_inline_formula(self, ct, mc):
        assert fine_scan_end(ct, mc) == (ct if ct is not None else mc)

    @pytest.mark.parametrize('rated,factor', [(3.0, 1.0), (5.0, 1.0), (3.0, 0.9), (0.0, 1.0)])
    def test_start_from_rated_matches_formula(self, rated, factor):
        assert compute_start_from_rated(rated, factor) == max(0.1, rated * factor)
