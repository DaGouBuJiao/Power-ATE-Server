"""FreeComboFlow: explicit business boundary extracted from the engine facade."""
import datetime
from src.utils.logger import log as _elog, set_run_id, clear_run_id, get_run_id
from src.core.testing.commands import _TestStopped
from src.core.testing.failures import ReportedFailure, failure_reason
from src.core.testing.test_cases import run_test_case


class FreeComboFlow:
    def get_default_recipe(self, test_type, config=None):
        """返回指定测试类型的官方默认配方步骤列表 (惰性构建)。

        委托纯配方构建库 src.core.test_recipes.build_recipe; 未知类型及 config 缺
        必填项时抛 ValueError, 由调用方 (API 层) 转 400。
        """
        from src.core.test_recipes import build_recipe
        return build_recipe(test_type, config or {})

    def _fc_run_steps(self, steps, depth=0):
        """递归执行步骤序列 (loop/sweep/sampler/delay/wait_until/wait_stable/
        judge/recover_wait/compute/record/action); 相关值取用前先 _fc_resolve 模板。"""
        _resolve = getattr(self, '_fc_resolve', None)

        def _r(x):
            return _resolve(x) if _resolve else x

        def _resolved_step(step, keys):
            """浅拷贝步骤并把指定字段替换为模板解析后的值。"""
            cp = dict(step)
            for _k in keys:
                if _k in cp:
                    cp[_k] = _r(cp[_k])
            return cp

        for step in steps or []:
            if not self.running:
                return
            stype = step.get('type', 'action')
            if stype == 'test_case':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                self._emit('status', '[自由组合] 用例 %s' % (step.get('label') or step.get('case_type')))
                run_test_case(self, step)
            elif stype == 'loop':
                count = max(1, int(step.get('count', 1)))
                children = step.get('steps', [])
                for _i in range(count):
                    if not self.running:
                        return
                    self._emit('status', '[自由组合] 循环 %d/%d' % (_i + 1, count))
                    self._fc_run_steps(children, depth + 1)
            elif stype == 'delay':
                secs = 1.0
                try: secs = float(_r(step.get('seconds', 1)))
                except (TypeError, ValueError): pass
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                self._emit('status', '[自由组合] 延时 %.1fs' % secs)
                self._fc_sleep(secs)
            elif stype == 'wait_until':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                self._fc_wait_until(_resolved_step(step, ('source', 'target', 'tol', 'timeout')))
            elif stype == 'sweep':
                self._fc_run_sweep(step, depth)
            elif stype == 'wait_stable':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                self._fc_wait_stable(_resolved_step(step, ('source', 'tol', 'timeout')))
            elif stype == 'judge':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                self._fc_judge(_resolved_step(step, ('source', 'target', 'tol')))
            elif stype == 'recover_wait':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                recovered = self._fc_recover_wait(_resolved_step(step, ('source', 'target', 'tol', 'timeout')))
                if recovered is False and step.get('required'):
                    self._emit('error', '配方输出恢复失败', failure_reason(self, 'recipe_condition', '恢复条件未达到'))
                    raise ReportedFailure('Required output recovery failed; subsequent actions were cancelled')
            elif stype == 'compute':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                if self._fc_compute(step) is False:
                    raise ReportedFailure('Recipe computation failed')
            elif stype == 'record':
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                if self._fc_record(step) is False:
                    self._emit('error', '配方记录失败', failure_reason(self, 'recipe_record', '记录类型无效'))
                    raise ReportedFailure('Recipe record type is unknown')
            elif stype == 'sampler':
                # 进度由 sampler 内部拍驱动 (每拍 _fc_step_no += 1 + progress)
                self._fc_run_sampler(step)
            else:
                if self._fc_exec_action(_resolved_step(step, ('params',))) is False:
                    raise ReportedFailure('Recipe action failed; subsequent actions were cancelled')

    def _freecombo_test_loop(self, cfg):
        """自由组合测试主循环: 按用户步骤序列执行。"""
        # 本次运行关联 id: 同线程日志自动附加 [run=<id>], 可按 id 回放整轮自由组合测试 (#3)
        _owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'fc-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            _owns_run_id = True
            _elog("[自由组合] 本次运行关联 id: %s" % self._run_id)
        steps = cfg.get('steps', []) or []
        self._fc_seq = 0
        self._fc_step_no = 0
        self._fc_err = 0
        self._fc_vars = {}          # {{var}} 模板变量表 (每轮重置)
        self._fc_type_seq = {}      # record 步骤按 test_type 计数 (每轮重置)
        self._fc_case_seq = 0
        self._fc_shots_dir = 'freecombo'  # freeze_capture 截图目录 (recipe 模式会覆盖为 test_type)
        self._fc_total = max(1, self._fc_count(steps))
        use_pd = self._fc_uses_pd(steps)
        use_temp = self._fc_uses_inst(steps, 'temp') or any(
            (s.get('source') or '').startswith('temp.ch') for s in steps if s.get('type') == 'wait_until')
        self._meas_paused = True
        try:
            if use_pd:
                ok, info = self._ensure_pd_connected()
                if not ok:
                    self._emit('error', 'PD诱骗器连接失败', info)
                    # 不在此处 cleanup: 统一由 finally 执行一次, 避免双 done 事件 (P0-H)
                    self._fc_err = 1
                    return
                try:
                    self.conn_mgr.pause_health_check('KM003C')
                except Exception:
                    pass
            if use_temp:
                # 暂停 SHX 健康检查: 本测试与老化一样自管温度仪串口读取,
                # 避免 CM 重连线程抢 COM 口 (串口互斥)
                try:
                    self.conn_mgr.pause_health_check('SHX')
                except Exception:
                    pass
                try:
                    if not getattr(self.temp_meter, '_connected', False):
                        rok, rinfo = self._aging_connect_meter()
                        self._emit('status', '[自由组合] SH-X %s' % ('已连接' if rok else '未连接: %s' % rinfo))
                except Exception as e:
                    self._emit('status', '[自由组合] SH-X 连接异常: %s' % e)
            self._emit('progress', 0, self._fc_total)
            self._emit('status', '[自由组合] 开始, 共 %d 步' % self._fc_total)
            self._fc_run_steps(steps, 0)
            self._emit('status', '[自由组合] 完成 (错误 %d)' % self._fc_err)
        except Exception as e:
            if not isinstance(e, _TestStopped):
                self._fc_err = max(1, self._fc_err)
            import traceback as _tb
            if not isinstance(e, (ReportedFailure, _TestStopped)):
                self._emit('error', '自由组合测试异常终止', str(e))
            _elog('freecombo loop error: %s\n%s' % (e, _tb.format_exc()))
        finally:
            if use_temp and not getattr(self, '_task_active', False):
                try:
                    self.conn_mgr.resume_health_check('SHX')
                except Exception:
                    pass
            # The owned session counted each explicit error; cleanup failures
            # must not be counted again as a phantom general exception.
            self._test_cleanup(use_pd, 0 if getattr(self, '_task_active', False) is True else self._fc_err)
            if _owns_run_id:
                clear_run_id()

    def _recipe_test_loop(self, test_type, config, steps):
        """配方测试主循环: 按官方默认配方步骤序列执行 (与自由组合共用步骤引擎)。

        steps 为 None 时在循环内用 build_recipe 生成默认配方 (生成放 try 内:
        构建失败走统一错误/cleanup 路径, 不留僵尸 running 状态)。

        变量上下文: config 全量注入 _fc_vars (配方模板可直接引用 {{duration_sec}}
        等 config 键), 并补别名 {{proto}} (fast_charge_protocol, 默认 'pd') 与
        {{use_pd}} (由步骤序列推导, 覆盖 config 同名键, 以实际执行语义为准)。
        """
        # 本次运行关联 id: 同线程日志自动附加 [run=<id>], 可按 id 回放整轮配方测试 (#3)
        _owns_run_id = False
        if get_run_id() is None:
            self._run_id = 'recipe-%s' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
            set_run_id(self._run_id)
            _owns_run_id = True
            _elog("[配方] 本次运行关联 id: %s" % self._run_id)
        self._fc_seq = 0
        self._fc_step_no = 0
        self._fc_err = 0
        self._fc_vars = {}          # {{var}} 模板变量表 (每轮重置)
        self._fc_type_seq = {}      # record 步骤按 test_type 计数 (每轮重置)
        self._fc_case_seq = 0
        self._fc_shots_dir = test_type  # freeze_capture 截图目录 (recipe 模式按测试类型)
        # use_pd/use_temp 提前定义: 配方构建失败时 finally 仍可安全引用
        use_pd = use_temp = False
        try:
            if steps is None:
                from src.core.test_recipes import build_recipe
                steps = build_recipe(test_type, config or {})
            # 配方变量上下文: config 全量注入 + 快充协议别名 ({{proto}}/{{use_pd}})
            self._fc_vars.update(config or {})
            self._fc_vars['proto'] = (config or {}).get('fast_charge_protocol', 'pd')
            self._fc_total = max(1, self._fc_count(steps))
            use_pd = self._fc_uses_pd(steps)
            self._fc_vars['use_pd'] = use_pd
            use_temp = self._fc_uses_inst(steps, 'temp') or any(
                (s.get('source') or '').startswith('temp.ch') for s in steps if s.get('type') == 'wait_until')
            self._meas_paused = True
            if use_pd:
                ok, info = self._ensure_pd_connected()
                if not ok:
                    self._emit('error', 'PD诱骗器连接失败', info)
                    # 不在此处 cleanup: 统一由 finally 执行一次, 避免双 done 事件 (P0-H)
                    self._fc_err = 1
                    return
                try:
                    self.conn_mgr.pause_health_check('KM003C')
                except Exception:
                    pass
            if use_temp:
                # 暂停 SHX 健康检查: 配方测试与老化一样自管温度仪串口读取,
                # 避免 CM 重连线程抢 COM 口 (串口互斥)
                try:
                    self.conn_mgr.pause_health_check('SHX')
                except Exception:
                    pass
                try:
                    if not getattr(self.temp_meter, '_connected', False):
                        rok, rinfo = self._aging_connect_meter()
                        self._emit('status', '[配方] SH-X %s' % ('已连接' if rok else '未连接: %s' % rinfo))
                except Exception as e:
                    self._emit('status', '[配方] SH-X 连接异常: %s' % e)
            self._emit('progress', 0, self._fc_total)
            self._emit('status', '[配方] 开始 %s 测试' % test_type)
            self._fc_run_steps(steps, 0)
            self._emit('status', '[配方] 完成: %d 错误' % self._fc_err)
        except Exception as e:
            if not isinstance(e, _TestStopped):
                self._fc_err = max(1, self._fc_err)
            import traceback as _tb
            if not isinstance(e, (ReportedFailure, _TestStopped)):
                self._emit('error', '配方测试异常终止', str(e))
            _elog('recipe loop error: %s\n%s' % (e, _tb.format_exc()))
        finally:
            if use_temp and not getattr(self, '_task_active', False):
                try:
                    self.conn_mgr.resume_health_check('SHX')
                except Exception:
                    pass
            self._test_cleanup(use_pd, 0 if getattr(self, '_task_active', False) is True else self._fc_err)
            if _owns_run_id:
                clear_run_id()
