from src.utils.record_time import record_time_fields
from src.core.testing.commands import _run_test_measure
"""MeasurementServices: explicit business boundary extracted from the engine facade."""
import time, threading
import math
from src.utils.logger import log as _elog
from src.core.testing.commands import _run_test_command
from src.core.testing.artifacts import _perf
from src.core.testing.commands import _TestStopped
from src.core.testing.failures import remember_failure, clear_failure, measurement_reasons, report_failure
from src.core.testing.efficiency_acquisition import EfficiencyAcquisitionServices


class MeasurementServices(EfficiencyAcquisitionServices):
    def _read_with_retry(self, func, name, retries=2, delay=0.5):
        """带重试的仪器读取, 返回 (value, error_msg)"""
        for attempt in range(retries + 1):
            try:
                val = func()
                if val is not None:
                    clear_failure(self, 'measurement:' + name)
                    return val, None
                # 读数为 None, 可能是通信超时
                if attempt < retries:
                    time.sleep(delay)
                    continue
                reason = "%s: 读取返回空值 (重试%d次)" % (name, retries)
                remember_failure(self, 'measurement:' + name, reason)
                return None, reason
            except _TestStopped:
                raise
            except Exception as e:
                if attempt < retries:
                    time.sleep(delay)
                    continue
                reason = "%s: %s (重试%d次)" % (name, str(e), retries)
                remember_failure(self, 'measurement:' + name, reason)
                return None, reason

    def _retry_point(self, attempt_fn, label, max_retries=3, recover_fn=None):
        """通用失败点重试器 (供纹波/OCP 等测试点复用, 沿用 efficiency 重试思路)。

        参数:
            attempt_fn(): 无参可调用, 返回 (ok: bool, result)。ok=False 或抛异常均视为本次失败。
            label:       日志用的点描述(如 '纹波 PD9V 2.0A')。
            max_retries: 最大尝试次数(含首次), 默认3。
            recover_fn(): 可选, 每次失败后(若仍有机会)调用以尝试恢复(如重连PD/重新协商)。

        返回 (ok, result_or_lasterr, attempts_used)。成功时 result 用于替换失败数据。
        重试过程与结果写入日志与状态事件; 本函数不抛异常, 不影响整体测试流程。
        """
        last = None
        for attempt in range(1, max(1, int(max_retries)) + 1):
            try:
                ok, res = attempt_fn()
                if ok:
                    if attempt > 1:
                        _elog("[重试] %s 第%d次成功" % (label, attempt))
                        self._emit('status', "[重试] %s 第%d次重试成功, 用新数据替换" % (label, attempt))
                    return True, res, attempt
                last = res
            except Exception as e:
                last = str(e)
            _elog("[重试] %s 第%d/%d次失败: %s" % (label, attempt, max_retries, last))
            # 修复166续77 (#5 外层补环): 测试已停止则放弃剩余重试/恢复动作 (实机实测
            # stop 后本重试器仍会走满 recover+3 轮协商); 返回形态与正常耗尽一致。
            # getattr 兜底: 旧 fake-self 测试桩无 running 属性时视为运行中。
            if not getattr(self, 'running', True):
                _elog("[重试] %s 测试已停止, 放弃剩余重试 (%d/%d)" % (label, attempt, max_retries))
                return False, last, attempt
            if attempt < max_retries:
                self._emit('status', "[重试] %s 第%d次失败, 恢复后重试(%d/%d)..." % (
                    label, attempt, attempt + 1, max_retries))
                if recover_fn:
                    try:
                        recover_fn()
                    except Exception as _re:
                        _elog("[重试] %s 恢复异常: %s" % (label, _re))
            else:
                self._emit('status', "[重试] %s 重试%d次仍失败" % (label, max_retries))
                _elog("[重试] %s 最终失败(%d次): %s" % (label, max_retries, last))
        return False, last, max_retries

    def start_measurement(self, callback=None):
        """启动后台1s轮询测量线程"""
        self._meas_callback = callback
        self._meas_running = True
        if self._meas_thread and self._meas_thread.is_alive():
            return  # 已在运行
        self._meas_thread = threading.Thread(target=self._meas_loop, daemon=True)
        self._meas_thread.start()

    def stop_measurement(self):
        """停止后台测量线程"""
        self._meas_running = False
        if self._meas_thread:
            self._meas_thread.join(timeout=3)
            if not self._meas_thread.is_alive():
                self._meas_thread = None

    def _meas_loop(self):
        """后台测量循环: 每0.5秒采集一次(快速模式)"""
        consec_fail = 0
        while self._meas_running:
            if self._meas_paused:
                time.sleep(0.2)
                continue
            t0 = time.time()
            try:
                epoch = getattr(self, '_measurement_epoch', 0)
                data = self._do_measurement()
                cycle = getattr(self, '_measurement_cycle_lock', None)
                if cycle is None:
                    cycle = self._measurement_cycle_lock = threading.RLock()
                with cycle:
                    if self._meas_paused or epoch != getattr(self, '_measurement_epoch', 0):
                        continue  # Owned acquisition invalidates any older delayed poll.
                    consec_fail = 0
                    with self._meas_lock:
                        self._latest_meas = data
                    if self._meas_callback and data:
                        self._meas_callback(data)
            except Exception as e:
                # 修复166续38: 原 except:pass 静默吞异常, 测量循环故障时日志零痕迹。
                # 日志全量落盘; status 广播限流沿用老化循环先例(前3次+每20次), 避免刷屏
                consec_fail += 1
                _elog("[meas] 读数失败(连续%d): %s" % (consec_fail, e))
                if consec_fail <= 3 or consec_fail % 20 == 0:
                    self._emit('status', '[meas] 读数失败(连续%d): %s' % (consec_fail, e))
            elapsed = time.time() - t0
            sleep_time = max(self._meas_interval - elapsed, 0.05)  # 动态周期(极速模式测试期间调快)
            time.sleep(sleep_time)

    def _track_meas_result(self, dev_name, dev_obj, success):
        """跟踪每台设备的测量成功/失败，委托 ConnectionManager 处理断连感知与重连。
        异常不向上传播，保证测量循环稳定。
        """
        try:
            cm_name = self._cm_name_map.get(dev_name, dev_name)
            self.conn_mgr.track_meas_result(cm_name, success)
        except Exception:
            pass  # 断连感知本身不能崩溃测量循环

    def _read_power_meter(self):
        """读取功率计: pin + (可选) THD/PF, 返回 (pin, thd, pf)
        优先 FETCh? 带参批量 (手册 5-15, 一次 USB 往返 7 字段, 实测 0.22s vs 逐项 1.50s,
        6.8x 提速; 字段顺序跟随参数, 无裸 FETC? 25 字段错位问题), 失败回退逐项 read_power()。
        Pin 合理性校验: 非空载但 Pin<1W 时重试(最多3次)。
        """
        if not self._cm_is_connected('功率计'):
            remember_failure(self, 'measurement:功率计', '功率计未连接')
            return None, None, None

        def _is_no_load():
            """通过电子负载电流判断是否空载 (iout <= 0.1A 视为空载)"""
            try:
                if self._cm_is_connected('电子负载'):
                    _, iout_chk, _ = _run_test_measure(self, self.load.read_vi)
                    if iout_chk is not None and iout_chk > 0.1:
                        return False
            except Exception:
                pass
            return True

        # ---- 批量读取 (FETCh? 带参数), 失败回退逐项 ----
        max_pin_retries = 3
        pin = None
        fetch = None
        # 修复87: fast 模式 (_skip_thd_pf=True) 跳过 THD 字段查询 — 9V 等轻载高 THD
        # 点 (输入电流 ~0.015A, THD>300%) 的 THDI 积分慢 (实测 >4s 超时 → 整批失败
        # → 降级重试), 曾让 9V 组首点 pin=0 持续 6s; 无 THD 的 7 字段批量实测 0.22s
        for attempt in range(max_pin_retries):
            fetch = None
            try:
                # 修复84: 批量带 THD (FETC? V,I,W,PF,VA,VAR,FREQ,THDI),
                # PF/THD 并入同一次 USB 往返, 消除单独 read_thd/read_pf 的 2 次额外往返
                fetch = _run_test_measure(self, self.pwr.read_all_fetch, with_thd=not getattr(self, '_skip_thd_pf', False))
            except Exception:
                fetch = None
            if fetch is None:
                # THD 积分未完成(-1)等导致整批失败时, 降级为无 THD 批量拿 pin
                try:
                    fetch = _run_test_measure(self, self.pwr.read_all_fetch)
                except Exception:
                    fetch = None
            if fetch is not None:
                pin = fetch.get('pin')
            if pin is None:
                pin, _ = self._read_with_retry(self.pwr.read_power, "功率计", retries=1, delay=0.3)
            if pin is not None and pin > 1.0:
                break
            # Pin 异常低, 检查是否非空载 (极速模式跳过串口负载读取, 换速度)
            if pin is not None and pin < 1.0 and not getattr(self, '_skip_no_load_chk', False) and not _is_no_load():
                if attempt < max_pin_retries - 1:
                    time.sleep(0.3)
                    continue
            break
        if fetch is not None and getattr(self, 'running', False):
            frequency = fetch.get('freq')
            if (not isinstance(frequency, bool) and isinstance(frequency, (int, float))
                    and math.isfinite(frequency)):
                # Preserve the existing batch's actual frequency for run audits;
                # this adds no instrument request or change to the public tuple.
                _elog('[功率计批量回读] task=%s FREQ=%gHz Pin=%rW' % (
                    getattr(self, '_run_id', ''), frequency, pin))
        self._track_meas_result('功率计', self.pwr, pin is not None)
        if pin is not None:
            clear_failure(self, 'measurement:功率计')
        thd_val, pf_val = None, None
        # 极速模式跳过 THD/PF (精度预算内); 普通模式优先取批量结果 (0 额外 USB 往返)
        if self._thd_pf_flag and not getattr(self, '_skip_thd_pf', False) and pin is not None and pin > 1.0:
            # 空载保护: 输入功率 < 1W 时 THD/PF 无意义 (电流接近零, THD 会爆增)
            if fetch is not None:
                thd_val, pf_val = fetch.get('thd'), fetch.get('pf')
            if thd_val is None:
                thd_val, _ = self._read_with_retry(self.pwr.read_thd, "THD", retries=1)
            if pf_val is None:
                pf_val, _ = self._read_with_retry(self.pwr.read_pf, "PF", retries=1)
        return pin, thd_val, pf_val

    def _read_dmm(self):
        """读取万用表: vout"""
        if not self._cm_is_connected('万用表'):
            remember_failure(self, 'measurement:万用表', '万用表未连接')
            return None
        vout, _ = self._read_with_retry(self.dmm.read_voltage, "万用表", retries=1, delay=0.3)
        self._track_meas_result('万用表', self.dmm, vout is not None)
        return vout

    def _read_load(self):
        """读取电子负载电流 (Vout 恒从 SDM3065X 万用表取值, 修复82 回退修复77)"""
        if not self._cm_is_connected('电子负载'):
            remember_failure(self, 'measurement:电子负载', '电子负载未连接')
            return None
        try:
            v, i, _ = _run_test_measure(self, self.load.read_vi)
        except _TestStopped:
            raise
        except Exception as error:
            remember_failure(self, 'measurement:电子负载', '电子负载 read_vi 失败: %s' % error)
            self._track_meas_result('电子负载', self.load, False)
            return None
        if i is None:
            remember_failure(self, 'measurement:电子负载', '电子负载 read_vi 返回空电流')
        else:
            clear_failure(self, 'measurement:电子负载')
        self._track_meas_result('电子负载', self.load, i is not None)
        return i

    def _do_measurement(self):
        lock = getattr(self, '_measurement_cycle_lock', None)
        if lock is None:
            lock = self._measurement_cycle_lock = threading.RLock()
        with lock:
            return MeasurementServices._do_measurement_unlocked(self)

    def _do_measurement_unlocked(self):
        """执行一次测量, 返回 dict 或 None (优化6: 并行读取各仪器)"""

        # 检查积分模式标志
        use_integ = self._integ_flag
        # 这些原因仅属于当前批次；直接批量取值或跳过可选读数也不能沿用上一点。
        for operation in ('积分启动', 'THD', 'PF'):
            clear_failure(self, 'measurement:' + operation)
        if use_integ:
            try:
                _run_test_command(self, self.pwr.set_integration, True)
                clear_failure(self, 'measurement:积分启动')
                time.sleep(0.3)
            except Exception as error:
                remember_failure(self, 'measurement:积分启动', '功率计积分启动失败: %s' % error)

        # 并行读取万用表/电子负载/功率计 (各仪器有自己的 Lock, 不会互相阻塞)
        # 使用持久化线程池 self._executor，避免每次测量创建/销毁线程
        # 非测试运行时跳过功率计: 其 8 字段逐项查询在 USB 全局锁 (修复11) 下
        # 实测 4-6s, 长时间占用总线会拖慢 AC 等控制按钮; 面板 pwr 数据由
        # bp_control 面板缓存线程低频 (20s) 刷新补齐。测试运行中保持读取
        # (测试数据采集路径, 语义不变)。
        futures = {}
        try:
            futures[self._executor.submit(self._read_load)] = 'load'
            if self.running:
                futures[self._executor.submit(self._read_power_meter)] = 'pwr'
            # 修复87: vout 降频采样 — SDM3065X READ? 单次 ~0.52s (NPLC 积分) 是后台
            # 测量周期最大头 (实测三仪器并行周期 0.73s, 达标感知延迟 ~1.2s)。稳态下
            # vout 变化 <0.05%, 每 2 个测量周期读一次万用表, 后台周期回到功率计
            # fetch (~0.22s) 主导的 ~0.25s; iout 跳变 (负载切换过渡) 后下一周期强制
            # 刷新 vout, 过渡期 vout 及时更新 (接受门禁 dup>=2 兜底, 精度无损)。
            _dmm_force = getattr(self, '_dmm_force_next', False)
            self._dmm_force_next = False
            if _dmm_force or getattr(self, '_dmm_skip', 0) <= 0:
                futures[self._executor.submit(self._read_dmm)] = 'dmm'
                self._dmm_skip = 1  # 下周期跳过, 再下周期读 (每 2 周期一次)
            else:
                self._dmm_skip -= 1
            results = {}
            for future in futures:
                key = futures[future]
                try:
                    results[key] = future.result(timeout=5)
                    clear_failure(self, 'measurement:' + key)
                except Exception as error:
                    remember_failure(self, 'measurement:' + key, '%s 后台读取失败: %s' % (key, error))
                    results[key] = None
        finally:
            # A Future timeout does not stop native I/O. Keep cycle ownership until
            # every submitted read has really finished (or was cancelled before it
            # started); new point acquisition must never overlap these old workers.
            for future in futures:
                if not future.done():
                    future.cancel()
                    while not future.done():
                        time.sleep(0.05)

            if use_integ:
                try: _run_test_command(self, self.pwr.set_integration, False, energize=False)
                except Exception as error:
                    report_failure(self, '功率计积分停止失败', str(error), phase='cleanup')
                self._integ_flag = False  # 清除标志

        pwr_result = results.get('pwr') or (None, None, None)
        pin, thd_val, pf_val = pwr_result
        iout = results.get('load')
        vout = results.get('dmm')
        # 修复87: 本轮未读万用表 → 复用缓存; iout 跳变 → 下周期强制刷新 vout
        if vout is not None:
            self._last_vout = vout
        else:
            vout = getattr(self, '_last_vout', None)
        if (iout is not None and getattr(self, '_last_iout', None) is not None
                and abs(iout - getattr(self, '_last_iout')) > 0.05):
            self._dmm_force_next = True
        self._last_iout = iout


        if vout is None or iout is None:
            return None  # 本轮测量失败
        if pin is None and self.running:
            return None  # 测试运行中功率计缺失视为失败; 非测试时由面板缓存补齐

        pout = vout * iout
        # 效率异常上限保护: Pin 极小时效率可达数千%, 标记为0
        eff = (pout / pin * 100) if (pin and pin > 0) else 0
        if eff > 100:
            eff = 0
        result = {'pin': pin, 'vout': vout, 'iout': iout, 'pout': pout, 'eff': eff}
        if self._thd_pf_flag:
            result['thd'] = thd_val
            result['pf'] = pf_val
        result.update(record_time_fields())
        # 修复87: 缓存版本号 — 每次后台测量自增, 供稳定检测区分"同一缓存重复 poll"
        # 与"功率计独立两次测量相同" (跨版本静止判定, 排除 poll 周期 < 缓存周期的
        # 假静止; 中间平台 max 0.45s = 2 个版本, 3 版本相同(0.5s)即真稳态)
        self._meas_seq = getattr(self, '_meas_seq', 0) + 1
        result['seq'] = self._meas_seq
        return result

    def get_latest_meas(self):
        """线程安全读取最新测量数据"""
        with self._meas_lock:
            return dict(self._latest_meas) if self._latest_meas else None

    def collect_one_point(self, use_integ, integ_wait_s, use_thd_pf):
        """从共享数据读取一个测试点(不再直接测仪器)"""
        # 设置THD/PF标志
        self._thd_pf_flag = use_thd_pf

        # 设置积分模式标志(后台线程下一轮处理)
        if use_integ:
            return self.acquire_efficiency_point(
                {'use_pm_integ': True, 'pm_integ_s': integ_wait_s,
                 'use_thd_pf': bool(use_thd_pf), 'settle_delay': 0}, target_cur=None)

        data = self.get_latest_meas()
        if data is None or 'pin' not in data:
            return {'error': [measurement_reasons(self, '共享数据不可用(仪器未连接或测量失败)')]}
        if data.get('pin', 0) <= 0:
            return {'error': ['功率计读数异常: Pin=%.3f (<=0)' % data.get('pin', 0)]}
        return data

    def collect_pm_integ(self, integ_s):
        """Legacy entry point using the same complete, cancellable window path."""
        return self.acquire_efficiency_point(
            {'use_pm_integ': True, 'pm_integ_s': integ_s,
             'use_thd_pf': False, 'settle_delay': 0}, target_cur=None)

    def collect_stable_point(self, check_interval, threshold, max_timeout=60,
                             window_size=5, min_aging_time=0, check_pin_pout=True,
                             check_trend=True, settle_delay=0,
                             convergence_threshold=None, pin_pout_std_threshold=0.05,
                             tag='稳定检测', fast_mode=False, target_cur=None,
                             first_in_group=False):
        """
        三阶段稳定检测:
          1) settle_delay: 参数变化后强制等待(让功率计内部积分/数值滤波初步稳定)
          2) 过渡期检测: 一阶差分 > convergence_threshold 时认为仍在过渡, 重置窗口避免污染
          3) 滑动窗口标准差: 稳态判定 (eff_std < threshold + Pin/Pout std + 趋势)
        判定条件 (全部满足才返回):
          1) 已采样 >= window_size 次 (窗口填满, 且未被过渡期重置)
          2) 已运行 >= min_aging_time 秒 (最小老化时间)
          3) 效率窗口标准差 < threshold
          4) Pin 窗口标准差 < pin_pout_std_threshold W (若 check_pin_pout)
          5) Pout 窗口标准差 < pin_pout_std_threshold W (若 check_pin_pout)
          6) 窗口内效率无单调趋势 (若 check_trend): 连续上升或下降次数 <= window_size//2
        Args:
            check_interval: 检测间隔(秒), 最小1
            threshold: 效率稳定阈值(%) — 推荐按精度需求设 0.005~0.05
            max_timeout: 最大等待时间(秒, 从 settle_delay 后开始算)
            window_size: 滑动窗口大小(次), 默认5
            min_aging_time: 最小老化时间(秒), 在此之前只采样不判定
            check_pin_pout: 是否同时检查 Pin/Pout 稳定
            check_trend: 是否检查窗口内单调趋势 (避免还在漂移阶段误判)
            settle_delay: 采样前强制等待(秒), 让功率计内部积分/滤波初步稳定, 不计入 max_timeout
            convergence_threshold: 过渡期一阶差分收敛阈值(%), 默认=threshold*2;
                                   相邻两次效率差>此值认为仍在过渡, 重置窗口
            pin_pout_std_threshold: Pin/Pout 标准差阈值(W), 默认0.05
            tag: 日志前缀
            fast_mode: 极速模式 — 放宽 settle 提前退出 (最小0.15s+2个稳定样本) 与
                       早期接受阈值 (threshold/1.5), 以 <0.2% 精度代价换取单点提速
            target_cur: 目标电流 (A)。非 None 时启用"电流达标门禁": 三个极速接受路径
                       (fast_quiet/fast_stable/early_stable) 额外要求
                       |iout - target_cur| <= max(0.02, target_cur*0.02), 防止电子负载
                       阶梯式爬升 (每级平台 ~0.3s) 中间级被误认为"目标档稳定"而误收
                       (修复87: 实测 14/100 点接受时 iout 仅目标的 5.8%~60.7%, eff 偏差
                       最高 -60%; 普通模式接受均发生在达标后, 无此问题)。
        返回 dict 或 {'error': [...]}
        """
        check_interval = max(check_interval, 0.3)  # 快速模式允许0.3s
        # 优化: 极速模式 poll 0.15s(批量 FETCh 单次往返实测 0.22s, 后台测量
        # _meas_interval=0.2s 刷新缓存, 更密 poll 命中新样本概率更高,
        # duplicate 由去重逻辑跳过), 普通模式 0.35s 减少重复采样
        poll_interval = min(check_interval, 0.15 if fast_mode else 0.35)
        if convergence_threshold is None:
            convergence_threshold = threshold * 2  # 收敛阈值默认为稳定阈值的2倍
        # 优化: 收敛阈值下限0.1%, 避免仪器自然噪声(~0.05%)触发过渡期重置
        convergence_threshold = max(convergence_threshold, 0.1)

        # 修复87: 电流达标门禁 — 目标电流非 None 时, 极速接受路径必须等电子负载
        # 实际电流爬升到达标范围 (|iout-target| <= max(0.02, 2%·target)) 才允许接受,
        # 防止阶梯式爬升 (每级平台 ~0.3s) 的中间级平台 (dup>=2 静默窗口 0.302s 与之
        # 重合) 被误认为目标档稳定。2% 电流偏差对应效率偏差 <0.1% (满载区间效率
        # 曲线斜率 ~2-5%/全量程), 在 0.2% 精度预算内。
        def _iout_ok(sample):
            if target_cur is None:
                return True
            iout = (sample or {}).get('iout')
            if iout is None:
                return False
            return abs(iout - target_cur) <= max(0.02, target_cur * 0.02)

        # 阶段1: 自适应过渡等待 — 边采样边判断, 数据稳定即提前结束
        # 稳定性保护: 最少等待0.8s + 需要3个连续稳定样本才允许提前退出
        _t_settle = time.time()
        _settle_effs = []  # settle期间的采样记录
        _settle_last_id = None
        _SETTLE_MIN_TIME = 0.15 if fast_mode else 0.5  # 最小等待时间(极速: 0.15s)
        _SETTLE_STABLE_COUNT = 2 if fast_mode else 3  # 连续稳定样本数(普通: 3个)
        if settle_delay > 0:
            self._emit('status', '  [%s] 自适应过渡(最大%ds)...' % (tag, settle_delay))
            _settle_end = time.time() + settle_delay
            _consecutive_stable = 0  # 连续稳定计数
            _settle_dup_count = 0  # 连续重复读数计数 (极速模式静止退出用)
            while time.time() < _settle_end:
                if not self.running:
                    return {'error': ['测试已停止']}
                time.sleep(poll_interval)
                _sd = self.get_latest_meas()
                if _sd is None or _sd.get('eff') is None:
                    _consecutive_stable = 0
                    continue
                _sid = (round(_sd.get('pin', 0), 6), round(_sd.get('pout', 0), 6))
                if _sid == _settle_last_id:
                    _settle_dup_count += 1
                    # 读数静止即退出 — 连续 duplicate 意味着功率计读数已跨过
                    # 至少一个后台测量周期仍保持同一值 (实测后台周期 ~0.45s), 读数已
                    # 收敛静止, 无需再等第 2 个非重复样本 (修复77 极速实测 21:00 数据
                    # settle 0.30-0.60s 卡在"等 2 个非重复样本", 静止时纯属浪费)。
                    # 修复83 带给普通模式: 普通模式沿用最小观察时间 _SETTLE_MIN_TIME=0.5s
                    # (fast 保持 0.2s), 静止退出仅省"等第 2 个非重复样本", 不压缩观察
                    # 窗口 — 静止读数=比"连续稳定样本"更强的稳定信号, 精度机制不变;
                    # 检测阶段 transition 判定兜底, 读数若只是瞬态巧合会重置窗口。
                    _elapsed_settle = time.time() - _t_settle
                    _quiet_min = 0.2 if fast_mode else _SETTLE_MIN_TIME
                    if (_settle_effs and _settle_dup_count >= 2
                            and _elapsed_settle >= _quiet_min):
                        _perf.log_sample(_sd['eff'], _sd.get('pin'), _sd.get('pout'),
                                         _sd.get('iout'), _sd.get('vout'), False,
                                         'settle_quiet(t=%.2f,dup=%d)' % (_elapsed_settle, _settle_dup_count))
                        break
                    continue  # 跳过重复
                _settle_last_id = _sid
                _settle_dup_count = 0
                _settle_effs.append(_sd['eff'])
                # 稳定性检查: 连续样本差值 < convergence_threshold
                if len(_settle_effs) >= 2:
                    _delta = abs(_settle_effs[-1] - _settle_effs[-2])
                    if _delta < convergence_threshold:
                        _consecutive_stable += 1
                    else:
                        _consecutive_stable = 0  # 不稳定, 重置计数
                # 提前退出条件: 已过最小等待时间 + 连续稳定样本数达标
                _elapsed_settle = time.time() - _t_settle
                if fast_mode:
                    # 极速: 采 1 个非重复样本即退出 settle (修复85: 原采 2 样本)。
                    # 实测 (100 点极速 eff_perf_20260813_004020) settle 阶段采的样本
                    # 全部是切换前旧值 (负载爬升 ~1.3s 未完成, settle 0.45s 内后台
                    # 缓存仍是上一电流的读数), 第 2 个旧值样本不注入 seed (_seed_n=1
                    # 只取最后 1 个) 纯属浪费 ~0.2s。采 1 样本后 seed 注入旧值, 检测
                    # 阶段首个新值经 transition 判定 (delta>1%) 重置窗口, 行为与采
                    # 2 样本完全一致, 精度不受影响 (门控 0.9s + dup>=2 静止确认不变)。
                    if len(_settle_effs) >= 1 and _elapsed_settle >= _SETTLE_MIN_TIME:
                        break
                elif _consecutive_stable >= _SETTLE_STABLE_COUNT - 1 and _elapsed_settle >= _SETTLE_MIN_TIME:
                    break  # 数据已确认稳定, 提前结束settle
        _perf.log_phase('settle_delay', time.time() - _t_settle)

        eff_window = []
        pin_window = []
        pout_window = []
        _reset_count = 0  # 窗口重置计数器
        _MAX_RESETS = 10  # 最大重置次数, 超过后停止重置直接累积
        # 优化: 将settle期间已采集的稳定样本注入窗口, 避免重复采集
        # 只取最后 N 个样本 (极速模式 settle 只采 1 个, 注入 1 个)
        _seed_n = 1 if fast_mode else 2
        if _settle_effs and len(_settle_effs) >= _seed_n:
            _seed = _settle_effs[-_seed_n:]  # 只取最后 N 个(稳定对)
            eff_window = list(_seed)
        start_ts = time.time()  # max_timeout 从 settle_delay 后开始算
        last_data = None
        _last_eff_std = None  # #6: 超时兜底前的最后 eff_std (宽松收敛校验用)
        _dup_count = 0  # 检测阶段跨版本静止计数 (极速读数静止接受用)
        _quiet_t0 = None  # 修复87: 静止观察起点 (首个跨版本重复的时刻)
        last_eff = eff_window[-1] if eff_window else None  # 用种子窗口最后一个值初始化
        none_count = 0  # 连续无数据计数器
        last_meas_id = _settle_last_id  # 继承settle期间的去重 ID, 避免第一个新样本被误判为重复
        last_seq = None  # 修复87: 上次 poll 的缓存版本号 (跨版本静止判定)

        while True:
            elapsed = time.time() - start_ts
            if elapsed > max_timeout:
                break
            if not self.running:
                return {'error': ['测试已停止']}
            time.sleep(poll_interval)
            if not self.running:
                return {'error': ['测试已停止']}
            data = self.get_latest_meas()
            # 修复87: 最近静止观察时长 (所有 fast 接受路径共用; 无静止起点时为 0)。
            # 必须在 poll 后计算 (poll 前计算会滞后一个 poll, 静止判定偏保守)
            _quiet_elapsed = (time.time() - _quiet_t0) if _quiet_t0 is not None else 0.0
            if data is None or data.get('eff') is None:
                none_count += 1
                _perf.log_sample(None, None, None, None, None, False, 'no_data')
                self._emit('status', '  [%s] 等待数据...(%d)' % (tag, none_count))
                if none_count >= 5:
                    return {'error': [measurement_reasons(self, '连续%d次无数据，仪器可能断连' % none_count)]}
                continue
            # 重复采样去重 — 后台测量线程按 _meas_interval 更新, 若 poll_interval <
            # 测量周期, 连续两次轮询可能读到同一份缓存 (版本号相同), 需跳过
            current_id = (round(data.get('pin', 0), 6), round(data.get('pout', 0), 6))
            current_seq = data.get('seq')
            if last_data is None:
                # 修复87: 首个读到样本即作为接受候选 (切换后读数直接静止、无
                # transition 时, 若只有 dup 分支才更新 last_data 会永远为 None,
                # fast_quiet 永不满足 → 点卡到超时)。候选值仍受 dup>=2 跨版本
                # 静止 + 门控 0.9s + iout 达标 + eff>1 四重检查, 不绕过判定。
                last_data = data
            if current_id == last_meas_id:
                if current_seq == last_seq:
                    # 修复87: 同一缓存版本的重复 poll — 不构成功率计两次独立测量
                    # (poll 0.15s < 后台周期 ~0.25s, 同一缓存的重复读是"后台未更新"
                    # 的假象), 不计入静止计数, 避免假静止 (实测 013132 平台 0.3s
                    # 曾与 dup>=2 窗口重合导致爬升中间级误收)
                    continue
                _dup_count += 1
                last_seq = current_seq
                if _quiet_t0 is None:
                    _quiet_t0 = time.time()  # 静止观察起点 (首个跨版本重复)
                # 极速: 读数静止接受 — 修复87 双保险:
                #   1) 跨版本: 连续 dup 必须是不同缓存版本 (排除 poll 假静止)
                #   2) 静止观察 >=0.5s: 平台统计 max 0.45s, 0.5s 覆盖中间平台;
                #      实测 0.6s 会让稳态噪声 (平台 p50 仅 0.15s) 无法满足导致
                #      全点 30s 超时卡死 (2026-08-13 12:20 实机), 放宽到 0.5s
                # 叠加切换后时间门控 0.9s (覆盖功率计积分初始化滞后) + iout 达标
                # 门禁 (负载电流到位) + eff>1 有效性, 五点齐备才接受。
                # 慢渐变 (组首点 pin 2-4s 级微变) 不满足静止, 由阶段3 的
                # pin/pout 单调趋势拒绝兜底。
                _elapsed_total = time.time() - _t_settle
                if (fast_mode and last_data is not None and _dup_count >= 1
                        and _quiet_elapsed >= 0.5 and _elapsed_total >= 0.7
                        and (last_data.get('eff') or 0) > 1.0):
                    # 修复87: 电流达标门禁 — 静止但 iout 未达目标 (电子负载爬升中间级
                    # 平台), 继续等待, 不误收 (实测中间级 0.3484A/目标 0.5625A 停留
                    # 0.45s 曾 dup=3 被接受, eff 偏差 -38%)
                    if not _iout_ok(last_data):
                        _perf.log_sample(data.get('eff'), data.get('pin'), data.get('pout'),
                                         data.get('iout'), data.get('vout'), False,
                                         'iout_wait(%.3fA,目标%.3fA,dup=%d)' % (
                                             last_data.get('iout') or 0, target_cur or 0, _dup_count))
                        continue
                    _perf.log_sample(data.get('eff'), data.get('pin'), data.get('pout'),
                                     data.get('iout'), data.get('vout'), True,
                                     'fast_quiet(t=%.2f,dup=%d)' % (_elapsed_total, _dup_count))
                    self._emit('status', '  [%s] 极速读数静止 (t=%.2fs, dup=%d), 接受缓存值 (效率=%.3f%%)' %
                               (tag, _elapsed_total, _dup_count, last_data.get('eff')))
                    return last_data
                _perf.log_sample(data.get('eff'), data.get('pin'), data.get('pout'), data.get('iout'), data.get('vout'), False, 'duplicate')
                continue
            last_meas_id = current_id
            last_seq = current_seq  # 修复87: 记录版本号, 供重复判定
            _dup_count = 0
            _quiet_t0 = None  # 新读数出现 → 静止观察重新开始
            last_data = data
            cur_eff = data['eff']
            cur_pin = data.get('pin')
            cur_pout = data.get('pout')

            # 阶段2: 过渡期检测 (一阶差分)
            # 相邻两次效率差 > convergence_threshold → 仍在过渡
            # 稳定性优化: 不硬重置窗口, 而是以当前样本为新窗口起点(渐进式过渡)
            # 保护: 重置超过_MAX_RESETS次后停止重置, 避免无限振荡
            if last_eff is not None and _reset_count < _MAX_RESETS:
                delta = abs(cur_eff - last_eff)
                if delta > convergence_threshold:
                    _reset_count += 1
                    _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), False, 'transition(delta=%.4f)' % delta)
                    _perf.log_window_reset()
                    self._emit('status', '  [%s] 过渡期 (Δ=%.4f%% > %.4f%%), 重新开始窗口(%d/%d), 效率=%.3f%%' %
                               (tag, delta, convergence_threshold, _reset_count, _MAX_RESETS, cur_eff))
                    # 渐进式过渡: 以当前样本为新窗口起点(不丢弃, 避免浪费时间)
                    eff_window = [cur_eff]
                    pin_window = [cur_pin] if cur_pin is not None else []
                    pout_window = [cur_pout] if cur_pout is not None else []
                    last_eff = cur_eff
                    continue
            last_eff = cur_eff

            # 数据有效性过滤: Pin<=0时充电器可能处于保护状态, 不入窗口
            if cur_eff is not None and cur_eff <= 0 and (cur_pin is None or cur_pin <= 0.5):
                _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), False, 'invalid_pin(%.3f)' % (cur_pin or 0))
                continue

            eff_window.append(cur_eff)
            if len(eff_window) > window_size:
                eff_window.pop(0)
            if cur_pin is not None:
                pin_window.append(cur_pin)
                if len(pin_window) > window_size:
                    pin_window.pop(0)
            if cur_pout is not None:
                pout_window.append(cur_pout)
                if len(pout_window) > window_size:
                    pout_window.pop(0)
            # 在最小老化时间之前只采样不判定
            elapsed_now = time.time() - start_ts
            if elapsed_now < min_aging_time:
                _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), False, 'aging')
                self._emit('status', '  [%s] 老化中 %ds/%ds, 采样 %d/%d (效率=%.3f%%)' %
                           (tag, int(elapsed_now), int(min_aging_time), len(eff_window), window_size, cur_eff))
                continue
            # 窗口未填满: 检查是否可以提前接受
            if len(eff_window) < window_size:
                # 修复87: fast 模式删除 fast_stable/early_stable 提前接受 — 2 样本
                # eff 窗口在过渡期会假稳定 (pout/pin 同步爬升, eff 比值近似不变,
                # 实测 n=24 eff 98.02% 被接受而 pin 仅 34.8W 未收敛到 37W, 真实
                # 91.5%)。fast 模式提前接受唯一路径 = fast_quiet 跨版本静止判定
                # (功率计连续 3 次独立测量 (pin,pout) 相同 + 门控 0.7s + iout 达标)。
                # 注: 曾试 2 样本接受 (pin 极差 <= 0.08%·pin, 133729 实测 73/100
                # 超差) — 2 个样本无法区分"爬升慢速段"(0.15%/样本)与稳态, 误收
                # 间歇性爆发 (上一轮 5/100 是爬升快的侥幸), 已删除。
                # 普通模式保留原早期接受 (3 样本 + std<threshold/2.5, 精度机制不变)。
                if not fast_mode and len(eff_window) >= 3:
                    def _std_early(lst):
                        m = sum(lst) / len(lst)
                        return math.sqrt(sum((x - m) ** 2 for x in lst) / (len(lst) - 1))
                    _early_std = _std_early(eff_window)
                    # 数据有效性: 效率必须>0(Pin>0), 防止充电器保护时误接受0%数据
                    _eff_mean = sum(eff_window) / len(eff_window)
                    if _early_std < threshold / 2.5 and _eff_mean > 1.0:
                        _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), True, 'early_stable(n=%d,std=%.4f)' % (len(eff_window), _early_std))
                        self._emit('status', '  [%s] 早期稳定 (n=%d, eff_std=%.4f%% < %.4f%%)' %
                                   (tag, len(eff_window), _early_std, threshold / 3))
                        return data
                _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), True, 'filling(%d/%d)' % (len(eff_window), window_size))
                self._emit('status', '  [%s] 采样 %d/%d (效率=%.3f%%), 等待窗口填满...' %
                           (tag, len(eff_window), window_size, cur_eff))
                continue
            # 阶段3: 计算标准差做稳态判定 (fast 模式窗口 3 满 + 三 std + 门控 + iout 达标)
            # 修复87: 全条件 std 判定含 pin_std/pout_std 检查 — 过渡期 pout/pin 同步
            # 爬升时 eff 窗口 std 会假性偏小 (n=24 铁证), pin/pout 窗口 std < 0.08W
            # 才能证明功率计读数真正收敛; 另加门控 0.9s + iout 达标 (与 fast_quiet 一致)
            def _std(lst):
                if len(lst) < 2:
                    return 0.0
                m = sum(lst) / len(lst)
                return math.sqrt(sum((x - m) ** 2 for x in lst) / (len(lst) - 1))
            eff_std = _std(eff_window)
            _last_eff_std = eff_std  # #6: 记录最后一次窗口 std, 超时分支做宽松校验
            pin_std = _std(pin_window) if pin_window else 0.0
            pout_std = _std(pout_window) if pout_window else 0.0
            # 趋势检测: 窗口内连续上升/下降次数
            trend_ok = True
            trend_desc = ''
            if check_trend and len(eff_window) >= 3:
                # 优化: 当 eff_std 极低(< threshold/3)时, 数据已明确稳定, 跳过趋势检测
                if eff_std < threshold / 3:
                    trend_ok = True
                else:
                    inc = sum(1 for i in range(1, len(eff_window)) if eff_window[i] > eff_window[i-1])
                    dec = sum(1 for i in range(1, len(eff_window)) if eff_window[i] < eff_window[i-1])
                    max_run = max(inc, dec)
                    if fast_mode:
                        # 极速模式: 漂移幅度 < 0.25% 视为无实质漂移, 允许单调趋势 (精度预算 0.2%)
                        _spread = max(eff_window) - min(eff_window)
                        if _spread < 0.25:
                            trend_ok = True
                            trend_desc = ', 漂移%.3f%%<0.25%%' % _spread
                        elif max_run > window_size:
                            trend_ok = False
                            trend_desc = ', 趋势未稳(连续同向%d次)' % max_run
                    elif max_run > window_size // 2:
                        trend_ok = False
                        trend_desc = ', 趋势未稳(连续同向%d次)' % max_run
            self._emit('status', '  [%s] 窗口满 %d 次, eff_std=%.4f%% (阈<%.4f%%), pin_std=%.4fW (阈<%.3fW), pout_std=%.4fW%s' %
                       (tag, window_size, eff_std, threshold, pin_std, pin_pout_std_threshold, pout_std, trend_desc))
            # 判定: 效率std + Pin/Pout std + 趋势 (+ 修复87: fast 模式追加门控、
            # iout 达标与 pin/pout 收敛判定 — 窗口 std 判定对 pin 慢渐变无效
            # (组首点 pin 2-4s 级微变 0.1%/0.3s, eff 比值稳定但 pin 未收敛, 实测
            # 偏差 0.4-0.8%), 追加: pin 窗口单调同向>=2 次 (渐变) 或极差 >0.05W
            # (过渡跳变) 均拒绝。稳态噪声波动 (随机 ±0.01W) 无单调趋势, 不受影响。
            # 注: 此处不用静止观察 (稳态平台 p50 仅 0.15s, 0.5s+ 静止要求会让
            # 全点 30s 超时卡死, 12:20 实机), 渐变由趋势/极差判定覆盖。
            _elapsed_total = time.time() - _t_settle
            _pin_converged = True
            if fast_mode and pin_window:
                _pin_inc = sum(1 for i in range(1, len(pin_window)) if pin_window[i] > pin_window[i - 1])
                _pin_dec = sum(1 for i in range(1, len(pin_window)) if pin_window[i] < pin_window[i - 1])
                _pin_span = max(pin_window) - min(pin_window)
                if _pin_span > 0.05:
                    _pin_converged = False  # 过渡跳变 (大范围变化) 一律拒绝
                elif (not first_in_group) and (_pin_inc >= 2 or _pin_dec >= 2):
                    # 修复88: 单调趋势拒绝仅对升档点 — 升档点 pin 慢渐变 (0.1%/0.3s)
                    # 会持续触发拒绝直到漂移停; 组首点 (0A 起步) 的 pin 热漂移
                    # (0.08%/s, 8s+ 不停) 等待无益 — 实测 9V 首点等 8s 后仍超差
                    # 0.4% (漂移采样时刻差: 极速 8s vs 普通 3.2s)。组首点由门控
                    # 1.0s 保证爬升完成 (pin 建立 ~0.8s), 之后接受漂移早期值,
                    # 与普通模式 (3.2s) 漂移差仅 ~0.1%, 达标且更快 (8s → ~2s)。
                    _pin_converged = False
            if (eff_std < threshold and (not check_pin_pout or (pin_std < pin_pout_std_threshold and pout_std < pin_pout_std_threshold)) and trend_ok
                    and (not fast_mode or (_elapsed_total >= (1.0 if first_in_group else 0.7) and _iout_ok(data) and _pin_converged))):
                _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), True, 'stable(eff_std=%.4f)' % eff_std)
                self._emit('status', '  [%s] 已稳定 (eff_std=%.4f%% < %.4f%%), 返回数据' %
                           (tag, eff_std, threshold))
                return data
            else:
                reason = 'not_stable(eff_std=%.4f' % eff_std
                if not trend_ok: reason += ',trend'
                reason += ')'
                _perf.log_sample(cur_eff, cur_pin, cur_pout, data.get('iout'), data.get('vout'), True, reason)
        # 超时, 返回最后一次数据 (#6: 超时数据必须与正常收敛可区分)
        self._emit('status', '  [%s] 达到最大等待%ds, 使用最后数据' % (tag, max_timeout))
        if last_data:
            # 修复87: 超时兜底同样过电流达标门禁 — 电流未达目标视为点失败 (进入重试),
            # 不把爬升中途数据当稳态上报 (爬升中途 eff 偏差可达 -60%)
            if target_cur is not None and not _iout_ok(last_data):
                return {'error': ['稳定检测超时且电流未达目标 (iout=%.3fA, 目标=%.3fA)'
                                  % (last_data.get('iout') or 0, target_cur)]}
            # #6 宽松收敛校验: 最后一次窗口 eff_std 仍 > 2×阈值 → 慢漂移未收敛,
            # 视为点失败进重试 (阈值取 2× 宽口径, 避免正常噪声点误杀; 待 DUT 实机标定)
            if _last_eff_std is not None and _last_eff_std > threshold * 2:
                return {'error': ['稳定检测超时且效率仍在漂移 (eff_std=%.4f%% > 2×阈%.4f%%)'
                                  % (_last_eff_std, threshold)]}
            # 兜底数据附超时标记 (浅拷防污染测量缓存 dict), 调用方据此告警
            _td = dict(last_data)
            _td['timeout'] = True
            _td['stable'] = False
            return _td
        return {'error': [measurement_reasons(self, '稳定检测超时且无数据')]}
