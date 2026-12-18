from src.utils.record_time import record_time_fields
from src.core.testing.commands import _run_test_command, _run_test_measure
"""WaveformFlow: explicit business boundary extracted from the engine facade."""
import time
import math
import datetime
from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from src.core.testing.commands import _TestStopped
from src.core.testing.test_cases import (clear_case_screenshots, case_shot_path,
    finish_case_flow, case_sleep, check_case_stop, clear_scope, apply_case_scope,
    finite_measurement, emit_native_record, emit_point_failure, release_short, read_zvs_frame)
from src.core.testing.failures import failure_reason, report_failure, remember_failure, clear_failure


class WaveformFlow:
    def _short_test_loop(self, cfg):
        clear_case_screenshots(self, 'short')
        # 本次运行关联 id: 同线程日志自动附加 [run=<id>], 可按 id 回放整轮短路测试 (#3)
        _owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'short-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            _owns_run_id = True
            _elog("[短路] 本次运行关联 id: %s" % self._run_id)
        err_count = 0
        use_pd = cfg.get('use_pd', False)
        pd_v_list = cfg.get('pd_v_list', [None])
        load_points = cfg.get('load_points', [])  # [(label, current)]
        ac_v = float(cfg.get('ac_v', 264))
        ac_f = float(cfg.get('ac_f', 50))
        screenshot = cfg.get('screenshot', True)
        mode_label = 'PD' if use_pd else '适配器'
        total = len(pd_v_list) * len(load_points)
        idx = 0
        self._emit('progress', 0, total)
        if use_pd:
            ok, info = self._ensure_pd_connected()
            check_case_stop(self)
            if not ok:
                self._emit('error', 'PD诱骗器连接失败', info)
                self.running = False
                finish_case_flow(self, use_pd, max(1, err_count))
                self._resume_all_health_checks()  # 修复166续44 (#2): try 前 return 不走 finally, 对称恢复
                return
            # 暂停KM003C健康检查, 避免PD协商/短路判定期间被健康检查审计/降级 (同纹波/动态/VDS/OCP);
            # 清理时由 finally 中 _test_cleanup(use_pd=True) 的 resume_health_check('KM003C') 恢复
            try:
                self.conn_mgr.pause_health_check('KM003C')
            except _TestStopped:
                raise
            except Exception:
                pass

        try:
            for pdv in pd_v_list:
                if not self.running: break
                for label, cur in load_points:
                    if not self.running: break
                    idx += 1
                    self._emit('progress', idx, total)
                    self._emit('status', "短路保护[%s]: %dV/%dHz %s %s" % (
                        mode_label, ac_v, ac_f, ("%dV" % pdv) if pdv else "", label))
                    try:
                        # 1. AC + PD + 负载预设 (满载到短路先加载到额定电流)
                        ok, v_base = self._setup_ac_pd_load(ac_v, ac_f, pdv, cur, settle=2.0, use_pd=use_pd)
                        check_case_stop(self)
                        if not ok or v_base is None:
                            err_count += 1
                            self._emit('error', "AC/负载设置失败", failure_reason(
                                self, 'setup_ac_pd_load', 'v_base=%s' % v_base))
                            emit_point_failure(self, 'short_data', {'n': idx, 'mode': mode_label,
                                'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label, 'load_current': cur,
                                **record_time_fields()}, cfg,
                                failure_reason(self, 'setup_ac_pd_load', 'AC/负载设置失败'))
                            continue
                        finite_measurement(v_base, '短路基准电压', positive=True)
                        # 2. 示波器: 显式配置双通道+时基+触发 (替代无效的 autoset;
                        #    前端 short_scope_* 参数经 api_run_short 注入 cfg['scope'])
                        _scope = cfg.get('scope') or {}
                        _ch_vout = int((_scope.get('ch_map') or {}).get('vout', 1) or 1)
                        _ch_vds = int((_scope.get('ch_map') or {}).get('vds', 2) or 2)
                        clear_scope(self)
                        try:
                            _run_test_command(self, self.scope.setup_channel, 
                                _ch_vout, scale=float(_scope.get('vout_scale', 8) or 8),
                                offset=-v_base,
                                coupling=_scope.get('vout_coupling', 'DC') or 'DC',
                                bandwidth=_scope.get('vout_bandwidth', '20M') or '20M')
                            _run_test_command(self, self.scope.setup_channel, 
                                _ch_vds, scale=float(_scope.get('vds_scale', 8) or 8),
                                offset=0,
                                coupling=_scope.get('vds_coupling', 'DC') or 'DC',
                                bandwidth=_scope.get('vds_bandwidth', '20M') or '20M')
                            _run_test_command(self, self.scope.set_timebase, float(_scope.get('timebase', 0.4) or 0.4))
                        except _TestStopped:
                            raise
                        except Exception as _se:
                            _elog("[短路] 示波器显式配置异常: %s" % _se)
                            raise
                        case_sleep(self, 0.2)
                        _run_test_command(self, self.scope.add_measurement, _ch_vout, 'vmax')
                        _run_test_command(self, self.scope.add_measurement, _ch_vout, 'vmin')
                        _run_test_command(self, self.scope.add_measurement, _ch_vds, 'vmax')
                        _trig_ch = int(_scope.get('trigger_source', _ch_vout) or _ch_vout)
                        _trig_edge = (_scope.get('trigger_edge', 'FALL') or 'FALL').lower()
                        _trig_lv = float(_scope.get('trigger_level', 0) or 0)
                        if _trig_lv <= 0:
                            _trig_lv = v_base * 0.5
                        _run_test_command(self, self.scope.setup_trigger, _trig_ch, edge=_trig_edge, level=_trig_lv)
                        _run_test_command(self, self.scope.set_trigger_mode, 'SINGLE')  # 强制 SINGLE 抓短路瞬间
                        # 等待示波器完成布防 (Arm→Ready): 触发刚设置就立即短路会
                        # 落在布防窗口内漏触发 (实测 SINGLE 后需 ~0.5s 才 Ready)
                        for _w in range(15):
                            try:
                                if 'Ready' in str(_run_test_measure(self, self.scope.query, 'TRIG:STAT?', timeout=1)):
                                    break
                            except _TestStopped:
                                raise
                            except Exception:
                                pass
                            case_sleep(self, 0.2)
                        case_sleep(self, 0.5)  # 布防确认后再留余量
                        # 3~5. SHORT中只取得保护证据；触发等待预算为5s，
                        # 实际故障持续时长还包含有界仪器I/O，不能称硬5s上限。
                        # SINGLE冻结帧保留至截图，任何早退/取消均立即尝试释放。
                        short_released = False
                        triggered = False
                        v_now = vmin_scope = None
                        try:
                            _run_test_command(self, self.load.set_short, True)
                            triggered = _run_test_measure(self, self.scope.wait_triggered, timeout=5.0, poll=0.1)
                            check_case_stop(self)
                            try:
                                v_now = self._read_vout_load()
                                check_case_stop(self)
                            except _TestStopped:
                                raise
                            except Exception:
                                pass
                            try:
                                vmin_scope = _run_test_measure(self, self.scope.get_measurement, _ch_vout, 'vmin')
                            except _TestStopped:
                                raise
                            except Exception:
                                pass
                            if isinstance(v_now, bool) or not isinstance(v_now, (int, float)) or not math.isfinite(v_now):
                                v_now = None
                            if isinstance(vmin_scope, bool) or not isinstance(vmin_scope, (int, float)) or not math.isfinite(vmin_scope):
                                vmin_scope = None
                            if v_now is None and vmin_scope is None:
                                raise ValueError('短路后的负载电压和示波器Vmin均无有效读数')
                        finally:
                            short_released = release_short(self)
                        if not short_released:
                            err_count += 1
                            self.running = False
                            emit_point_failure(self, 'short_data', {
                                'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                                'pd_v': pdv, 'type': label, 'pre_current': cur,
                                'v_base': v_base, 'v_drop': v_now, 'vmin_scope': vmin_scope,
                                'triggered': triggered, 'short_released': False,
                                'recovered': False, 'recovery_time': None,
                                **record_time_fields()}, cfg,
                                failure_reason(self, 'instrument', '短路解除或负载关闭失败，停止恢复采样与后续输出'))
                            continue
                        protected = (vmin_scope is not None and v_base > 0 and vmin_scope < v_base * 0.2) or \
                                    (v_now is not None and v_base > 0 and v_now < v_base * 0.2)
                        # 6. 仅在SHORT OFF与负载OFF确认后开始恢复计时，
                        # 不把SHORT中的hiccup脉冲或PNG传输耗时当恢复证据。
                        check_case_stop(self)
                        recovery_time = None
                        t0 = time.monotonic()
                        rec_timeout = 30.0
                        while self.running and time.monotonic() - t0 < rec_timeout:
                            check_case_stop(self)
                            try:
                                v_r = self._read_vout_load()
                                check_case_stop(self)
                                if (not isinstance(v_r, bool) and isinstance(v_r, (int, float))
                                        and math.isfinite(v_r) and v_r >= v_base * 0.9):
                                    recovery_time = round(time.monotonic() - t0, 2)
                                    break
                            except _TestStopped:
                                raise
                            except Exception:
                                pass
                            case_sleep(self, 0.5)
                        check_case_stop(self)
                        # 7. 已解除故障，读取同一SINGLE冻结帧的截图。
                        shot = None
                        if screenshot:
                            ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                            fname = "short_%s_%dV_%s_%s_%s.png" % (ts, ac_v, ("%dV" % pdv) if pdv else "NOPD", mode_label, label)
                            shot = self.scope_get_screenshot(case_shot_path(self, 'short', fname))
                        record = {
                            'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                            'pd_v': pdv, 'type': label, 'pre_current': cur,
                            'v_base': v_base, 'v_drop': v_now, 'vmin_scope': vmin_scope, 'valid': True,
                            'protected': protected, 'triggered': triggered,
                            'short_released': True, 'recovered': recovery_time is not None,
                            'recovery_time': recovery_time, 'recovery_timeout_sec': rec_timeout,
                            'screenshot': shot, **record_time_fields(),
                        }
                        if not protected or not triggered or recovery_time is None:
                            reason = ('未检测到短路保护电压下降' if not protected else
                                      '短路波形触发超时' if not triggered else
                                      '短路解除后输出恢复超时：30s内未达到基准电压90%')
                            record.update(valid=False, error=reason)
                            err_count += 1
                            self._emit('error', '短路保护判定失败', reason)
                        emit_native_record(self, 'short_data', record, cfg)
                    except _TestStopped:
                        raise
                    except Exception as e:
                        err_count += 1
                        self._emit('error', "短路测试点异常", str(e))
                        emit_point_failure(self, 'short_data', {'n': idx, 'mode': mode_label,
                            'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label,
                            'load_current': cur, **record_time_fields()}, cfg, e)
                        release_short(self)
                    case_sleep(self, 0.5)
        except _TestStopped:
            raise
        except Exception as e:
            if not isinstance(e, _TestStopped):
                err_count += 1
            self.running = False
            self._emit('error', "短路测试异常终止", str(e))
        finally:
            finish_case_flow(self, use_pd, err_count)
            if _owns_run_id:
                clear_run_id()

    def _run_vds_test(self, cfg, kind):
        clear_case_screenshots(self, 'vds')
        """原边/副边Vds测试共用主循环
        kind: 'primary' (等效200V/div, 100x差分探头) 或 'secondary' (等效20V/div, 10x探头)
        """
        # 本次运行关联 id: 同线程日志自动附加 [run=<id>], 可按 id 回放整轮Vds测试 (#3)
        _owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'vds-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            _owns_run_id = True
            _elog("[Vds] 本次运行关联 id: %s" % self._run_id)
        err_count = 0
        use_pd = cfg.get('use_pd', False)
        pd_v_list = cfg.get('pd_v_list', [None])
        load_points = cfg.get('load_points', [])  # [(label, current)]
        ac_v = float(cfg.get('ac_v', 264))
        ac_f = float(cfg.get('ac_f', 50))
        screenshot = cfg.get('screenshot', True)
        scope_cfg = cfg.get('scope') or {}
        channel = int(scope_cfg.get('ch_map', {}).get('vds', 1) or 1)
        # 等效档位(前端 200/20 V/div) 即显示端档位: 示波器内部按探头衰减比 ATTN
        # 自动折算 ADC 档位 (如 200V/div @ ATTN=500 -> ADC 0.4V/div), VDIV?/PAVA?
        # 返回的也都是显示端电压。故直接下发等效档位, 不除衰减比;
        # 衰减比以示波器当前值为准(现场固定探头), 不覆盖 (实测: 原边 CH4=500x差分)。
        scale = float(scope_cfg.get('scale', 200.0 if kind == 'primary' else 20.0) or (200.0 if kind == 'primary' else 20.0))
        attn = float(scope_cfg.get('attn', 100.0 if kind == 'primary' else 10.0) or (100.0 if kind == 'primary' else 10.0))
        timebase = float(scope_cfg.get('timebase', 0.01) or 0.01)
        coupling = scope_cfg.get('coupling', 'DC') or 'DC'
        bandwidth = scope_cfg.get('bandwidth', 'FULL') or 'FULL'
        mode_label = 'PD' if use_pd else '适配器'
        cb_key = 'primary_vds_data' if kind == 'primary' else 'secondary_vds_data'
        total = len(pd_v_list) * len(load_points)
        idx = 0
        ac_ready = False
        self._emit('progress', 0, total)
        if use_pd:
            ok, info = self._ensure_pd_connected()
            check_case_stop(self)
            if not ok:
                self._emit('error', 'PD诱骗器连接失败', info)
                self.running = False
                finish_case_flow(self, use_pd, max(1, err_count))
                self._resume_all_health_checks()  # 修复166续44 (#2): try 前 return 不走 finally, 对称恢复
                return
            # 暂停KM003C健康检查, 避免测试中途DEGRADED导致PD命令失败 (同纹波/动态测试)
            try:
                self.conn_mgr.pause_health_check('KM003C')
            except _TestStopped:
                raise
            except Exception:
                pass

        # 暂停后台测量, 避免DMM/负载锁竞争导致测试线程饥饿, 保障 PD 命令时序 (同纹波/动态测试)
        self._meas_paused = True
        # 通道隔离: 关闭其他通道显示, 只保留 Vds 通道 —— 残留波形(如CH1/CH3)会
        # 干扰截图与测量, 同纹波/动态测试的 prepare_single_channel 惯例
        try:
            for _ch in (1, 2, 3, 4):
                try:
                    _run_test_command(self, self.scope.write, 'C%d:TRA %s' % (_ch, 'ON' if _ch == channel else 'OFF'))
                    case_sleep(self, 0.05)
                except _TestStopped:
                    raise
                except Exception:
                    pass
        except _TestStopped:
            raise
        except Exception:
            pass
        try:
            for pdv in pd_v_list:
                if not self.running: break
                for label, cur in load_points:
                    if not self.running: break
                    idx += 1
                    self._emit('progress', idx, total)
                    self._emit('status', "%sVds[%s]: %dV/%dHz %s %s" % (
                        '原边' if kind == 'primary' else '副边', mode_label, ac_v, ac_f,
                        ("%dV" % pdv) if pdv else "", label))
                    try:
                        ok, vout = self._setup_ac_pd_load(ac_v, ac_f, pdv, cur, settle=2.0, use_pd=use_pd,
                                                          ac_already_set=ac_ready)
                        check_case_stop(self)
                        if not ok:
                            err_count += 1
                            self._emit('error', "AC/负载设置失败", failure_reason(
                                self, 'setup_ac_pd_load', '未取得有效负载基准电压'))
                            emit_point_failure(self, cb_key, {'n': idx, 'mode': mode_label,
                                'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label, 'load_current': cur,
                                **record_time_fields()}, cfg,
                                failure_reason(self, 'setup_ac_pd_load', 'AC/负载设置失败'))
                            continue
                        ac_ready = True
                        _lbl = "%sVds[%s] %dV/%dHz %s%s" % (
                            '原边' if kind == 'primary' else '副边', mode_label, ac_v, ac_f,
                            ("%dV " % pdv) if pdv else "", label)

                        # ---- 预扫描: 显示端档位 + 逃离截止, 读 MAX 定触发阈值 ----
                        # 探头衰减比是实物物理属性(现场固定: 原边 CH4=500x差分/副边 10x),
                        # 以示波器当前 ATTN 为准, 绝不覆盖 —— 覆盖会使显示端/ADC端换算全错
                        actual_attn = attn
                        try:
                            _attn_now = _run_test_measure(self, self.scope.get_attenuation, channel)
                            if _attn_now and _attn_now > 0:
                                actual_attn = _attn_now
                        except _TestStopped:
                            raise
                        except Exception:
                            pass
                        # 显示端档位 1-2-5 序列; ADC 端上限 10V/div => 显示端上限 10xATTN
                        _disp_steps = [1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0, 5000.0]

                        def _vds_prescan(disp_vdiv):
                            """设显示端档位(示波器按 ATTN 自动折算 ADC 档位), 波形触屏截止则逐档放大,
                            返回 (ok, vmax, used_vdiv, clipped)"""
                            try:
                                # 菜单自动隐藏定时: 有信号时 setup_channel 会弹出通道菜单面板,
                                # 该面板无法用 DISP:HID/SYST:MENU 关闭(固件限制); 设置 3S 自动隐藏,
                                # 面板弹出 3s 后自动收起, 到截图时已无面板(预扫描+触发耗时 >3s)
                                try:
                                    _run_test_command(self, self.scope.write, 'DISP:MENU:HIDE 3S')
                                except _TestStopped:
                                    raise
                                except Exception:
                                    pass
                                # 满载大电流时 USB 偶发传输错误 (EMI 干扰), 失败重试一次再放弃
                                ok_ch, info_ch = _run_test_command(self, self.scope.setup_channel, channel, scale=disp_vdiv, offset=0, coupling=coupling, bandwidth=bandwidth)
                                if not ok_ch:
                                    _elog("[Vds] 预扫描通道设置失败(%s), 重试一次" % info_ch)
                                    case_sleep(self, 0.5)
                                    ok_ch, info_ch = _run_test_command(self, self.scope.setup_channel, channel, scale=disp_vdiv, offset=0, coupling=coupling, bandwidth=bandwidth)
                                    if not ok_ch:
                                        _elog("[Vds] 预扫描通道设置重试仍失败: %s" % info_ch)
                                _run_test_command(self, self.scope.set_timebase, timebase)
                                _run_test_command(self, self.scope.set_trigger_mode, 'AUTO', energize=False)
                                # 显式设上升沿触发: prescan 是 AUTO 滚动阶段, 不设置会沿用
                                # 上次测试(如短路测试 fall)的触发边沿, 屏幕上显示为下降沿
                                try:
                                    _run_test_command(self, self.scope.setup_trigger, channel, edge='rise')
                                except _TestStopped:
                                    raise
                                except Exception:
                                    pass
                                case_sleep(self, 0.5)
                                _run_test_command(self, self.scope.add_measurement, channel, 'vmax')
                                case_sleep(self, 0.5)
                                # 测量显示: 基本测量模式, 先清旧项再只打开本通道最大值
                                # (同纹波/动态测试的 SIMP 显示方式, 读数在示波器自带测量列表)
                                try:
                                    _run_test_command(self, self.scope.write, 'MEAS OFF')
                                    case_sleep(self, 0.1)
                                    _run_test_command(self, self.scope.write, 'MEAS:MODE SIMP')
                                    case_sleep(self, 0.1)
                                    _run_test_command(self, self.scope.write, 'MEAS:SIMP:SOUR C%d' % channel)
                                    case_sleep(self, 0.1)
                                    _run_test_command(self, self.scope.write, 'MEAS:SIMP:CLE')
                                    case_sleep(self, 0.1)
                                    _run_test_command(self, self.scope.write, 'MEAS:SIMP:ITEM MAX,ON')
                                    case_sleep(self, 0.1)
                                    _run_test_command(self, self.scope.write, 'MEAS ON')
                                except _TestStopped:
                                    raise
                                except Exception:
                                    pass
                                clipped, detail = _run_test_measure(self, self.scope.check_clipping, channel)
                                if clipped is None:
                                    # USB 满载EMI: 先等通信恢复再重读 (健康检查会自动重连)
                                    _elog("[Vds] 预扫描削顶判定读取失败, 等待 USB 恢复后重读")
                                    for _r in range(10):
                                        if self.scope._connected and _run_test_measure(self, self.scope.query, '*IDN?', timeout=1) not in ('ERROR', 'TIMEOUT', '', None):
                                            break
                                        case_sleep(self, 0.5)
                                    clipped, detail = _run_test_measure(self, self.scope.check_clipping, channel)
                                    if clipped is None:
                                        clipped, detail = _run_test_measure(self, self.scope.check_clipping, channel)
                                steps = [s for s in _disp_steps if s <= 10.0 * actual_attn]
                                for _i in range(3):
                                    if clipped is not True:
                                        break
                                    _cur_vdiv, _ofst = _run_test_measure(self, self.scope.get_vdiv_ofst, channel)
                                    _next = next((s for s in steps if s > (_cur_vdiv or disp_vdiv) * 1.05), None)
                                    if _next is None:
                                        break
                                    _elog("[Vds] 预扫描波形截止(%s), 放大档位到 %gV/div" % (detail, _next))
                                    _run_test_command(self, self.scope.setup_channel, channel, scale=_next, offset=0, coupling=coupling, bandwidth=bandwidth)
                                    case_sleep(self, 0.5)
                                    clipped, detail = _run_test_measure(self, self.scope.check_clipping, channel)
                                vmax = _run_test_measure(self, self.scope.get_measurement, channel, 'vmax')
                                if vmax is None:
                                    # USB 满载EMI: 等通信恢复后重读, 最多 ~5s
                                    _elog("[Vds] 预扫描 MAX 读取失败, 等待 USB 恢复后重读")
                                    for _r in range(10):
                                        if self.scope._connected and _run_test_measure(self, self.scope.query, '*IDN?', timeout=1) not in ('ERROR', 'TIMEOUT', '', None):
                                            break
                                        case_sleep(self, 0.5)
                                    vmax = _run_test_measure(self, self.scope.get_measurement, channel, 'vmax')
                                    if vmax is None:
                                        vmax = _run_test_measure(self, self.scope.get_measurement, channel, 'vmax')
                                used_vdiv, _ofst2 = _run_test_measure(self, self.scope.get_vdiv_ofst, channel)
                                if clipped is not False:
                                    remember_failure(self, 'vds_prescan',
                                                     '预扫描波形仍削顶' if clipped is True else '预扫描削顶状态无法读取')
                                    return False, None, disp_vdiv, clipped
                                if isinstance(vmax, bool) or not isinstance(vmax, (int, float)) or not math.isfinite(vmax) or vmax <= 0:
                                    remember_failure(self, 'vds_prescan', '预扫描MAX未返回有效正数: %r' % vmax)
                                    return False, None, used_vdiv or disp_vdiv, clipped
                                if used_vdiv is not None:
                                    finite_measurement(used_vdiv, '预扫描显示档位', positive=True)
                                clear_failure(self, 'vds_prescan')
                                return True, vmax, used_vdiv or disp_vdiv, clipped
                            except _TestStopped:
                                raise
                            except Exception as e:
                                _elog("Vds预扫描异常: %s" % e)
                                remember_failure(self, 'vds_prescan', '%s: %s' % (type(e).__name__, e))
                                return False, None, disp_vdiv, None

                        # ---- SINGLE 触发采集: _retry_point 3次重试, 阈值95%→90%→80%递减, 失败恢复 ----
                        def _recover():
                            # Vds点恢复: PD串口存活检查 + 负载重置 + 示波器USB健康等待, 便于下次触发 (仿纹波测试)
                            try:
                                if pdv is not None and not self._pd_serial_alive():
                                    self._ensure_pd_serial_alive()
                            except _TestStopped:
                                raise
                            except Exception:
                                pass
                            # 满载大电流 EMI 会让示波器 USB 偶发掉线, 健康检查会自动重连;
                            # 每次 attempt 前等 USB 恢复, 避免重试全部撞在故障窗口上
                            try:
                                for _w in range(12):  # 最多 ~6s
                                    if self.scope._connected and _run_test_measure(self, self.scope.query, '*IDN?', timeout=1) not in ('ERROR', 'TIMEOUT', '', None):
                                        break
                                    case_sleep(self, 0.5)
                            except _TestStopped:
                                raise
                            except Exception:
                                pass
                            try:
                                _run_test_command(self, self.load.set_output, False, energize=False); case_sleep(self, 0.2)
                                _run_test_command(self, self.load.set_current, cur)
                                _run_test_command(self, self.load.set_output, True); case_sleep(self, 1.0)
                            except _TestStopped:
                                raise
                            except Exception:
                                pass

                        clear_scope(self)
                        disp_vdiv = scale  # 显示端等效档位直接下发, 示波器按 ATTN 折算 ADC 档位
                        ok_pre, vmax_pre, used_vdiv, clipped = _vds_prescan(disp_vdiv)
                        if not ok_pre:
                            # USB 满载EMI: 健康检查自动重连需数秒, 等通信恢复后重试一次 prescan
                            _elog("[Vds] 预扫描失败(MAX=%s), 等待 USB 重连后重试" % vmax_pre)
                            for _w in range(20):  # 最多 ~10s
                                if self.scope._connected and _run_test_measure(self, self.scope.query, '*IDN?', timeout=1) not in ('ERROR', 'TIMEOUT', '', None):
                                    break
                                case_sleep(self, 0.5)
                            ok_pre, vmax_pre, used_vdiv, clipped = _vds_prescan(disp_vdiv)
                        if not ok_pre:
                            err_count += 1
                            _elog("[Vds] 预扫描失败(重试后): MAX=%s clipped=%s" % (vmax_pre, clipped))
                            _fail_pre = {'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                                         'pd_v': pdv, 'type': label, 'load_current': cur,
                                         'attn': actual_attn, 'scale': round(used_vdiv or disp_vdiv, 2),
                                         'clipped': clipped, 'valid': False,
                                         'trig_level': None, 'vmax_pre': (round(vmax_pre, 2) if vmax_pre else None),
                                         'vmax': None, 'triggered': False, 'screenshot': None,
                                         **record_time_fields()}
                            self._emit('error', "Vds预扫描失败", failure_reason(self, 'vds_prescan', "MAX=%s" % vmax_pre))
                            emit_native_record(self, cb_key, _fail_pre, cfg)
                            continue

                        _attempt_no = [0]
                        _res = {}

                        def _attempt():
                            _attempt_no[0] += 1
                            # 阈值递减重试: 预扫描 MAX 是统计峰值, 空载时瞬时峰值波动较大,
                            # 95% 阈值常够不到导致长时间不触发; 阈值只用于 SINGLE 抓波形,
                            # 读数取自冻结波形与阈值无关, 故取更保守的 70%→55%→40% 保证触发率
                            ratio = {1: 0.70, 2: 0.55, 3: 0.40}.get(_attempt_no[0], 0.40)
                            trig_level = vmax_pre * ratio
                            _run_test_command(self, self.scope.setup_trigger, channel, edge='rise', level=trig_level)
                            _run_test_command(self, self.scope.set_trigger_mode, 'SINGLE')
                            case_sleep(self, 0.3)
                            if not _run_test_measure(self, self.scope.wait_triggered, timeout=8.0, poll=0.15):
                                return False, "触发超时@%.0f%%MAX" % (ratio * 100)
                            case_sleep(self, 0.3)
                            vmax_final = _run_test_measure(self, self.scope.get_measurement, channel, 'vmax')
                            # USB 满载EMI: 波形已冻结(SINGLE), 重连/恢复后仍可读; 最多 ~5s 等待窗口
                            for _r in range(8):
                                if not isinstance(vmax_final, bool) and isinstance(vmax_final, (int, float)) and math.isfinite(vmax_final) and vmax_final > 0:
                                    break
                                case_sleep(self, 0.6)
                                vmax_final = _run_test_measure(self, self.scope.get_measurement, channel, 'vmax')
                            if isinstance(vmax_final, bool) or not isinstance(vmax_final, (int, float)) or not math.isfinite(vmax_final) or vmax_final <= 0:
                                return False, "触发后读数无效"
                            _res['vmax'] = vmax_final
                            _res['trig_level'] = trig_level
                            return True, vmax_final

                        ok_trig, _vmax_res, _att = self._retry_point(_attempt, _lbl, max_retries=3, recover_fn=_recover)
                        check_case_stop(self)
                        if not ok_trig:
                            err_count += 1
                            _fail_rec = {'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                                         'pd_v': pdv, 'type': label, 'load_current': cur,
                                         'attn': actual_attn, 'scale': round(used_vdiv, 2),
                                         'clipped': clipped, 'valid': False,
                                         'trig_level': None, 'vmax_pre': round(vmax_pre, 2),
                                         'vmax': None, 'triggered': False, 'screenshot': None,
                                         **record_time_fields()}
                            self._emit('error', 'Vds触发失败', '%s 重试3次仍失败: %s' % (_lbl, _vmax_res))
                            emit_native_record(self, cb_key, _fail_rec, cfg)
                            continue

                        # 触发成功: 波形已冻结(SINGLE), 直接截图; 截后恢复 AUTO 供下一点预扫描
                        shot = None
                        if screenshot:
                            ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                            fname = "%s_vds_%s_%dV_%s_%s_%s.png" % (kind, ts, ac_v, ("%dV" % pdv) if pdv else "NOPD", mode_label, label)
                            shot = self.scope_get_screenshot(case_shot_path(self, 'vds', fname))
                        try:
                            _run_test_command(self, self.scope.set_trigger_mode, 'AUTO', energize=False)
                        except _TestStopped:
                            raise
                        except Exception as error:
                            report_failure(self, 'Vds 截图后 AUTO 恢复失败', str(error), phase='cleanup')
                        record = {
                            'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                            'pd_v': pdv, 'type': label, 'load_current': cur,
                            'attn': actual_attn, 'scale': round(used_vdiv, 2), 'clipped': clipped,
                            'trig_level': round(_res.get('trig_level'), 2) if _res.get('trig_level') else None,
                            'vmax_pre': round(vmax_pre, 2),
                            'vmax': round(_res.get('vmax'), 2) if _res.get('vmax') else None,
                            'triggered': True, 'valid': True,
                            'screenshot': shot, **record_time_fields(),
                        }
                        emit_native_record(self, cb_key, record, cfg)
                    except _TestStopped:
                        raise
                    except Exception as e:
                        err_count += 1
                        self._emit('error', "Vds测试点异常", str(e))
                        emit_point_failure(self, cb_key, {'n': idx, 'mode': mode_label,
                            'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label,
                            'load_current': cur, **record_time_fields()}, cfg, e)
                    case_sleep(self, 0.3)
        except _TestStopped:
            raise
        except Exception as e:
            if not isinstance(e, _TestStopped):
                err_count += 1
            self.running = False
            self._emit('error', "Vds测试异常终止", str(e))
        finally:
            finish_case_flow(self, use_pd, err_count)
            if _owns_run_id:
                clear_run_id()

    def _zvs_test_loop(self, cfg):
        clear_case_screenshots(self, 'zvs')
        # 本次运行关联 id: 同线程日志自动附加 [run=<id>], 可按 id 回放整轮ZVS测试 (#3)
        _owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'zvs-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            _owns_run_id = True
            _elog("[ZVS] 本次运行关联 id: %s" % self._run_id)
        err_count = 0
        use_pd = cfg.get('use_pd', False)
        pd_v_list = cfg.get('pd_v_list', [None])
        load_points = cfg.get('load_points', [])
        ac_groups = cfg.get('ac_groups', [(115, 60, 'ZVS禁用'), (230, 50, 'ZVS启用')])
        screenshot = cfg.get('screenshot', True)
        mode_label = 'PD' if use_pd else '适配器'
        # ZVS 三被测数据: 原边Vds / 副边整流Vds / 副边整流Vgs, 各自选通道
        _zvs_ch_map = (cfg.get('scope') or {}).get('ch_map', {}) or {}
        ch_pvds = int(_zvs_ch_map.get('pvds', 1) or 1)
        ch_svds = int(_zvs_ch_map.get('svds', 2) or 2)
        ch_svgs = int(_zvs_ch_map.get('svgs', 3) or 3)
        # ch_labels 按"逻辑通道1/2/3"标注语义 (record 仍存 ch1/ch2/ch3 字段, 保持表头稳定)
        ch_labels = {1: '原边Vds', 2: '副边整流Vds', 3: '副边整流Vgs'}
        total = len(ac_groups) * len(pd_v_list) * len(load_points)
        idx = 0
        self._emit('progress', 0, total)
        if use_pd:
            ok, info = self._ensure_pd_connected()
            check_case_stop(self)
            if not ok:
                self._emit('error', 'PD诱骗器连接失败', info)
                self.running = False
                finish_case_flow(self, use_pd, max(1, err_count))
                return

        try:
            for ac_v, ac_f, note in ac_groups:
                if not self.running: break
                for pdv in pd_v_list:
                    if not self.running: break
                    for label, cur in load_points:
                        if not self.running: break
                        idx += 1
                        self._emit('progress', idx, total)
                        self._emit('status', "ZVS[%s]: %dV/%dHz(%s) %s %s" % (
                            mode_label, ac_v, ac_f, note, ("%dV" % pdv) if pdv else "", label))
                        try:
                            ok, vout = self._setup_ac_pd_load(ac_v, ac_f, pdv, cur, settle=2.0, use_pd=use_pd)
                            check_case_stop(self)
                            if not ok:
                                err_count += 1
                                self._emit('error', "AC/负载设置失败", failure_reason(
                                    self, 'setup_ac_pd_load', '未取得有效负载基准电压'))
                                emit_point_failure(self, 'zvs_data', {'n': idx, 'mode': mode_label,
                                    'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label, 'load_current': cur,
                                    **record_time_fields()}, cfg,
                                    failure_reason(self, 'setup_ac_pd_load', 'AC/负载设置失败'))
                                continue
                            # 示波器: 清测量 → autoset → 应用前端参数 → 3个被测数据各测MAX → 读MAX → 截图
                            clear_scope(self)
                            _run_test_command(self, self.scope.autoset, timeout=6.0)
                            apply_case_scope(self, cfg.get('scope') or {})
                            case_sleep(self, 0.3)
                            zvs_chs = [ch_pvds, ch_svds, ch_svgs]
                            for ch in zvs_chs:
                                _run_test_command(self, self.scope.add_measurement, ch, 'vmax')
                            case_sleep(self, 1.5)  # 等波形稳定
                            scope_actual, vmax_vals = read_zvs_frame(self, cfg.get('scope') or {})
                            shot = None
                            if screenshot:
                                ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                                fname = "zvs_%s_%dV_%s_%s_%s.png" % (ts, ac_v, ("%dV" % pdv) if pdv else "NOPD", mode_label, note)
                                shot = self.scope_get_screenshot(case_shot_path(self, 'zvs', fname))
                            # record 仍用 ch1/ch2/ch3 字段(表头稳定), 值按 ch_map 映射到对应物理量通道
                            record = {
                                'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                                'note': note, 'pd_v': pdv, 'type': label, 'load_current': cur,
                                'valid': True, 'ch_map': dict(_zvs_ch_map), 'scope_actual': scope_actual,
                                'ch1_label': ch_labels[1], 'ch1_vmax': vmax_vals.get(ch_pvds),
                                'ch2_label': ch_labels[2], 'ch2_vmax': vmax_vals.get(ch_svds),
                                'ch3_label': ch_labels[3], 'ch3_vmax': vmax_vals.get(ch_svgs),
                                'screenshot': shot, **record_time_fields(),
                            }
                            emit_native_record(self, 'zvs_data', record, cfg)
                        except _TestStopped:
                            raise
                        except Exception as e:
                            err_count += 1
                            self._emit('error', "ZVS测试点异常", str(e))
                            emit_point_failure(self, 'zvs_data', {'n': idx, 'mode': mode_label,
                                'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label,
                                'load_current': cur, **record_time_fields()}, cfg, e)
                        case_sleep(self, 0.3)
        except _TestStopped:
            raise
        except Exception as e:
            if not isinstance(e, _TestStopped):
                err_count += 1
            self.running = False
            self._emit('error', "ZVS测试异常终止", str(e))
        finally:
            finish_case_flow(self, use_pd, err_count)
            if _owns_run_id:
                clear_run_id()

    def _cs_test_loop(self, cfg):
        clear_case_screenshots(self, 'cs')
        # 本次运行关联 id: 同线程日志自动附加 [run=<id>], 可按 id 回放整轮CS测试 (#3)
        _owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'cs-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            _owns_run_id = True
            _elog("[CS] 本次运行关联 id: %s" % self._run_id)
        err_count = 0
        use_pd = cfg.get('use_pd', False)
        pd_v_list = cfg.get('pd_v_list', [None])
        load_points = cfg.get('load_points', [])
        ac_groups = cfg.get('ac_groups', [(90, 60, ''), (264, 50, '')])
        screenshot = cfg.get('screenshot', True)
        scope_cfg = cfg.get('scope') or {}
        channel = int(scope_cfg.get('ch_map', {}).get('cs', 1) or 1)
        scale = float(scope_cfg.get('scale', 0.2) or 0.2)
        timebase = float(scope_cfg.get('timebase', 0.01) or 0.01)
        coupling = scope_cfg.get('coupling', 'DC') or 'DC'
        bandwidth = scope_cfg.get('bandwidth', '20M') or '20M'
        trigger = scope_cfg.get('trigger', 'AUTO') or 'AUTO'
        mode_label = 'PD' if use_pd else '适配器'
        total = len(ac_groups) * len(pd_v_list) * len(load_points)
        idx = 0
        self._emit('progress', 0, total)
        if use_pd:
            ok, info = self._ensure_pd_connected()
            check_case_stop(self)
            if not ok:
                self._emit('error', 'PD诱骗器连接失败', info)
                self.running = False
                finish_case_flow(self, use_pd, max(1, err_count))
                return

        try:
            for ac_v, ac_f, note in ac_groups:
                if not self.running: break
                for pdv in pd_v_list:
                    if not self.running: break
                    for label, cur in load_points:
                        if not self.running: break
                        idx += 1
                        self._emit('progress', idx, total)
                        self._emit('status', "CS[%s]: %dV/%dHz %s %s" % (
                            mode_label, ac_v, ac_f, ("%dV" % pdv) if pdv else "", label))
                        try:
                            ok, vout = self._setup_ac_pd_load(ac_v, ac_f, pdv, cur, settle=2.0, use_pd=use_pd)
                            check_case_stop(self)
                            if not ok:
                                err_count += 1
                                self._emit('error', "AC/负载设置失败", failure_reason(
                                    self, 'setup_ac_pd_load', '未取得有效负载基准电压'))
                                emit_point_failure(self, 'cs_data', {'n': idx, 'mode': mode_label,
                                    'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label, 'load_current': cur,
                                    **record_time_fields()}, cfg,
                                    failure_reason(self, 'setup_ac_pd_load', 'AC/负载设置失败'))
                                continue
                            _run_test_command(self, self.scope.clear_cursors)
                            _run_test_command(self, self.scope.setup_channel, channel, scale=scale,
                                              offset=scope_cfg.get('offset', 0), coupling=coupling, bandwidth=bandwidth)
                            _run_test_command(self, self.scope.set_timebase, timebase)
                            _run_test_command(self, self.scope.setup_max_display, channel)
                            _run_test_command(self, self.scope.setup_trigger, channel,
                                              edge=scope_cfg.get('trigger_edge', 'RISE').lower(), level=0)
                            _run_test_command(self, self.scope.set_trigger_mode, trigger)
                            case_sleep(self, 1.5)
                            vmax_val = finite_measurement(_run_test_measure(self, self.scope.get_measurement, channel, 'vmax'), 'CS MAX')
                            shot = None
                            if screenshot:
                                ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                                fname = "cs_%s_%dV_%s_%s_%s.png" % (ts, ac_v, ("%dV" % pdv) if pdv else "NOPD", mode_label, label)
                                shot = self.scope_get_screenshot(case_shot_path(self, 'cs', fname))
                            record = {
                                'n': idx, 'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f,
                                'pd_v': pdv, 'type': label, 'load_current': cur,
                                'scale': scale, 'vmax': vmax_val, 'channel': channel, 'note': note, 'valid': True,
                                'screenshot': shot, **record_time_fields(),
                            }
                            emit_native_record(self, 'cs_data', record, cfg)
                        except _TestStopped:
                            raise
                        except Exception as e:
                            err_count += 1
                            self._emit('error', "CS测试点异常", str(e))
                            emit_point_failure(self, 'cs_data', {'n': idx, 'mode': mode_label,
                                'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv, 'type': label,
                                'load_current': cur, **record_time_fields()}, cfg, e)
                        case_sleep(self, 0.3)
        except _TestStopped:
            raise
        except Exception as e:
            if not isinstance(e, _TestStopped):
                err_count += 1
            self.running = False
            self._emit('error', "CS测试异常终止", str(e))
        finally:
            finish_case_flow(self, use_pd, err_count)
            if _owns_run_id:
                clear_run_id()
