from src.core.testing.commands import _run_test_command, _run_test_measure
"""DynamicFlow: explicit business boundary extracted from the engine facade."""
import datetime
import inspect
from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from src.core.testing.commands import _TestStopped
from .single_io import command, measure, wait
from .waveform_run import run_waveform_test
from .waveform_sampling import finite


class DynamicFlow:
    def _dyn_fixed_vdiv(self, vout, vpp_actual=None):
        """动态响应垂直档位: 优先基于实测 Vpp 自适应, 回退到基于 Vout 的固定档位。
        自适应公式: VDIV = Vpp/5 向上取标准档位 (波形占 ~5div, 留余量)。
        固定档位: Vout>19V → 1.5V/div; 9V<Vout≤19V → 1.0V/div; Vout≤9V → 0.5V/div。
        """
        # 标准档位表 (SDS5034X 1X探头上限 10V/div)
        _STD_STEPS = [0.1, 0.2, 0.5, 1.0, 1.5, 2.0, 5.0, 10.0]
        if finite(vpp_actual) and vpp_actual > 0:
            # 目标: Vpp 占约 5 div (留上下各 1.5div 余量)
            ideal = vpp_actual / 5.0
            for s in _STD_STEPS:
                if s >= ideal:
                    return s
            return _STD_STEPS[-1]
        # 回退: 基于 Vout 的固定档位
        try:
            v = abs(float(vout)) if vout is not None else 0.0
        except _TestStopped:
            raise
        except Exception:
            v = 0.0
        if v > 19.0:
            return 1.5
        if v > 9.0:
            return 1.0
        return 0.5

    def _prog_scale(self, channel, probe_vdiv=0.05, target_ratio=0.6):
        """Bounded scale adaptation; callers still verify final frame clipping."""
        steps = list(getattr(self.scope, '_VDIV_STEPS',
                     (.001, .002, .005, .01, .02, .05, .1, .2, .5, 1, 2, 5, 10)))
        probe = min(float(probe_vdiv), .05)
        if not finite(probe) or probe <= 0 or not finite(target_ratio) or not 0 < target_ratio < 1:
            return False, None, None, '自适应档位参数无效'
        vpp = None
        try:
            for round_index in range(4):
                _run_test_command(self, self.scope.write, 'C%d:VDIV %.6E V' % (channel, probe))
                wait(self, 1)
                for _ in range(3):
                    getter = (getattr(self.scope, 'get_measurements')
                              if inspect.getattr_static(self.scope, 'get_measurements', None) is not None else None)
                    if callable(getter):
                        raw = _run_test_measure(self, getter, channel)
                        vpp = raw.get('vpp') if isinstance(raw, dict) else None
                    else:  # Explicit old fake/custom adapter; native driver uses public getter.
                        vpp = self.scope._simp_val('PKPK')
                    if finite(vpp) and vpp >= 0:
                        break
                    wait(self, .3)
                if not finite(vpp) or vpp < 0:
                    smaller = [step for step in steps if step < probe * .999]
                    if not smaller or round_index == 3:
                        return False, None, None, '粗测无法读取有效Vpp'
                    probe = smaller[-1]
                    continue
                if vpp >= 5 * probe:
                    larger = [step for step in steps if step >= probe * 4]
                    if not larger or round_index == 3:
                        return False, probe, vpp, '波形仍可能削波，无法扩大档位'
                    probe = larger[0]
                    continue
                chosen = next((step for step in steps if step >= max(probe, vpp / (8 * target_ratio))), steps[-1])
                for _ in range(2):
                    _run_test_command(self, self.scope.write, 'C%d:VDIV %.6E V' % (channel, chosen))
                    wait(self, .12)
                    actual, _offset = _run_test_measure(self, self.scope.get_vdiv_ofst, channel)
                    if finite(actual) and abs(actual - chosen) <= max(1e-6, chosen * .02):
                        return True, chosen, vpp, 'OK'
                return False, chosen, vpp, '档位回读不一致'
        except _TestStopped:
            raise
        except Exception as error:
            return False, None, vpp, '档位自适应失败: %s' % error
        return False, None, vpp, '粗测次数耗尽'

    @staticmethod
    def _dyn_vdiff_valid(vmax, vmin):
        """Finite ordered extrema are data; DUT limits are a separate judgment."""
        return finite(vmax) and finite(vmin) and vmax >= vmin

    def _dyn_coarse_probe(self, channel, vout_ref):
        """粗测阶段: 大档位 + 极性自动探测, 读实际 Vmax/Vmin。
        负载仪只报幅值, 而被测设备相对示波器地可能是负极性 (实测有 -88V 设备),
        故先在 +Vout 窗口找信号, 未命中再试 -Vout 窗口。
        命中判定: PAVA 读数落在屏幕电压范围内 (离屏时 PAVA 返回的是垃圾值)。
        命中后若仍贴边界削波, 以实测中点重心居中逐步放大重试。
        返回 (vmax, vmin) 或 (None, None)。
        """
        try:
            _vout = abs(float(vout_ref)) if vout_ref else 5.0
        except _TestStopped:
            raise
        except Exception:
            _vout = 5.0
        _MAX_VDIV = 10.0
        # 修复104: 粗测档位从 0.5V/div 小档起步 (旧逻辑下限 2.0V/div —
        # 动态摆幅 ~1V 在 2V/div 下仅 0.3-0.7 格 → PAVA 小信号失效:
        # 返回 '****'/恒定等值 (12V 点实测恒 (10.9,10.9))/倒挂垃圾
        # (20V 点 (16.4,18.8)), 假命中后触发电平落在谷底之下永不触发
        # (实机 12V/20V 点全 None 根因)。0.5V/div 下摆幅 1.8-2.4 格,
        # 各电压档窗口均含信号 (20V 点窗 16~24V)。探测序列: 先小后大,
        # 0.5 命中大多数; 0.2/0.1 兜超小摆幅; 1.0/2.0 兜超大摆幅离屏。
        _vd_seq = [0.5, 0.2, 0.1, 1.0, 2.0, 4.0]

        # 修复117: 先配置屏幕测量项 — 粗测/采集共用 MEAS:SIMP:VAL?
        # 读固件持续计算并显示的显示值 (<0.1s/条), 替代 PAVA 现场重算 (2-4s/条);
        # 粗测读 2 参数从 ~6s 降到 ~1.5s。失败不影响后续 (采集段再配置一次兜底)。
        # (修复121: 复合命令 MEAS:SIMP:ITEM PKPK,ON;MAX,ON;MIN,ON 实测只执行
        # 第一条 — 截图只显示 Vpp; 拆独立命令与 setup_dynamic_measurements 一致)
        try:
            _run_test_command(self, self.scope.write, 'MEAS:MODE SIMP')
            _run_test_command(self, self.scope.write, 'MEAS:SIMP:SOUR C%d' % channel)
            _run_test_command(self, self.scope.write, 'MEAS:SIMP:CLE')
            _run_test_command(self, self.scope.write, 'MEAS:SIMP:ITEM PKPK,ON')
            _run_test_command(self, self.scope.write, 'MEAS:SIMP:ITEM MAX,ON')
            _run_test_command(self, self.scope.write, 'MEAS:SIMP:ITEM MIN,ON')
            wait(self, 0.1)
        except _TestStopped:
            raise
        except Exception:
            pass

        def _probe_window(center_v, vd_try):
            """设定窗口并读 Vmax/Vmin。返回 (vmax, vmin) 或 None(未命中/读数无效)。"""
            try:
                # (修复119 曾合并为一条复合命令 — 实测 0.5/0.2/0.1 档全 None:
                # `;TRIG:MODE AUTO` 分号继承 C3: 前缀 → C3:TRIG:MODE AUTO 无效,
                # 示波器错误状态影响后续查询; 回退独立命令, 命令合并收益 ~0.1s
                # 不值得承担该风险)
                _run_test_command(self, self.scope.write, 'C%d:VDIV %.6E V' % (channel, vd_try))
                wait(self, 0.05)
                _run_test_command(self, self.scope.write, 'C%d:OFST %.6E V' % (channel, -center_v))
                wait(self, 0.05)
                _run_test_command(self, self.scope.set_trigger_mode, 'AUTO', energize=False)
            except _TestStopped:
                raise
            except Exception:
                return None
            wait(self, 0.6)
            try:
                # 修复117: 读屏幕显示值 (SIMP:VAL 优先, PAVA 兜底) 一次拿
                # vmax/vmin — 每窗省 2 次 PAVA 现算 (~4-5s)
                _meas = _run_test_measure(self, self.scope.get_measurements, channel)
                _vmax = _meas.get('vmax') if _meas else None
                _vmin = _meas.get('vmin') if _meas else None
            except _TestStopped:
                raise
            except Exception:
                _vmax = _vmin = None
            if _vmax is None or _vmin is None:
                return None
            vmax, vmin = _vmax, _vmin
            # 修复104 有效性校验: PAVA 小信号假值 (等值/倒挂/摆幅过小) 一律拒绝,
            # 否则假命中 → 触发电平偏离真实摆幅 → SINGLE 永不触发。
            # 实测: 2V/div 下 12V 点恒 (10.9,10.9)、20V 点 (16.4,18.8) 倒挂、
            # 负窗口垃圾 (-4.49,-4.57) 摆幅 0.08V; 真实摆幅 ≥0.9V。
            if not DynamicFlow._dyn_vdiff_valid(vmax, vmin):
                return None
            top = center_v + 4.0 * vd_try
            bottom = center_v - 4.0 * vd_try
            margin = 0.2 * vd_try
            # 读数在屏内才可信 (离屏时 PAVA 返回垃圾值/边界钳位值)
            if vmin < bottom - margin or vmax > top + margin:
                return None
            return vmax, vmin

        # ---- 极性探测: 先正后负, 每极性按档位序列尝试 (修复104 小档起步) ----
        hit = None
        hit_vd = None
        for _sign in (1.0, -1.0):
            for _vd in _vd_seq:
                r = _probe_window(_sign * _vout, _vd)
                _elog("[TRACE] coarse polarity %+.0f vd=%.2f: %s" % (_sign, _vd, r))
                if r is not None:
                    hit = r
                    hit_vd = _vd
                    break
            if hit is not None:
                break
        if hit is None:
            _elog("[TRACE] coarse probe: 两种极性均未命中")
            return None, None
        vmax, vmin = hit
        # ---- 削波检查: 以实测中点居中, 贴边界则放大重试 (档位取命中窗口) ----
        _vd = hit_vd
        for _try in range(2):
            mid = (vmax + vmin) / 2.0
            top = mid + 4.0 * _vd
            bottom = mid - 4.0 * _vd
            near_edge = (vmin <= bottom + 0.15 * _vd) or (vmax >= top - 0.15 * _vd)
            if not near_edge or _vd >= _MAX_VDIV:
                break
            _vd = min(_vd * 2.0, _MAX_VDIV)
            r = _probe_window(mid, _vd)
            _elog("[TRACE] coarse expand try%d: vd=%.1f -> %s" % (_try, _vd, r))
            if r is not None:
                vmax, vmin = r
        _elog("[TRACE] coarse final: vmax=%.2f vmin=%.2f" % (vmax, vmin))
        return vmax, vmin

    @staticmethod
    def _dyn_ofst_range(vdiv):
        if vdiv <= 0.1:
            return 2.0
        if vdiv <= 1.0:
            return 20.0
        return 200.0

    def _dyn_setup_vertical(self, channel, vout_ref, vmax_c=None, vmin_c=None):
        """设置动态响应垂直档位与偏置: 先设VDIV, 再设OFST使波形居中。
        若提供粗测 vmax_c/vmin_c, VDIV 按实际摆幅自适应且 OFST 居中于中点;
        否则回退到 OFST=-Vout (假设纹波对称)。
        若实测偏置量化后仍能容纳完整粗测波形，重设该可实现中心一次并严格回读。
        返回真实 (vdiv_readback, ofst_readback)。
        """
        _vpp = None
        if finite(vmax_c) and finite(vmin_c) and vmax_c > vmin_c:
            _vpp = vmax_c - vmin_c
        vdiv = self._dyn_fixed_vdiv(vout_ref, vpp_actual=_vpp)
        if _vpp is not None:
            # 居中于实测 Vmax/Vmin 中点
            ofst = -((vmax_c + vmin_c) / 2.0)
        else:
            try:
                ofst = -float(vout_ref)
            except _TestStopped:
                raise
            except Exception:
                ofst = 0.0
        # 偏移范围约束: 小档位下 OFST 会被硬件钳位, 逐档放大直到偏移可设
        _STEPS = [0.1, 0.2, 0.5, 1.0, 1.5, 2.0, 5.0, 10.0]
        while abs(ofst) > self._dyn_ofst_range(vdiv):
            _bigger = [s for s in _STEPS if s > vdiv * 1.001]
            if not _bigger:
                break
            vdiv = _bigger[0]
        command(self, self.scope.write, 'C%d:TRA ON' % channel)
        wait(self, .03)
        # Coupling is selected by the owning workflow; helpers must not overwrite it.
        command(self, self.scope.write, 'C%d:VDIV %.6E V' % (channel, vdiv))
        wait(self, .08)
        command(self, self.scope.write, 'C%d:OFST %.6E V' % (channel, ofst))
        wait(self, .08)
        actual = ofst_rb = new_ofst = final_actual = final_ofst = None

        def failure(reason):
            return RuntimeError(
                '动态档位/偏置回读不匹配: %s; CH%s VDIV requested=%r actual=%r '
                'final_actual=%r; OFST requested=%r actual=%r new_requested=%r '
                'final_actual=%r; driver_error=%s' % (
                    reason, channel, vdiv, actual, final_actual, ofst, ofst_rb,
                    new_ofst, final_ofst, getattr(self.scope, '_last_vertical_error', None)))

        def read_vertical():
            try:
                return measure(self, self.scope.get_vdiv_ofst, channel)
            except (_TestStopped, TimeoutError):
                raise
            except Exception as error:
                raise failure('读取实际VDIV/OFST失败: %s' % error) from error

        def vdiv_matches(value):
            return finite(value) and value > 0 and abs(value - vdiv) <= max(1e-6, vdiv * .02)

        def coarse_fits(value, offset):
            if _vpp is None or not finite(value) or not finite(offset):
                return False
            center = -offset
            margin = .15 * value
            return center - 4 * value + margin < vmin_c and vmax_c < center + 4 * value - margin

        actual, ofst_rb = read_vertical()
        if not vdiv_matches(actual) or not finite(ofst_rb):
            raise failure('实际VDIV/OFST无效或VDIV与请求档位不一致')
        tolerance = max(1e-6, vdiv * .02)
        if abs(ofst_rb - ofst) > tolerance:
            if _vpp is None:
                raise failure('缺少有效粗测波形，不能采用偏置回读作为新中心')
            if not coarse_fits(actual, ofst_rb):
                raise failure('实际偏置屏窗无法容纳完整粗测波形及边缘余量')
            # A finite setting/readback can be quantized. Request that observed,
            # usable center once; never chase drift or invent the actual value.
            new_ofst = ofst_rb
            _elog('[TRACE] DYN vertical CH%s: VDIV requested=%r actual=%r '
                  'OFST requested=%r actual=%r new_requested=%r' % (
                      channel, vdiv, actual, ofst, ofst_rb, new_ofst))
            command(self, self.scope.write, 'C%d:OFST %.6E V' % (channel, new_ofst))
            wait(self, .08)
            final_actual, final_ofst = read_vertical()
            if (not vdiv_matches(final_actual) or not finite(final_ofst)
                    or abs(final_ofst - new_ofst) > tolerance):
                raise failure('重设可实现中心后的实际回读不一致')
            if not coarse_fits(final_actual, final_ofst):
                raise failure('重设后的实际屏窗无法保留完整波形及边缘余量')
            actual, ofst_rb = final_actual, final_ofst
        _elog('[TRACE] DYN vertical CH%s: VDIV requested=%r actual=%r '
              'OFST requested=%r new_requested=%r actual=%r (Vout=%s)' % (
                  channel, vdiv, actual, ofst, new_ofst, ofst_rb, vout_ref))
        return actual, ofst_rb

    def _dyn_read_abs_meas(self, channel, vout_ref, ofst_rb):
        """Driver extrema are absolute volts; never guess away a real voltage drop."""
        raw = self.scope_get_measurements(channel)
        if not isinstance(raw, dict):
            return None
        result = dict(raw)
        if not self._dyn_vdiff_valid(result.get('vmax'), result.get('vmin')):
            return None
        result['vpp'] = result['vmax'] - result['vmin']
        return result

    def _dynamic_test_loop(self, cfg):
        owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'dyn-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            set_run_id(self._run_id)
            owns_run_id = True
            _elog('[动态] 本次运行关联 id: %s' % self._run_id)
        try:
            run_waveform_test(self, 'dynamic', cfg)
        finally:
            if owns_run_id:
                clear_run_id()
