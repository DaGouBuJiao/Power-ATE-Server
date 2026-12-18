from src.core.testing.commands import _run_test_command, _run_test_measure
"""PowerServices: explicit business boundary extracted from the engine facade."""
import time
import math
from src.utils.logger import log as _elog
from src.core.testing.commands import _TestStopped, _require_command_success, _run_pd_negotiation
from src.core.testing.failures import remember_failure, clear_failure, failure_reason
from src.core.testing.single_io import check_running as _check_power_running


class PowerServices:
    def set_ac_output(self, state):
        return _run_test_command(self, self.ac.set_output, state, energize=False)

    def apply_ac_vf(self, v, f):
        return _run_test_command(self, self.ac.set_vf, v, f, energize=False)

    def _ac_reset_zero(self):
        """测试开始/结束前把 AC 源电压归零 (0V) 并关断输出 (修复160)。

        目的: 避免上次测试残留的高电压设定在本次测试启动瞬间输出,
        损坏不支持高压的被测设备。IT7324 set_vf/set_output 驱动侧
        已做未连接归一化, 此处不抛异常 (统一在运行线程外同步调用)。
        """
        if self.ac is None or getattr(self.ac, '_connected', True) is False:
            return True
        zero = self._try_safe(lambda: _run_test_command(self, self.ac.set_vf, 0.0, 50.0, energize=False), '启动归零-AC电压')
        off = self._try_safe(lambda: _run_test_command(self, self.ac.set_output, False, energize=False), '启动归零-AC输出')
        return zero and off

    def safety_sweep(self, connected_names):
        """启动安全归零扫描 (修复166续41, backlog #103)。

        服务被 kill -9/断电/崩溃时 atexit 的 disconnect_all 不会执行, 仪器保持
        上次状态——AC 输出开着带电、负载灌着电流、PD 诱骗器停在协商电压。本函数
        在服务启动自动连接后对"本次连接成功的仪器"做一遍归零:
          AC 源   → set_vf(0,50) + set_output(False)
          电子负载 → set_current(0) + set_output(False)
          PD 诱骗器 → reset() (驱动侧未连守卫, 只清状态)
        仅调用既有驱动 setter (驱动对未连接已归一化不抛), 不触碰 ConnectionManager
        生命周期; 每步独立 try/except 记日志, 返回 [(name, action, ok)] 供广播。
        """
        done = set(connected_names or [])
        results = []

        def _hit(name, fn, action):
            if name not in done:
                return
            try:
                _require_command_success(fn(), action)
                results.append((name, action, True))
            except Exception as e:
                results.append((name, action, False))
                _elog("[sweep] %s %s 失败: %s" % (name, action, e))

        _hit('IT7324', lambda: _run_test_command(self, self.ac.set_vf, 0.0, 50.0, energize=False), '电压归零(0V/50Hz)')
        _hit('IT7324', lambda: _run_test_command(self, self.ac.set_output, False, energize=False), '输出关断')
        _hit('IT8514B+', lambda: _run_test_command(self, self.load.set_current, 0, energize=False), '电流归零(0A)')
        _hit('IT8514B+', lambda: _run_test_command(self, self.load.set_output, False, energize=False), '输出关断')
        _hit('KM003C', lambda: self.pd.reset(), '复位')
        return results

    def _ac_power_cycle(self, v, f, off_wait=2.0, on_wait=6.0):
        """AC电源循环: off → 等待 → apply(v,f) → on → 等待
        用于em切换时重置充电器PD状态机。
        返回 (ok, info): AC 电压门失败 (IT7324 卡死) 时 ok=False (修复64)。
        """
        try:
            _run_test_command(self, self.load.set_output, False, energize=False)
            time.sleep(0.3)
        except Exception:
            pass
        self._emit('status', "[AC循环] 关闭AC输出, 等待%.0fs..." % off_wait)
        try:
            _run_test_command(self, self.ac.set_output, False, energize=False)
        except Exception:
            pass
        time.sleep(off_wait)
        self._emit('status', "[AC循环] 设置 %.0fV/%.0fHz, 开启AC输出..." % (v, f))
        try:
            _run_test_command(self, self.ac.set_vf, v, f)
            time.sleep(0.2)
            _run_test_command(self, self.ac.set_output, True)
        except Exception:
            pass
        self._emit('status', "[AC循环] 等待充电器启动 %.0fs..." % on_wait)
        time.sleep(on_wait)
        # AC循环后充电器已重启，需要重新open_pdm建立新PDM会话
        # 设置pdm_opened=False，_ensure_pdm_ready会执行open_pdm（无close_pdm）
        # open_pdm不触发CC disconnect，安全地建立新PDM会话进入EPR模式
        try:
            self.pd._drv.pdm_opened = False
        except Exception:
            pass
        # AC输出电压回读验证门 (防 IT7324 静默卡死 0V 输出, 修复64)
        _gok, _gv, _ginfo = self._ac_voltage_gate(v, f, tag='[AC循环] ')
        if not _gok:
            return False, _ginfo
        return True, None

    def _ac_voltage_gate(self, v_expect, f_expect, tag=''):
        """AC 输出电压回读验证门: 防 IT7324 静默卡死 (OUTP ON 被吞, 输出 0V)。

        事故教训 (2026-08-11, communicaton.md 修复63/64): IT7324 卡死输出 0V 时
        充电器无电, 下游 PD 协商误报 "CC 未连接" 误导排查数小时。本门在
        AC 开启/set_vf 后回读 measure_vi() 验证输出电压:
          一级: 先给输出最多2秒的回读建立窗口，持续不合格再重试 OUTP ON 一次;
          二级: 仍不合格强制重连 IT7324 (disconnect+connect 重建句柄,
                实测卡死仅重连可恢复, off→on 无效) 后 set_vf + ON + 回读;
          仍失败返回 False, 调用方报 "AC 输出异常" 快速终止,
          不让下游 PD 协商背锅。
        容差: max(设定值×5%, 5V)。返回 (ok, v_meas, info)。
        """
        tol = max(abs(v_expect) * 0.05, 5.0)
        clock = getattr(self, '_single_clock', time)

        def _check_running():
            _check_power_running(self)

        def _wait(seconds):
            deadline = clock.monotonic() + seconds
            while True:
                _check_running()
                remaining = deadline - clock.monotonic()
                if remaining <= 0:
                    return
                clock.sleep(min(0.1, remaining))

        def _read():
            _check_running()
            try:
                _vm, _, _ = _run_test_measure(self, self.ac.measure_vi)
                clear_failure(self, 'ac_gate')
            except _TestStopped:
                raise
            except Exception as error:
                remember_failure(self, 'ac_gate', 'AC measure_vi 回读失败: %s' % error)
                _vm = None
            _check_running()
            return _vm

        def _ok(_v):
            return (isinstance(_v, (int, float)) and not isinstance(_v, bool)
                    and math.isfinite(_v) and abs(_v - v_expect) <= tol)

        def _fmt(_v):
            return ('%.1fV' % _v) if (isinstance(_v, (int, float))
                    and not isinstance(_v, bool) and math.isfinite(_v)) else '读取失败'

        _v = _read()
        if _ok(_v):
            return True, _v, None
        # A completed ON write does not mean the output or its RMS measurement
        # has refreshed. Observe first; do not re-energize a normal transition.
        started = clock.monotonic()
        deadline = started + 2.0
        first = _v
        self._emit('status', '%s等待AC输出建立，设定 %.0fV...' % (tag, v_expect))
        while clock.monotonic() < deadline:
            _wait(min(0.2, max(0, deadline - clock.monotonic())))
            if clock.monotonic() >= deadline:
                break
            _v = _read()
            if _ok(_v):
                _elog('[AC建立] 设定%.1fV，首读%s，%.3fs后回读%s，未重发ON' %
                      (v_expect, _fmt(first), clock.monotonic() - started, _fmt(_v)))
                return True, _v, None
        _elog('[AC建立] 设定%.1fV，首读%s，等待%.3fs后仍为%s，进入恢复' %
              (v_expect, _fmt(first), clock.monotonic() - started, _fmt(_v)))
        # 一级: 重试 OUTP ON 一次 (命令可能被固件静默吞掉)
        self._emit('status', '%sAC回读 %s 与设定 %.0fV 不符, 重试 OUTP ON...' % (
            tag, _fmt(_v), v_expect))
        try:
            _run_test_command(self, self.ac.set_output, True)
        except _TestStopped:
            raise
        except Exception:
            pass
        _wait(1.0)
        _v = _read()
        if _ok(_v):
            return True, _v, None
        # 二级: 强制重连 IT7324 (重建 WinUSB 句柄 + *CLS + SYST:REM) 后重设重开
        self._emit('status', '%sAC 输出仍异常 (回读 %s), 尝试重连 IT7324...' % (
            tag, _fmt(_v)))
        try:
            _rc, _ri = self._reconnect_test_device('IT7324', self.ac)
            _check_running()
            if not _rc:
                return False, _v, ('AC 输出异常 (回读 %s / 设定 %.0fV), '
                                   'IT7324 重连失败: %s' % (_fmt(_v), v_expect, _ri))
            _run_test_command(self, self.ac.set_vf, v_expect, f_expect)
            _wait(0.3)
            _run_test_command(self, self.ac.set_output, True)
            _wait(1.5)
        except _TestStopped:
            raise
        except Exception as _ge:
            return False, _v, ('AC 输出异常 (回读 %s / 设定 %.0fV), '
                               'IT7324 恢复异常: %s' % (_fmt(_v), v_expect, _ge))
        _v = _read()
        if _ok(_v):
            return True, _v, None
        return False, _v, ('AC 输出异常 (回读 %s / 设定 %.0fV), '
                           '%s；请检查 IT7324 状态与充电器输入接线' %
                           (_fmt(_v), v_expect, failure_reason(self, 'ac_gate', '重连后回读仍超出容差')))

    def _qc_reenter_protocol(self, proto, mode='ac', emit_tag=None):
        """QC/UFCS 等非PD协议重新进入 (修复166续76, backlog#4: 原 6 处复制块抽取)。

        充电器在 AC 切换或重启后状态机复位, 需重建 PDM 会话并重新进入 QC/UFCS。
        调用点: 效率(:3551)/纹波(:4596)/动态(:5230)/OCP循环(:6061) 为 mode='ac';
        _eff_recover_pd(:5820)/_ocp_recover_pd(:5933) 为 mode='reboot'。
        变体差异 (不得抹平):
          'ac'     — AC切换重进: 清 _pdm_ready/_voltage 协商缓存, 等待充电器输入稳定 1.0s;
          'reboot' — 充电器重启重进: 不清 _pdm_ready/_voltage (调用方自行重置或
                     由后续 set_voltage 处理), 仅短等待 0.2s。
        emit_tag: 成功时以该前缀 emit status (效率 '[协议]' / OCP '[OCP-协议]';
                  纹波/动态/两处重启变体原本无 emit, 传 None 保持原样)。
        异常语义与原各处一致: 只留痕不上抛、不改变控制流 (原 纹波/动态 两处
        except pass 完全静默, 本次补日志闭环静默失败漂移)。
        """
        _rid = getattr(self, '_run_id', None)
        try:
            self.pd._drv.pdm_opened = False
            if mode == 'ac':
                # AC切换重进: 协商缓存必须作废, 强制后续重新握手
                self.pd._pdm_ready = False
                self.pd._voltage = 0.0
                # 等待充电器上电稳定后重新进入QC协议(优化: 1.5s→1.0s)
                time.sleep(1.0)
            else:
                time.sleep(0.2)
            ok_re, _ = self.pd._drv.open_pdm()
            if ok_re:
                time.sleep(0.1)
                self.pd._drv.set_pd(0, 0)
                time.sleep(0.1)
                self.pd._drv.entry_qc()
                time.sleep(0.3)
                self.pd._drv.pdm_opened = True
                self.pd._current_protocol = proto
                _elog("[重进] %s 模式重新进入完成 (mode=%s)" % (proto.upper(), mode), run_id=_rid)
                if emit_tag:
                    self._emit('status', '%s AC切换后重新进入 %s 模式' % (emit_tag, proto.upper()))
            else:
                _elog("[重进] %s open_pdm 返回 False, 未重新进入 (mode=%s)" % (proto.upper(), mode), run_id=_rid)
        except Exception as e:
            _elog("[重进] %s 协议重新进入异常 (mode=%s): %s" % (proto.upper(), mode, e), run_id=_rid)

    def _set_pd_voltage_with_em_switch(self, pd_v, v, f, force=False):
        """设置PD/QC/UFCS电压。
        PD模式: 自动检测em=1→2切换并执行AC电源循环。
        QC/UFCS等模式: 直接调用set_voltage, 失败即返回(不做AC循环)。
        返回 (actual_mv, err)。
        """
        # 非PD协议: 直接调用set_voltage, 失败快速返回
        if self.pd._current_protocol != 'pd':
            try:
                return _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=force)
            except Exception as e:
                return 0, "%s协商异常: %s" % (self.pd._current_protocol.upper(), str(e))

        # PD协议: 原有逻辑 (em切换 + 首次协商 AC循环重试)
        need_em_switch = (self.pd._last_em == 1 and pd_v > 20.0)
        is_first_negotiation = (self.pd._last_em == 0)
        if need_em_switch:
            try:
                self._emit('status', "[em切换] SPR→EPR %dV, 执行AC电源循环..." % pd_v)
                # 修复166续76 (backlog#5): 每次 _ac_power_cycle 前检查停止标志 —
                # 单次 cycle 含 off 2s + on 6s + 回读门, 3 次重试最坏 >30s 不响应 stop;
                # 停止则放弃剩余重试, 走本函数既有失败返回路径 (0, err), 调用方处理不变
                if not self.running:
                    return 0, "测试已停止, 放弃PD %dV协商" % pd_v
                _cyc_ok, _cyc_info = self._ac_power_cycle(v, f)
                if not _cyc_ok:
                    return 0, _cyc_info
                actual_mv, err = _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=True)
                if err:
                    self._emit('status', "[em切换重试1] PD %dV失败, 再次AC循环..." % pd_v)
                    if not self.running:
                        return 0, "测试已停止, 放弃PD %dV重试1" % pd_v
                    _cyc_ok, _cyc_info = self._ac_power_cycle(v, f)
                    if not _cyc_ok:
                        return 0, _cyc_info
                    actual_mv, err = _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=True)
                if err:
                    self._emit('status', "[em切换重试2] PD %dV仍失败, 第三次AC循环..." % pd_v)
                    if not self.running:
                        return 0, "测试已停止, 放弃PD %dV重试2" % pd_v
                    _cyc_ok, _cyc_info = self._ac_power_cycle(v, f)
                    if not _cyc_ok:
                        return 0, _cyc_info
                    actual_mv, err = _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=True)
            except Exception as e:
                actual_mv, err = 0, "em切换异常: %s" % str(e)
        else:
            try:
                actual_mv, err = _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=force)
                if err and is_first_negotiation:
                    # 先等待2s再重试(充电器可能还在启动中)
                    self._emit('status', "[首次协商] PD %dV失败, 等待2s后重试..." % pd_v)
                    time.sleep(2.0)
                    if not self.running:
                        return 0, '测试已停止, 放弃首次协商重试'
                    actual_mv, err = _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=True)
                if err and is_first_negotiation:
                    self._emit('status', "[首次协商] PD %dV仍失败, 执行AC电源循环..." % pd_v)
                    # 修复166续76 (backlog#5): 首次协商路径的 cycle 同样先查停止标志
                    if not self.running:
                        return 0, "测试已停止, 放弃PD %dV首次协商AC循环" % pd_v
                    _cyc_ok, _cyc_info = self._ac_power_cycle(v, f)
                    if not _cyc_ok:
                        return 0, _cyc_info
                    actual_mv, err = _run_pd_negotiation(self, self.pd.set_voltage, pd_v, force=True)
            except Exception as e:
                actual_mv, err = 0, "PD协商异常: %s" % str(e)
        return actual_mv, err

    def set_load_output(self, state):
        return _run_test_command(self, self.load.set_output, state, energize=False)

    def set_load_current(self, cur):
        return _run_test_command(self, self.load.set_current, cur, energize=False)

    def pd_connect(self, port=None):
        """连接 PD 诱骗器, 返回 (ok, info)"""
        try:
            return self.connect_one('KM003C', port=port)
        except Exception as e:
            return False, str(e)

    def pd_disconnect(self):
        try:
            self.pd.disconnect()
        except Exception:
            pass

    def pd_set_voltage(self, voltage):
        """设置 PD 诱骗电压 (5~28V), 返回 (actual_mv, error_msg)"""
        try:
            return _run_test_command(self, self.pd.set_voltage, voltage, pd_voltage=True, energize=False)
        except Exception as e:
            return None, str(e)

    def pd_reset(self):
        """复位 PD 诱骗器"""
        try:
            self.pd.reset()
        except Exception:
            pass

    def pd_list_ports(self):
        from src.instruments import PDDecoy

        return PDDecoy.list_ports()

    def pd_find_port(self):
        from src.instruments import PDDecoy

        return PDDecoy.find_port()

    def _ensure_pd_connected(self):
        """确保 PD 诱骗器已连接, 返回 (ok, info)"""
        if not getattr(self.pd, '_connected', False):
            ok, info = self.pd_connect(getattr(self.pd, 'port', None))
            if not ok:
                return False, info
        time.sleep(0.5)
        return True, None

    def _pd_serial_alive(self):
        """检查 KM003C 串口是否仍可通信 (写入探测)。返回 bool。
        仅在测试线程独占串口(已 pause_health_check + _meas_paused)时调用。"""
        try:
            drv = getattr(self.pd, '_drv', None)
            ser = getattr(drv, 'ser', None) if drv else None
            if ser is None or not getattr(ser, 'is_open', False):
                return False
            ser.write(b'\r\n')
            time.sleep(0.15)
            try:
                ser.reset_input_buffer()
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _ensure_pd_serial_alive(self):
        """KM003C 串口失效时自动重连。返回 True=已重连成功(需强制重新协商), False=重连失败。
        优先复用 connection_manager.connect_one('KM003C')(含旧句柄强制释放, 防 USB/串口泄漏 + CM 状态一致);
        连接失败不绕过 CM 再次直接打开驱动。
        force=True 实机根因: USB 重插后 Windows 句柄失效(WriteFile ERROR_BAD_COMMAND),
        但 _connected 标志仍 True, connect_one 默认"已连接短路"把重连变 no-op, 死句柄永不自愈。"""
        _elog("[KM003C] 串口失效, 尝试自动重连...")
        self._emit('status', '[KM003C] 串口失效, 自动重连...')
        try:
            ok, info = self._reconnect_test_device('KM003C', self.pd)
            if ok:
                _elog("[KM003C] connect_one 重连成功")
                self._emit('status', '[KM003C] 自动重连成功')
                time.sleep(0.5)
                return True
            _elog("[KM003C] connect_one 重连失败: %s" % info)
        except Exception as e:
            _elog("[KM003C] connect_one 异常: %s" % e)
        return False

    def _setup_ac_pd_load(self, ac_v, ac_f, pd_v, load_current, settle=2.0, use_pd=False, *, ac_already_set=False):
        """通用: 设置 AC + PD诱骗 + 负载电流, 返回 (ok, vout_baseline 或 None)"""
        clear_failure(self, 'setup_ac_pd_load')
        # 先关闭负载输出（避免带载切换AC导致PD合约失效/损坏设备）
        try:
            _run_test_command(self, self.load.set_output, False, energize=False)
            time.sleep(0.3)
            if ac_already_set:
                # Same run and AC setting. Check the source before switching
                # load. A broken link must not be hidden by the last setup.
                try:
                    measured_ac, _, _ = _run_test_measure(self, self.ac.measure_vi)
                except _TestStopped:
                    raise
                except Exception as error:
                    raise RuntimeError('交流源电压回读失败: %s' % error) from error
                if (isinstance(measured_ac, bool) or not isinstance(measured_ac, (int, float))
                        or not math.isfinite(measured_ac) or measured_ac <= 0
                        or abs(measured_ac - ac_v) > max(5.0, ac_v * 0.05)):
                    raise RuntimeError('交流源输出未达设定: 设定 %.1f V，实测 %s' % (
                        ac_v, '无有效读数' if measured_ac is None else '%s V' % measured_ac))
            else:
                _run_test_command(self, self.ac.set_vf, ac_v, ac_f)
                time.sleep(0.5)
                _run_test_command(self, self.ac.set_output, True)
                time.sleep(settle)
            if use_pd and pd_v is not None:
                _run_test_command(self, self.pd.set_voltage, pd_v, pd_voltage=True)
                time.sleep(2.0)
            if not getattr(self, 'running', True):
                return False, None
            vout = self._read_vout_load()
            if vout is None or not math.isfinite(vout) or vout <= 0:
                remember_failure(self, 'setup_ac_pd_load', failure_reason(
                    self, 'load_read', '负载基准电压无效: %r' % vout) +
                    ' (AC%sV/%sHz PD%sV 负载%sA)' % (ac_v, ac_f, pd_v, load_current))
                return False, None
            _run_test_command(self, self.load.set_current, load_current)
            if load_current > 0:
                _run_test_command(self, self.load.set_output, True)
                time.sleep(settle)
            else:
                _run_test_command(self, self.load.set_output, False, energize=False)
            return getattr(self, 'running', True), vout
        except _TestStopped:
            return False, None
        except Exception as e:
            remember_failure(self, 'setup_ac_pd_load', '%s: %s (AC%sV/%sHz PD%sV 负载%sA)' % (
                type(e).__name__, e, ac_v, ac_f, pd_v, load_current))
            _elog("AC/PD/负载设置失败: %s" % e)
            return False, None
