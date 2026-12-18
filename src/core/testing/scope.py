from src.core.testing.commands import _run_test_command, _run_test_measure
"""ScopeServices: explicit business boundary extracted from the engine facade."""
import time, os
from src.utils.logger import log as _elog
from src.core.testing.constants import RIPPLE_SCOPE_CHANNEL
from src.core.testing.commands import _TestStopped
from src.core.testing.failures import remember_failure, clear_failure, report_failure, screenshot_file


class ScopeServices:
    def scope_connect(self, ip=None):
        """连接示波器, 返回 (ok, info)"""
        try:
            if ip is not None and ip != self.scope.ip:
                self.conn_mgr.disconnect_one('SiglentSDS')
                self.scope.ip = ip
            return self.connect_one('SiglentSDS')
        except Exception as e:
            return False, str(e)

    def scope_disconnect(self):
        """断开示波器"""
        try:
            return self.conn_mgr.disconnect_one('SiglentSDS')
        except Exception:
            return False

    def scope_setup_channel(self, channel, scale, offset, coupling='DC', bandwidth='20M',
                            timebase=None, trigger_mode=None):
        """配置示波器通道
        Args:
            channel: 通道号 (1/2/3/4)
            scale: 垂直档位 (V/div, 如 0.1)
            offset: 垂直偏置 (V)
            coupling: 耦合方式 ('DC'/'AC'/'GND')
            bandwidth: 带宽限制 ('20M'/'FULL')
            timebase: 时基 (秒/div, 如 0.002=2ms/div), None=不修改
            trigger_mode: 触发模式 ('AUTO'/'NORM'/'SINGLE'/'STOP'), None=不修改
        Returns: (ok: bool, info: str)
        """
        if not getattr(self.scope, '_connected', False):
            return False, "示波器未连接"
        try:
            ok, info = _run_test_command(self, self.scope.setup_channel, channel, scale=scale, offset=offset,
                                                coupling=coupling, bandwidth=bandwidth)
            if not ok:
                return False, info
            if timebase is not None:
                _run_test_command(self, self.scope.set_timebase, timebase)
                time.sleep(0.1)
            if trigger_mode is not None:
                _run_test_command(self, self.scope.set_trigger_mode, trigger_mode)
                time.sleep(0.1)
            return True, 'OK'
        except Exception as e:
            _elog("scope_setup_channel 异常: %s" % e)
            return False, str(e)

    def _apply_scope_cfg(self, scope_cfg):
        """应用前端传入的示波器参数 (5 项专项测试通用)
        scope_cfg: {channels:[1,2,...], scale, coupling, bandwidth, timebase, trigger}
        - 对每个选中通道设置 V/div + 耦合 + 带宽 (offset=0)
        - 时基全局生效
        - 触发模式全局生效
        失败时记录日志但不中断测试。
        """
        if not getattr(self.scope, '_connected', False) or not scope_cfg:
            return
        try:
            channels = scope_cfg.get('channels') or [1]
            scale = float(scope_cfg.get('scale', 1) or 1)
            coupling = scope_cfg.get('coupling', 'DC') or 'DC'
            bandwidth = scope_cfg.get('bandwidth', 'FULL') or 'FULL'
            timebase = float(scope_cfg.get('timebase', 0.01) or 0.01)
            trigger = scope_cfg.get('trigger', 'AUTO') or 'AUTO'
            for ch in channels:
                try:
                    self.scope_setup_channel(ch, scale, 0, coupling, bandwidth)
                except Exception as e:
                    _elog("_apply_scope_cfg CH%d 异常: %s" % (ch, e))
            _run_test_command(self, self.scope.set_timebase, timebase)
            time.sleep(0.1)
            _run_test_command(self, self.scope.set_trigger_mode, trigger)
            time.sleep(0.1)
        except Exception as e:
            _elog("_apply_scope_cfg 异常: %s" % e)

    def scope_get_measurements(self, channel=None):
        """读取示波器自动测量值
        Args:
            channel: 通道号, None=通道1
        Returns: dict {
            'vpp': float, 'vrms': float, 'vavg': float,
            'vmax': float, 'vmin': float,
            'freq': float, 'period': float,
        } 或 None
        """
        if not getattr(self.scope, '_connected', False):
            return None
        try:
            return _run_test_measure(self, self.scope.get_measurements, channel or 1)
        except Exception as e:
            _elog("scope_get_measurements 异常: %s" % e)
            return None

    def scope_get_screenshot(self, save_path=None, *, report_errors=True):
        """获取示波器截图 (BMP 格式, 如装了 Pillow 自动转 PNG)
        Args:
            save_path: 保存路径, None=返回二进制数据
        Returns: save_path 或 bytes 或 None
        Note: PNG 保留示波器全幅和状态栏。Vpp 读数由示波器自身测量功能显示。
        """
        reason = '示波器未连接'
        context = os.path.basename(os.fspath(save_path)) if save_path is not None else '内存截图'
        if not getattr(self.scope, '_connected', False):
            remember_failure(self, 'screenshot', reason)
            if report_errors:
                report_failure(self, '示波器截图保存失败', '%s: %s' % (context, reason), phase='capture')
                self._screenshot_failures_reported = getattr(self, '_screenshot_failures_reported', 0) + 1
            return None
        # 偶发失败重试一次: USBTMC 查询超时后的首次二进制传输可能读到残留而失败
        for _try in range(2):
            try:
                r = _run_test_measure(self, self.scope.get_screenshot, save_path, fmt='png')
                if save_path is None:
                    if isinstance(r, bytes) and r:
                        clear_failure(self, 'screenshot')
                        return r
                    reason = '截图驱动未返回有效图像数据'
                else:
                    actual, reason = screenshot_file(r)
                    if actual is not None:
                        clear_failure(self, 'screenshot')
                        return actual
            except _TestStopped:
                raise
            except Exception as e:
                reason = '%s: %s' % (type(e).__name__, e)
                _elog("scope_get_screenshot 异常(try%d): %s" % (_try, e))
            time.sleep(0.5)
        _elog("scope_get_screenshot: 重试后仍失败")
        remember_failure(self, 'screenshot', reason)
        if report_errors:
            report_failure(self, '示波器截图保存失败', '%s，重试2次仍失败: %s' % (context, reason), phase='capture')
            self._screenshot_failures_reported = getattr(self, '_screenshot_failures_reported', 0) + 1
        return None

    def scope_clear_for_ripple(self, channel=RIPPLE_SCOPE_CHANNEL):
        """纹波测试前清理示波器状态: 清除所有测量项 (只留指定通道的 Vpp) + 清除所有光标
        Args:
            channel: 保留测量项的通道号 (默认纹波固定通道 CH3)
        Returns: (ok, info)
        Note: 鼎阳 SDS5000X 屏幕测量读数由 MEASure:SIMPle 系列命令控制 (见 setup_vpp_display)。
              C{n}:PAVA {param} 仅使测量可查询(PAVA?), 不控制屏幕显示。
        """
        if not getattr(self.scope, '_connected', False):
            return False, "示波器未连接"
        try:
            # 1. 关闭所有光标 (CURS OFF)
            ok2, info2 = _run_test_command(self, self.scope.clear_cursors)
            # 2. 配置原生 Vpp 测量显示 (基本测量模式, 替代旧的 C{ch}:PAVA PKPK + MEAS ON)
            ok3, info3 = _run_test_command(self, self.scope.setup_vpp_display, channel)
            return True, '%s | %s' % (info2, info3)
        except Exception as e:
            _elog("scope_clear_for_ripple 异常: %s" % e)
            return False, str(e)

    def _scope_clear_all(self):
        """清掉示波器所有测量和光标"""
        if not getattr(self.scope, '_connected', False):
            return
        try:
            _run_test_command(self, self.scope.clear_measurements)
            _run_test_command(self, self.scope.clear_cursors)
        except Exception as e:
            _elog("清测量/光标异常: %s" % e)
