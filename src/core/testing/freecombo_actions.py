from src.utils.record_time import record_time_fields
from src.core.testing.commands import _run_test_command, _run_test_measure
"""RecipeActions: explicit business boundary extracted from the engine facade."""
import time
import datetime
from src.utils.logger import log as _elog
from src.core.testing.commands import _TestStopped
from src.core.testing.test_cases import case_shot_path, capture_action_result
from src.core.testing.failures import clear_failure, failure_reason, report_failure


class RecipeActions:
    def _fc_dispatch(self, inst, action, params):
        """执行单个仪器动作, 返回读数 dict (无读数则空 dict)。未知动作抛异常。"""
        p = params or {}
        def _f(key, default=0.0):
            try: return float(p.get(key, default))
            except (TypeError, ValueError): return default
        if inst == 'ac':
            if action == 'set_vf':
                _run_test_command(self, self.ac.set_vf, _f('v'), _f('f', 50)); return {}
            if action == 'output_on':
                _run_test_command(self, self.ac.set_output, True); return {}
            if action == 'output_off':
                _run_test_command(self, self.ac.set_output, False, energize=False); return {}
            if action == 'measure':
                # IT7324 驱动方法为 measure_vi (曾误写 read_vi 致测量恒为 None)
                v, i, pw = _run_test_measure(self, self.ac.measure_vi)
                return {'ac_v': v, 'ac_i': i, 'ac_p': pw}
        elif inst == 'load':
            if action == 'set_current':
                _run_test_command(self, self.load.set_current, _f('current')); return {}
            if action == 'set_mode':
                _run_test_command(self, self.load.set_load_mode, str(p.get('mode', 'CC')).upper(), _f('value')); return {}
            if action == 'set_voltage':
                _run_test_command(self, self.load.set_load_mode, 'CV', _f('v')); return {}
            if action == 'set_resistance':
                _run_test_command(self, self.load.set_load_mode, 'CR', _f('ohm')); return {}
            if action == 'set_power':
                _run_test_command(self, self.load.set_load_mode, 'CW', _f('w')); return {}
            if action == 'set_slew':
                _fall = p.get('fall')
                try: _fall_v = float(_fall)
                except (TypeError, ValueError): _fall_v = None
                _run_test_command(self, self.load.set_current_slew, _f('rise'), _fall_v); return {}
            if action == 'short_on':
                _run_test_command(self, self.load.set_short, True); return {}
            if action == 'short_off':
                _run_test_command(self, self.load.set_short, False, energize=False); return {}
            if action == 'output_on':
                _run_test_command(self, self.load.set_output, True); return {}
            if action == 'output_off':
                _run_test_command(self, self.load.set_output, False, energize=False); return {}
            if action == 'dynamic':
                _run_test_command(self, self.load.set_dynamic_mode, _f('low_a'), _f('high_a'), _f('freq', 100), _f('duty', 50))
                _run_test_command(self, self.load.set_output, True)
                _run_test_command(self, self.load.trigger)
                return {}
            if action == 'stop_dynamic':
                _run_test_command(self, self.load.stop_dynamic_mode, energize=False); return {}
            if action == 'measure':
                v, i, pw = _run_test_measure(self, self.load.read_vi); return {'load_v': v, 'load_i': i, 'load_p': pw}
        elif inst == 'dmm':
            # SDM3065X 无官方手册收录于 docs/参考文档, 仅开放已验证的电压测量
            if action == 'measure':
                return {'vout': _run_test_measure(self, self.dmm.read_voltage)}
        elif inst == 'pwr':
            if action == 'measure':
                return _run_test_measure(self, self.pwr.read_all) or {}
            if action == 'read_item':
                param = str(p.get('param', 'pin'))
                r = _run_test_measure(self, self.pwr.read_all) or {}
                return {param: r.get(param)}
            if action == 'integration_on':
                _run_test_command(self, self.pwr.set_integration, True); return {}
            if action == 'integration_off':
                _run_test_command(self, self.pwr.set_integration, False, energize=False); return {}
        elif inst == 'pd':
            def _pd_action(method_name, *values):
                method = getattr(self.pd, method_name, None)
                if not callable(method):
                    raise ValueError('PD action is unavailable: %s' % method_name)
                _run_test_command(self, method, *values, pd_voltage=True)
                return {}
            if action == 'set_voltage':
                # force 默认 False: 驱动层同电压跳过协商 (pd_decoy.set_voltage
                # 1079 行 skip-if-same), 对齐旧循环同档仅等 0.3s 的语义;
                # 需要强制重协商的场景 (如 OCP 粗扫触发后恢复) 配方显式传 force。
                _run_test_command(self, self.pd.set_voltage, _f('v'), force=bool(p.get('force', False)), pd_voltage=True); return {}
            if action == 'set_protocol':
                _run_test_command(self, self.pd.set_protocol, str(p.get('protocol', 'pd'))); return {}
            if action == 'set_voltage_qc':
                return _pd_action('set_voltage_qc', _f('v'))
            if action == 'set_voltage_qc3':
                return _pd_action('set_voltage_qc3', _f('mv'))
            if action == 'qc3_inc':
                return _pd_action('qc3_inc', max(1, int(_f('steps', 1))))
            if action == 'qc3_dec':
                return _pd_action('qc3_dec', max(1, int(_f('steps', 1))))
            if action == 'set_voltage_fcp':
                return _pd_action('set_voltage_fcp', _f('v'))
            if action == 'set_voltage_scp':
                return _pd_action('set_voltage_scp', _f('volt_mv'), _f('cur_ma'))
            if action == 'set_voltage_afc':
                return _pd_action('set_voltage_afc', _f('v'))
            if action == 'set_voltage_ufcs':
                return _pd_action('set_voltage_ufcs', int(p.get('pos', 0)), int(_f('volt_mv')), int(_f('cur_ma')))
            if action == 'detect':
                # 协议检测约 30~60s, 逐协议真实握手; 结果以字符串记录便于结果表展示
                detected, _details, err = _run_test_measure(self, self.pd.detect_protocols)
                if err:
                    raise RuntimeError('Protocol detection failed: %s' % err)
                return {'protocols': '/'.join(detected) if detected else 'none'}
            if action == 'read_status':
                mv, ma, err = _run_test_measure(self, self.pd.get_status)
                if err:
                    raise RuntimeError('PD status failed: %s' % err)
                return {'pd_mv': mv, 'pd_ma': ma}
        elif inst == 'temp':
            if action == 'read':
                temps = _run_test_measure(self, self.temp_meter.read_temperatures) or []
                # NaN(断偶/短路/通道关) → None; 最多记 8 通道
                return {'t%d' % (i + 1): (None if (isinstance(v, float) and v != v) else v)
                        for i, v in enumerate(temps[:8])}
        elif inst == 'scope':
            ch = int(p.get('channel', 1))
            if action == 'auto_scale':
                _run_test_command(self, self.scope.auto_scale, ch); return {}
            if action == 'auto_scale_fast':
                # 程序化档位设定 (修复101): 小档位粗测 → 算档位 → 回读确认,
                # 典型 1 次 PAVA ~3-5s (auto_scale 5-7 次 ~21s)。
                # probe_vdiv: 粗测起始档, 缺省 50mV/div, 内部 clamp 到 ≤0.05
                # (修复103: 0.2 大档对小信号 PAVA 返回 '****' 并永久死锁,
                # 全程小档实测无持久失效)
                try:
                    _probe = float(p.get('probe_vdiv', 0.05))
                except (TypeError, ValueError):
                    _probe = 0.05
                try:
                    _ratio = float(p.get('target_ratio', 0.6))
                except (TypeError, ValueError):
                    _ratio = 0.6
                _ok, _vdiv, _vpp, _info = self._prog_scale(ch, _probe, _ratio)
                if not _ok:
                    raise RuntimeError('程序化档位设定失败: %s' % _info)
                return {'vdiv': _vdiv, 'vpp': _vpp, 'info': _info}
            if action == 'setup_channel':
                def _opt(key):
                    v = p.get(key)
                    if v in (None, ''):
                        return None
                    try: return float(v)
                    except (TypeError, ValueError): return None
                _cpl = p.get('coupling')
                _cpl = str(_cpl).upper() if _cpl else None
                _bwl = p.get('bandwidth')
                _bwl = str(_bwl).upper() if _bwl else None
                _scale, _ofs = _opt('scale'), _opt('offset')
                # 设置回读确认: 读回 VDIV/OFST/CPL/BWL 核对, 不一致重设一次再验
                # (测试间状态隔离: 上一条测试可能改动过这些参数, 回读暴露未生效)
                rb = {'applied': None}
                for _attempt in range(2):
                    ok, info = _run_test_command(self, self.scope.setup_channel, ch, scale=_scale, offset=_ofs,
                                                        coupling=_cpl, bandwidth=_bwl)
                    if not ok:
                        raise RuntimeError(info)
                    _getter = getattr(self.scope, 'get_vdiv_ofst', None)
                    _vd, _of = _getter(ch) if _getter else (None, None)
                    _gcp = getattr(self.scope, 'get_coupling', None)
                    _cp = _gcp(ch) if _gcp else None
                    _gbw = getattr(self.scope, 'get_bandwidth', None)
                    _bw = _gbw(ch) if _gbw else None
                    if _getter is None and _gcp is None and _gbw is None:
                        break  # 无回读能力 (驱动/桩), 跳过验证
                    ok_v = _scale is None or self._rb_close(_scale, _vd, 1e-6)
                    ok_o = _ofs is None or self._rb_close(_ofs, _of, 1e-3)
                    ok_c = _cpl is None or (_cp is not None and str(_cp).upper() == str(_cpl).upper())
                    ok_b = _bwl is None or (_bw is not None and str(_bw).upper() == str(_bwl).upper())
                    rb = {'scale_rb': _vd, 'offset_rb': _of, 'coupling_rb': _cp, 'bandwidth_rb': _bw,
                          'applied': 1 if (ok_v and ok_o and ok_c and ok_b) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器 CH%d 设置回读不一致: 期望 scale=%s offset=%s coupling=%s bandwidth=%s 回读 %s'
                          % (ch, _scale, _ofs, _cpl, _bwl, rb))
                return rb
            if action == 'set_timebase':
                _td = _f('tdiv')
                rb = {'applied': None}
                for _attempt in range(2):
                    _run_test_command(self, self.scope.set_timebase, _td)
                    _getter = getattr(self.scope, 'get_timebase', None)
                    if _getter is None:
                        break
                    _got = _getter()
                    rb = {'tdiv_rb': _got,
                          'applied': 1 if self._rb_close(_td, _got, 1e-9) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器时基设置回读不一致: 期望 %s 回读 %s' % (_td, rb.get('tdiv_rb')))
                return rb
            if action == 'setup_trigger':
                _lvl = p.get('level')
                try: _lvl_f = float(_lvl)
                except (TypeError, ValueError): _lvl_f = None
                _edge = str(p.get('edge', 'rise'))
                rb = {'applied': None}
                for _attempt in range(2):
                    _run_test_command(self, self.scope.setup_trigger, ch, edge=_edge, level=_lvl_f)
                    _getter = getattr(self.scope, 'get_trigger_setup', None)
                    if _getter is None:
                        break
                    _ts = _getter() or {}
                    ok_e = str(_ts.get('edge') or '').upper() == _edge.upper()
                    ok_l = _lvl_f is None or self._rb_close(_lvl_f, _ts.get('level'), 5e-3)
                    rb = {'edge_rb': _ts.get('edge'), 'level_rb': _ts.get('level'),
                          'applied': 1 if (ok_e and ok_l) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器触发设置回读不一致: 期望 edge=%s level=%s 回读 %s'
                          % (_edge, _lvl_f, rb))
                return rb
            if action == 'set_trigger_mode':
                # 触发模式切换 + 回读确认 (测试间状态隔离: 上一条测试可能停在 STOP/SINGLE)
                _mode = str(p.get('mode', 'AUTO')).upper()
                rb = {'applied': None}
                for _attempt in range(2):
                    try:
                        _run_test_command(self, self.scope.set_trigger_mode, _mode)
                    except Exception:
                        pass
                    _getter = getattr(self.scope, 'get_trigger_mode', None)
                    if _getter is None:
                        break
                    _got = _getter()
                    rb = {'mode_rb': _got,
                          'applied': 1 if (_got is not None and str(_got).upper() == _mode) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器触发模式回读不一致: 期望 %s 回读 %s' % (_mode, rb.get('mode_rb')))
                return rb
            if action == 'set_persistence':
                # 余辉开关 + 回读确认 (纹波截图关余辉防残影; 状态隔离同上)
                _on = bool(p.get('on', False))
                rb = {'applied': None}
                for _attempt in range(2):
                    try:
                        _run_test_command(self, self.scope.set_persistence, _on)
                    except Exception:
                        pass
                    _getter = getattr(self.scope, 'get_persistence', None)
                    if _getter is None:
                        break
                    _got = _getter()
                    rb = {'persistence_rb': _got,
                          'applied': 1 if (_got is not None and bool(_got) == bool(_on)) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器余辉回读不一致: 期望 %s 回读 %s' % (_on, rb.get('persistence_rb')))
                return rb
            if action == 'set_attenuation':
                # 探头衰减比 + 回读确认 (衰减比错 10 倍会连累 VDIV/PAVA 全部读数)
                _attn = _f('attn')
                rb = {'applied': None}
                for _attempt in range(2):
                    try:
                        _run_test_command(self, self.scope.set_attenuation, ch, _attn)
                    except Exception:
                        pass
                    _getter = getattr(self.scope, 'get_attenuation', None)
                    if _getter is None:
                        break
                    _got = _getter(ch)
                    rb = {'attn_rb': _got,
                          'applied': 1 if self._rb_close(_attn, _got, 1e-6) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器 CH%d 衰减比回读不一致: 期望 %s 回读 %s'
                          % (ch, _attn, rb.get('attn_rb')))
                return rb
            if action == 'dyn_vertical':
                # 动态响应垂直定位 + 回读确认 (对齐旧循环每点两阶段调节
                # _dyn_coarse_probe → _dyn_setup_vertical): 大档位粗测找信号 →
                # 按实测摆幅选 VDIV + OFST=-(vmax+vmin)/2 使波形居中。
                # 配方语言无法表达先测后设的条件分支, 故封装为引擎动作;
                # 回读 VDIV/OFST 确认定位生效 (离屏信号 PAVA 读数是垃圾值,
                # 垂直没定位好 = 动态测量全 None)。
                # 粗测前必须 MEAS OFF (对齐旧循环 _prepare_scope_once 干净状态):
                # 上一点 setup_measurements 遗留的 MEAS:SIMP 会让 PAVA 超时/返回
                # 垃圾值 → 粗测假命中 → 垂直错位 (实机 9V/12V 点根因)。
                _vref = _f('vout', None)
                rb = {'applied': None}
                _mid = None
                try:
                    _run_test_command(self, self.scope.write, 'MEAS OFF')
                    _vmax_c, _vmin_c = self._dyn_coarse_probe(ch, _vref)
                    _scale, _ofst = self._dyn_setup_vertical(ch, _vref,
                                                            vmax_c=_vmax_c, vmin_c=_vmin_c)
                    # 触发电平推导: 粗测中点 (对齐旧循环 _trig_level=(vmax_c+vmin_c)/2);
                    # 粗测失败回退 vout 兜底。配方绑定此读数传给 arm_wait。
                    if _vmax_c is not None and _vmin_c is not None:
                        _mid = (_vmax_c + _vmin_c) / 2.0
                    elif _vref is not None:
                        _mid = _vref
                except Exception:
                    _scale = _ofst = None
                if _scale is None:
                    return rb
                for _attempt in range(2):
                    _getter = getattr(self.scope, 'get_vdiv_ofst', None)
                    if _getter is None:
                        break
                    _vd, _of = _getter(ch)
                    ok_v = self._rb_close(_scale, _vd, 1e-3)
                    ok_o = self._rb_close(_ofst, _of, 1e-3)
                    rb = {'vdiv_rb': _vd, 'offset_rb': _of,
                          'applied': 1 if (ok_v and ok_o) else 0}
                    if rb['applied']:
                        break
                    # 回读不一致 → 重设一次再验
                    try:
                        self._dyn_setup_vertical(ch, _vref, vmax_c=_vmax_c, vmin_c=_vmin_c)
                    except Exception:
                        pass
                if rb['applied'] == 0:
                    _elog('[配方] 示波器动态垂直定位回读不一致: 期望 VDIV=%s OFST=%s 回读 %s'
                          % (_scale, _ofst, rb))
                rb['midpoint'] = _mid
                return rb
            if action == 'force_trigger':
                _run_test_command(self, self.scope.force_trigger); return {}
            if action == 'autoset':
                _run_test_command(self, self.scope.autoset); return {}
            if action == 'measure':
                param = str(p.get('param', 'vpp'))
                return {param: _run_test_measure(self, self.scope.get_measurement, ch, param)}
            if action == 'measure_multi':
                # 多通道多参数测量: [{channel, param}...] → {'ch<channel>_<param>': 值, ...}
                # 单项读数 None (PAVA 返回 '****'/测量未就绪) 时内部重试 ≤4 次,
                # 对齐旧循环纹波读数重试语义 (实机: auto_scale 后 PAVA 偶发 '****',
                # 恢复时间 >1s (同点 vrms 在 vpp 后 0.6s 读到、5s 后截图正常);
                # 修复102: 间隔 1.0→0.5s, 窗口 4s→2.5s — auto_scale_fast 粗测
                # 已让 PAVA 就绪, 重试仅在异常路径触发, 0.5s 间隔足够)。
                out = {}
                for _item in (p.get('channels') or []):
                    try:
                        _ch = int(_item.get('channel', 1))
                        _pm = str(_item.get('param', 'vpp')).lower()
                    except (TypeError, ValueError, AttributeError):
                        continue
                    _val = None
                    for _att in range(5):
                        try:
                            _val = _run_test_measure(self, self.scope.get_measurement, _ch, _pm)
                        except Exception:
                            _val = None
                        if _val is not None:
                            break
                        time.sleep(0.5)  # 测量系统未就绪, 稍候重试
                    out['ch%d_%s' % (_ch, _pm)] = _val
                return out
            if action == 'setup_measurements':
                # 动态测量系统配置 (MEAS ON + PKPK/MAX/MIN, 对齐旧循环
                # setup_dynamic_measurements): measure_multi 直读前必须先配置,
                # 否则 MEAS 项未装载读数恒 None (实机验证动态配方 5 点全 None 根因)
                rb = {'applied': None}
                for _attempt in range(2):
                    try:
                        _run_test_command(self, self.scope.setup_dynamic_measurements, ch)
                    except Exception:
                        pass
                    # 回读确认: 目标通道显示 ON + 测量源=目标通道 + MEAS 已有可读测量值
                    _tra = None
                    _src = None
                    _probe = None
                    try:
                        _tra = 'ON' in str(_run_test_measure(self, self.scope.query, 'C%d:TRA?' % ch, timeout=2) or '').upper()
                        _gsrc = getattr(self.scope, 'get_measure_source', None)
                        _src = _gsrc() if _gsrc else None
                        _probe = _run_test_measure(self, self.scope.get_measurement, ch, 'vpp')
                    except Exception:
                        pass
                    _src_ok = _src is None or str(_src).upper() == 'C%d' % ch
                    rb = {'trace_rb': _tra, 'meas_src_rb': _src, 'probe_rb': _probe,
                          'applied': 1 if (_tra is True and _src_ok and _probe is not None) else 0}
                    if rb['applied']:
                        break
                if rb['applied'] == 0:
                    _elog('[配方] 示波器 CH%d 测量配置回读未生效: %s' % (ch, rb))
                return rb
            if action == 'setup_max_display':
                _run_test_command(self, self.scope.setup_max_display, ch)
                return {}
            if action == 'add_measurement':
                _run_test_command(self, self.scope.add_measurement, ch, str(p.get('param', 'vpp')).lower())
                return {}
            if action == 'screenshot':
                fn = 'freecombo_%s_ch%d.png' % (datetime.datetime.now().strftime('%Y%m%d_%H%M%S'), ch)
                return capture_action_result(self, case_shot_path(self, 'freecombo', fn))
            if action == 'wait_trigger':
                started = time.time()
                triggered = _run_test_measure(self, self.scope.wait_triggered, timeout=_f('timeout', 10), poll=0.1)
                return {'triggered': int(bool(triggered)), 'elapsed': round(time.time() - started, 2)}
            if action == 'check_clipping':
                value = _run_test_measure(self, self.scope.check_clipping, ch)
                if isinstance(value, tuple):
                    value = value[0]
                if not isinstance(value, bool):
                    raise RuntimeError('Clipping measurement is unavailable')
                return {'clipped': value}
            if action in ('arm_wait', 'arm_only'):
                # SINGLE 布防 (Arm→Ready) 后轮询触发或超时; 写法对齐 _short_test_loop
                _edge = str(p.get('edge', 'rise')).lower()
                _lvl = p.get('level')
                try:
                    _lvl_f = float(_lvl)
                except (TypeError, ValueError):
                    _lvl_f = None
                try:
                    _to = float(p.get('timeout', 10))
                except (TypeError, ValueError):
                    _to = 10.0
                _t0 = time.time()
                _rb = {'applied': None}
                try:
                    _run_test_command(self, self.scope.setup_trigger, ch, edge=_edge, level=_lvl_f)
                    _run_test_command(self, self.scope.set_trigger_mode, 'SINGLE')
                except Exception:
                    pass
                # 触发设置回读确认: level 未生效时高电压档跌落永不触发 → 测量恒 None
                # 同时确认触发模式已切到 SINGLE (上一条测试可能停在 STOP/AUTO)
                _tgetter = getattr(self.scope, 'get_trigger_setup', None)
                _mgetter = getattr(self.scope, 'get_trigger_mode', None)
                if _tgetter is not None or _mgetter is not None:
                    _ts = (_tgetter() or {}) if _tgetter else {}
                    _mode = _mgetter() if _mgetter else None
                    ok_e = str(_ts.get('edge') or '').upper() == str(_edge).upper()
                    ok_l = _lvl_f is None or self._rb_close(_lvl_f, _ts.get('level'), 5e-3)
                    ok_m = _mode is None or str(_mode).upper() == 'SINGLE'
                    _rb = {'edge_rb': _ts.get('edge'), 'level_rb': _ts.get('level'),
                           'mode_rb': _mode, 'applied': 1 if (ok_e and ok_l and ok_m) else 0}
                    if _rb['applied'] == 0:
                        # 重设一次再验 (SINGLE 已布防, 重设前先回 AUTO 避免状态错乱)
                        try:
                            _run_test_command(self, self.scope.set_trigger_mode, 'AUTO', energize=False)
                            _run_test_command(self, self.scope.setup_trigger, ch, edge=_edge, level=_lvl_f)
                            _run_test_command(self, self.scope.set_trigger_mode, 'SINGLE')
                            _ts2 = (_tgetter() or {}) if _tgetter else {}
                            ok_e2 = str(_ts2.get('edge') or '').upper() == str(_edge).upper()
                            ok_l2 = _lvl_f is None or self._rb_close(_lvl_f, _ts2.get('level'), 5e-3)
                            _mode2 = _mgetter() if _mgetter else None
                            ok_m2 = _mode2 is None or str(_mode2).upper() == 'SINGLE'
                            _rb = {'edge_rb': _ts2.get('edge'), 'level_rb': _ts2.get('level'),
                                   'mode_rb': _mode2, 'applied': 1 if (ok_e2 and ok_l2 and ok_m2) else 0}
                        except Exception:
                            pass
                        if _rb['applied'] == 0:
                            _elog('[配方] 示波器触发回读不一致: 期望 edge=%s level=%s mode=SINGLE 回读 %s'
                                  % (_edge, _lvl_f, _rb))
                # 等待布防完成: 触发刚设置就轮询会落在布防窗口内漏判 (实测 ~0.5s)
                for _w in range(15):
                    if not self.running:
                        raise _TestStopped('Test cancelled during trigger arming')
                    try:
                        if 'Ready' in str(_run_test_measure(self, self.scope.query, 'TRIG:STAT?', timeout=1)):
                            break
                    except Exception:
                        pass
                    time.sleep(0.2)
                if action == 'arm_only':
                    return dict(_rb, armed=1)
                _trig = False
                try:
                    _trig = _run_test_measure(self, self.scope.wait_triggered, timeout=_to, poll=0.1)
                except Exception:
                    _trig = False
                _out = {'triggered': 1 if _trig else 0, 'elapsed': round(time.time() - _t0, 2)}
                if _rb.get('applied') is not None:
                    _out.update({'level_rb': _rb.get('level_rb'), 'edge_rb': _rb.get('edge_rb'),
                                 'mode_rb': _rb.get('mode_rb'), 'applied': _rb.get('applied')})
                return _out
            if action == 'freeze_capture':
                # STOP(冻结) → 等 hold_s → 截图 → 恢复 AUTO (对齐纹波循环冻结时序)
                try:
                    _hold = float(p.get('hold_s', 5))
                except (TypeError, ValueError):
                    _hold = 5.0
                _shots_dir = getattr(self, '_fc_shots_dir', None) or 'freecombo'
                _sleeper = getattr(self, '_fc_sleep', None) or (lambda s: time.sleep(s))
                _path = None
                _capture = None
                _restore_error = None
                _mode_rb = None
                try:
                    _run_test_command(self, self.scope.write, 'STOP', energize=False)
                    _sleeper(_hold)
                    _fn = 'freecombo_%s_ch%d.png' % (
                        datetime.datetime.now().strftime('%Y%m%d_%H%M%S'), ch)
                    _capture = capture_action_result(self, case_shot_path(self, _shots_dir, _fn))
                    _path = _capture['screenshot']
                finally:
                    # 无论成败都恢复 AUTO 扫描, 避免示波器停在 STOP; 回读确认恢复生效
                    try:
                        _run_test_command(self, self.scope.set_trigger_mode, 'AUTO', energize=False)
                        _mgetter = getattr(self.scope, 'get_trigger_mode', None)
                        if _mgetter is not None:
                            _mode_rb = _mgetter()
                            if _mode_rb is not None and str(_mode_rb).upper() != 'AUTO':
                                _elog('[配方] 示波器冻结后恢复 AUTO 未生效: 回读 %s' % _mode_rb)
                                report_failure(self, '配方冻结截图后 AUTO 恢复失败',
                                               '触发模式回读为 %s，期望 AUTO' % _mode_rb, phase='cleanup')
                                _restore_error = '触发模式回读为 %s，期望 AUTO' % _mode_rb
                    except Exception as error:
                        report_failure(self, '配方冻结截图后 AUTO 恢复失败', str(error), phase='cleanup')
                        _restore_error = str(error)
                _out = dict(_capture or {'screenshot': _path})
                if _restore_error is not None:
                    self.running = False
                    _out.update(applied=0, cleanup_error=_restore_error)
                if _mode_rb is not None:
                    _out['mode_rb'] = _mode_rb
                return _out
        raise ValueError('未知步骤动作: %s.%s' % (inst, action))

    def _fc_exec_action(self, step):
        """执行动作步骤, 失败自动重试(最多3次), 按需 emit freecombo_data。"""
        inst = step.get('instrument', '')
        action = step.get('action', '')
        params = step.get('params', {}) or {}
        do_record = bool(step.get('record', False))
        label = step.get('label') or ('%s.%s' % (inst, action))
        self._fc_step_no += 1
        self._emit('progress', self._fc_step_no, self._fc_total)
        self._emit('status', '[自由组合] 步骤%d: %s' % (self._fc_step_no, label))
        capture_failed = [False]
        def _attempt():
            clear_failure(self, 'instrument')
            readings = self._fc_dispatch(inst, action, params)
            if isinstance(readings, dict) and (readings.get('screenshot_status') == 'failed'
                                              or readings.get('cleanup_error')):
                capture_failed[0] = True
                return False, readings
            if isinstance(readings, dict) and readings.get('applied') == 0:
                return False, readings
            return True, readings
        ok, readings, _att = self._retry_point(_attempt, '自由组合 %s' % label, max_retries=3)
        cancel = getattr(self, '_cancel_event', None)
        if (callable(getattr(cancel, 'is_set', None)) and cancel.is_set()) or (not self.running and not capture_failed[0]):
            raise _TestStopped('自由组合动作已取消')
        if not ok:
            self._fc_err += 1
            reason = ((readings.get('cleanup_error') or readings.get('screenshot_error'))
                      if capture_failed[0] and isinstance(readings, dict) else None)
            reason = reason or failure_reason(self, 'instrument', str(readings))
            if capture_failed[0]:
                self._emit('status', '截图动作失败，已停止后续步骤: %s' % reason)
            else:
                self._emit('error', '配方动作失败: %s' % label, '步骤%d %s.%s 重试%d次失败: %s；回读=%s' %
                           (self._fc_step_no, inst, action, _att, reason, readings))
        # bind: 执行成功且 readings 为 dict 时, 把 readings[键] 写入 _fc_vars[变量名]
        # (键不存在写 None; record:false 的 action 同样生效)
        _bind = step.get('bind') or {}
        if ok and isinstance(readings, dict) and isinstance(_bind, dict):
            _vars = getattr(self, '_fc_vars', None)
            if isinstance(_vars, dict):
                for _vname, _rkey in _bind.items():
                    _vars[_vname] = readings.get(_rkey)
        if do_record:
            self._fc_seq += 1
            rec = {
                'n': self._fc_seq,
                'step_idx': self._fc_step_no,
                'label': label,
                'instrument': inst,
                'action': action,
                'params': params,
                'readings': readings if ((ok or capture_failed[0]) and isinstance(readings, dict)) else None,
                'valid': bool(ok),
                **record_time_fields(),
            }
            if isinstance(readings, dict) and readings.get('screenshot'):
                rec['screenshot'] = readings.get('screenshot')
            if isinstance(readings, dict):
                for key in ('screenshot_status', 'screenshot_error', 'cleanup_error'):
                    if key in readings:
                        rec[key] = readings[key]
            if not ok:
                rec['error'] = reason
            self._emit('freecombo_data', rec)
        return bool(ok)
