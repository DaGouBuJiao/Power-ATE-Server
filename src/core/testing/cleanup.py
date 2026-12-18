from src.core.testing.commands import _run_test_command
"""CleanupServices: explicit business boundary extracted from the engine facade."""
from src.utils.logger import log as _elog
from src.core.testing.commands import _require_command_success


class CleanupServices:
    _HC_ALL = ('IT7324', 'SDM3065X', 'IT8514B+', 'Chroma66205',
               'KM003C', 'SiglentSDS', 'SHX', 'SmartPlug',
               'IT8512BG+_2', 'IT8512BG+_3', 'IT8512BG+_4',
               'KM003C_2', 'KM003C_3', 'KM003C_4')

    def _pause_all_health_checks(self):
        """测试期间暂停全部仪器健康检查: 探活 *IDN? 会插队打断测试命令时序,
        超时误判 DEGRADED → 自动重连会改动仪器参数 (并发#5)。_test_cleanup 恢复。"""
        for _name in self._HC_ALL:
            try:
                self.conn_mgr.pause_health_check(_name)
            except Exception:
                pass

    def _resume_all_health_checks(self, owner=False):
        """恢复全部仪器健康检查 (幂等, 集合 discard)。"""
        if getattr(self, '_task_active', False) and not owner:
            return
        for _name in self._HC_ALL:
            try:
                self.conn_mgr.resume_health_check(_name)
            except Exception:
                pass

    def _try_safe(self, fn, tag):
        """修复166续70 (#2): 执行安全归零/关断类操作, 失败留痕 (日志 + 页面状态提示)。

        旧实现各处 `try: ... except Exception: pass` 静默吞掉失败 —— AC 源残留
        高压/负载仍灌电流时用户无从知晓 (老化数十小时满载无人值守场景尤险)。
        控制流不变: 失败继续执行后续清理, 只补日志与提示, 不抛不改流程。"""
        try:
            _require_command_success(fn(), tag)
            return True
        except Exception as e:
            _elog('[安全] %s 失败: %s' % (tag, e))
            recorder = getattr(self, '_record_task_error', None)
            if callable(recorder):
                try:
                    recorder(tag, str(e))
                except Exception:
                    pass
            try:
                self._emit('status', '[安全] %s 失败, 请检查仪器输出' % tag)
            except Exception:
                pass
            return False

    def _perform_cleanup(self, use_pd, err_count, reset_ocp=False):
        """通用测试清理：归零电流、关闭输出、断开PD、发送完成事件。"""
        session = getattr(self, '_task', None)
        if (getattr(self, '_task_active', False) and session is not None
                and session.test_type == 'energy_efficiency' and session.output_detached):
            return self._cleanup_detached_energy(session, err_count)
        self.running = False
        self._meas_paused = False  # 恢复后台测量线程(仅 OCP/CPscan 会暂停, 其余无害)
        # 修复166续77 (#38): 清理即复位停止标志 (在途长等待已在 stop_test 时消费;
        # 未被消费的遗留不清零会误伤停止后的人工 PD 命令首条)
        try:
            _run_test_command(self, self.pd.clear_abort, energize=False)
        except Exception:
            pass
        # 恢复KM003C健康检查 (PD测试期间已暂停)
        if use_pd and not getattr(self, '_task_active', False):
            try:
                self.conn_mgr.resume_health_check('KM003C')
            except Exception:
                pass
        if (getattr(self.load, '_connected', True)
                or getattr(self.load, '_connection_lost', False) is True):
            # A transport loss does not confirm OFF. Keep independent cleanup
            # attempts and their failures even after the driver invalidates it.
            # Some loads expose a protection reset; IT8514B does not. The DUT's
            # OCP scan must not invent a driver command or bypass subsequent OFF.
            reset = getattr(self.load, 'reset_ocp', None) if reset_ocp else None
            if callable(reset):
                err_count += int(not self._try_safe(reset, '负载解除OCP锁定'))
            for method, args, label in (
                ('stop_dynamic_mode', (), '负载动态模式停止'),
                ('set_short', (False,), '负载短路停止'),
                ('set_current', (0,), '负载电流归零'),
                ('set_output', (False,), '负载输出关断'),
            ):
                command = getattr(self.load, method, None)
                if command is not None:
                    err_count += int(not self._try_safe(
                        lambda command=command, args=args: _run_test_command(self, command, *args, energize=False), label))
        err_count = self._cleanup_extra_loads(err_count)
        # 修复160: 测试结束 AC 电压归零 (先 0V 再关断), 防残留高压损坏不支持高压的被测设备
        if self.ac is not None and getattr(self.ac, '_connected', True):
            err_count += int(not self._try_safe(lambda: _run_test_command(self, self.ac.set_vf, 0.0, 50.0, energize=False), 'AC电压归零'))
            err_count += int(not self._try_safe(lambda: _run_test_command(self, self.ac.set_output, False, energize=False), 'AC输出关断'))
        power_meter = getattr(self, 'pwr', None)
        stop_integration = getattr(power_meter, 'set_integration', None)
        if callable(stop_integration) and getattr(power_meter, '_connected', False):
            err_count += int(not self._try_safe(
                lambda: _run_test_command(self, stop_integration, False, energize=False), '功率计积分停止'))
        if use_pd:
            # 不调用 pd.reset() 和 pd.disconnect()，避免发送 reset/pdm close 触发CC disconnect
            # 导致充电器进入降级模式(60W/3A)，影响后续测试
            # 只清理软件状态，保留串口连接和PDM打开状态供下次测试复用
            try:
                self.pd._pdm_ready = False
                self.pd._pdos = []
                self.pd._voltage = 0.0
                self.pd._last_em = 0
                # 协议恢复: 如果当前不是PD协议, 切换回PD模式
                if self.pd._current_protocol != 'pd':
                    self.pd._current_protocol = 'pd'
            except Exception:
                pass
        self._resume_all_health_checks()  # 测试结束统一恢复 (含 KM003C, 幂等)
        return err_count

    def _cleanup_extra_loads(self, err_count):
        # Extra loads belong to independent sessions. Attempt every safe step,
        # even after a previous step or another channel failed.
        for name, channel in getattr(self, 'output_channels', {}).items():
            if name == 'port1':
                continue
            load = channel['load']
            if not (getattr(load, '_connected', False) or getattr(load, '_connection_lost', False)):
                continue
            for method, args, label in (('set_output', (False,), '输出关断'),
                                         ('set_current', (0,), '电流归零'),
                                         ('local', (), '本地模式'),
                                         ('disconnect', (), '连接关闭')):
                command = (lambda: self.conn_mgr.disconnect_one(channel['load_device'])) if method == 'disconnect' else getattr(load, method, None)
                if callable(command):
                    err_count += int(not self._try_safe(
                        lambda command=command, args=args: _run_test_command(self, command, *args, energize=False),
                        '%s 负载%s' % (name, label)))
        return err_count

    def _cleanup_detached_energy(self, session, err_count):
        """A physically detached output needs no load or PD operations.

        Keep background DC readers paused until AC OFF is acknowledged. Native
        integration restores its own snapshot; this final stop is independent.
        The lifecycle owner resumes normal monitoring after confirmed AC OFF.
        """
        self.running = False
        self._meas_paused = True
        err_count = self._cleanup_extra_loads(err_count)
        err_count += int(not self._try_safe(
            lambda: _run_test_command(self, self.ac.set_vf, 0.0, 50.0, energize=False), 'AC电压归零'))
        session.detached_ac_off_confirmed = self._try_safe(
            lambda: _run_test_command(self, self.ac.set_output, False, energize=False), 'AC输出关断')
        err_count += int(not session.detached_ac_off_confirmed)
        power_meter = getattr(self, 'pwr', None)
        if power_meter is not None:
            err_count += int(not self._try_safe(
                lambda: _run_test_command(self, power_meter.stop_integration_window, energize=False),
                '功率计积分停止'))
        return err_count
