from src.utils.record_time import record_time_fields
from src.core.testing.commands import _run_test_measure
"""RecipeLanguage: explicit business boundary extracted from the engine facade."""
import time
import re
import ast
import math
from src.domain.test_types import normalize_test_type, BY_ID
from src.core.testing.records import normalize_record
from src.core.testing.commands import _TestStopped
from src.core.testing.failures import remember_failure, clear_failure, failure_reason
from src.core.testing.preparation import _INSTRUMENTS, required_test_devices


class RecipeLanguage:
    def _fc_uses_pd(self, steps):
        """递归判断步骤序列是否用到 PD 诱骗器。"""
        return self._fc_uses_inst(steps, 'pd')

    def _fc_uses_inst(self, steps, inst):
        """递归判断步骤序列是否用到指定仪器 (含 loop/sweep 嵌套; sampler 需
        temp(读温度)+load(回读负载))。"""
        for s in steps or []:
            if s.get('type') in ('loop', 'sweep'):
                if self._fc_uses_inst(s.get('steps', []), inst):
                    return True
            elif s.get('type') == 'sampler':
                if inst in ('temp', 'load'):
                    return True
            elif s.get('type') == 'test_case':
                slot = _INSTRUMENTS.get(inst)
                if slot and slot in required_test_devices(s.get('case_type'), s.get('config') or {}):
                    return True
            elif s.get('instrument') == inst:
                return True
        return False

    def _fc_count(self, steps):
        """递归统计叶子步骤总数(loop/sweep 按展开次数计入, sampler 计 1 步),
        用于进度。"""
        n = 0
        for s in steps or []:
            if s.get('type') == 'loop':
                n += max(1, int(s.get('count', 1))) * self._fc_count(s.get('steps', []))
            elif s.get('type') == 'sweep':
                n += len(s.get('values') or []) * self._fc_count(s.get('steps', []))
            elif s.get('type') == 'sampler':
                n += 1  # 进度由 sampler 内部拍驱动
            else:
                n += 1
        return n

    def _fc_sleep(self, secs):
        """可中断延时。"""
        _t0 = time.time()
        while self.running and (time.time() - _t0) < secs:
            time.sleep(min(0.2, max(0.02, secs)))

    def _fc_read_source(self, source):
        """读取 wait_until 的测量源当前值。"""
        try:
            if source == 'dmm.voltage':
                return _run_test_measure(self, self.dmm.read_voltage)
            if source in ('load.voltage', 'load.current', 'load.power'):
                v, i, p = _run_test_measure(self, self.load.read_vi)
                return {'load.voltage': v, 'load.current': i, 'load.power': p}.get(source)
            if source in ('ac.voltage', 'ac.current', 'ac.power'):
                v, i, p = _run_test_measure(self, self.ac.measure_vi)
                return {'ac.voltage': v, 'ac.current': i, 'ac.power': p}.get(source)
            if source.startswith('temp.ch'):
                # 温度仪通道源: temp.ch1 ~ temp.ch8; NaN(断偶/短路/通道关)返回 None
                try:
                    idx = int(source.split('.')[-1][2:]) - 1
                except (ValueError, IndexError):
                    return None
                temps = _run_test_measure(self, self.temp_meter.read_temperatures)
                if temps is not None and 0 <= idx < len(temps):
                    v = temps[idx]
                    return None if (isinstance(v, float) and v != v) else v
                return None
            if source == 'pwr.power':
                r = _run_test_measure(self, self.pwr.read_all) or {}
                return r.get('pin', r.get('power'))
        except _TestStopped:
            raise
        except Exception as error:
            remember_failure(self, 'recipe_read', '%s 读取失败: %s' % (source, error))
            return None
        return None

    @staticmethod
    def _rb_close(want, got, tol):
        """示波器设置回读比对: 数值按 2% 相对 + 绝对容差, 非数值按字符串忽略大小写。"""
        if got is None:
            return False
        try:
            want_f, got_f = float(want), float(got)
            return abs(want_f - got_f) <= max(tol, abs(want_f) * 0.02)
        except (TypeError, ValueError):
            return str(want).upper() == str(got).upper()

    @staticmethod
    def _fc_cmp(val, op, target, tol):
        if val is None:
            return False
        try:
            if op == '>=':
                return val >= target
            if op == '<=':
                return val <= target
            if op in ('~=', '=='):
                return abs(val - target) <= tol
        except Exception:
            return False
        return False

    def _fc_wait_until(self, step):
        """等待某测量源满足条件或超时。"""
        source = step.get('source', 'dmm.voltage')
        op = step.get('op', '>=')
        try: target = float(step.get('target', 0))
        except Exception: target = 0.0
        try: tol = float(step.get('tol', 0.5))
        except Exception: tol = 0.5
        try: timeout = float(step.get('timeout', 15))
        except Exception: timeout = 15.0
        self._emit('status', '[自由组合] 等待 %s %s %.3f (±%.3f, 超时%.0fs)' % (source, op, target, tol, timeout))
        _t0 = time.time()
        clear_failure(self, 'recipe_read')
        v = None
        while self.running and (time.time() - _t0) < timeout:
            v = self._fc_read_source(source)
            if v is not None:
                clear_failure(self, 'recipe_read')
            if self._fc_cmp(v, op, target, tol):
                self._emit('status', '[自由组合] 条件满足: %s=%.3f' % (source, v if v is not None else 0))
                return True
            time.sleep(0.3)
        self._emit('status', '[自由组合] 等待超时: %s' % source)
        remember_failure(self, 'recipe_condition', '%s %s %s (容差%s) 等待%.1fs超时，最后读数=%r；%s' %
                         (source, op, target, tol, timeout, v,
                          failure_reason(self, 'recipe_read', '条件未达到')))
        return False

    def _fc_resolve(self, x):
        """递归解析 {{var}} 模板 (str/dict/list):
        - 字符串整串匹配 ^{{name}}$ 且变量存在 → 返回变量原类型值; 未定义 → None。
        - 混合文本 (如 abc{{x}}) → 将 {{name}} 替换为 str(值), 未定义替换为空串。
        - dict/list 递归逐键/逐元素解析; 非字符串原样返回。"""
        _vars = getattr(self, '_fc_vars', None)
        if not isinstance(_vars, dict):
            _vars = {}
        if isinstance(x, dict):
            return {k: self._fc_resolve(v) for k, v in x.items()}
        if isinstance(x, list):
            return [self._fc_resolve(v) for v in x]
        if isinstance(x, str):
            m = re.fullmatch(r'\{\{([\w.]+)\}\}', x)
            if m:
                return _vars.get(m.group(1))
            if '{{' in x:
                def _repl(mm):
                    v = _vars.get(mm.group(1))
                    return '' if v is None else str(v)
                return re.sub(r'\{\{([\w.]+)\}\}', _repl, x)
        return x

    def _fc_set_var(self, name, value):
        """写模板变量 (无 _fc_vars 的上下文静默跳过, 保证旧测试可注入)。"""
        _vars = getattr(self, '_fc_vars', None)
        if isinstance(_vars, dict):
            _vars[name] = value

    @staticmethod
    def _fc_val_eq(a, b):
        """宽松比较 (break_when 用): bool/int/float 归一后相等 (True==1, False==0)。"""
        if a is None or b is None:
            return a is b
        if isinstance(a, bool) or isinstance(b, bool):
            return bool(a) == bool(b)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return float(a) == float(b)
        return a == b

    def _fc_run_sweep(self, step, depth=0):
        """sweep: 单变量逐值/多变量逐行绑定后执行子步骤;
        break_when 条件满足立即终止整个扫描。"""
        vars_ = step.get('vars')
        values = self._fc_resolve(step.get('values') or [])
        if not isinstance(values, list):
            values = []
        children = step.get('steps', []) or []
        bw = step.get('break_when') or {}
        _n = len(values)
        for _i, row in enumerate(values):
            if not self.running:
                return
            if vars_:
                # 多变量: 每行把 vars[i] 绑定为行元素 (空串 → None)
                for _j, _k in enumerate(vars_):
                    _cell = row[_j] if _j < len(row) else None
                    self._fc_set_var(_k, None if _cell == '' else _cell)
                _disp = ', '.join(
                    '%s=%s' % (_k, row[_j] if _j < len(row) else None)
                    for _j, _k in enumerate(vars_[:3]))
                if len(vars_) > 3:
                    _disp += ', ...'  # 元素多时截断显示前 3 个
                self._emit('status', '[自由组合] 扫描 %s (%d/%d)' % (_disp, _i + 1, _n))
            else:
                var = step.get('var', '')
                self._fc_set_var(var, row)
                self._emit('status', '[自由组合] 扫描 %s=%s (%d/%d)' % (var, row, _i + 1, _n))
            self._fc_run_steps(children, depth + 1)
            # break_when: 每轮子步骤执行完后判定, 命中立即终止整个扫描
            _bvar = bw.get('var', '')
            _bval = bw.get('value')
            if _bvar and _bval is not None:
                _cur = self._fc_resolve(_bvar if '{{' in _bvar else '{{%s}}' % _bvar)
                if self._fc_val_eq(_cur, _bval):
                    self._emit('status', '[自由组合] 扫描中断: %s=%s' % (_bvar, _cur))
                    return

    @staticmethod
    def _fc_trend_ok(samples):
        """单调漂移检测: 窗口内相邻差全部同号(且非全0)视为单调漂移, 判不稳。
        相邻差出现两种符号或全 0 才判稳。"""
        signs = set()
        for _a, _b in zip(samples, samples[1:]):
            _d = _b - _a
            if _d > 0:
                signs.add(1)
            elif _d < 0:
                signs.add(-1)
        return len(signs) != 1

    def _fc_wait_stable(self, step):
        """wait_stable: 每 0.3s 采样 source, 维护最近 window 个样本;
        窗口满且 max-min<=tol 判稳 (check_trend 时额外要求无单调漂移)。"""
        source = step.get('source', 'dmm.voltage')
        try:
            window = int(step.get('window', 5))
        except (TypeError, ValueError):
            window = 5
        window = max(2, min(200, window))
        try:
            tol = float(step.get('tol', 0.005))
        except (TypeError, ValueError):
            tol = 0.005
        check_trend = bool(step.get('check_trend', False))
        try:
            timeout = float(step.get('timeout', 60))
        except (TypeError, ValueError):
            timeout = 60.0
        self._emit('status', '[自由组合] 等待稳定 %s (窗口%d, 容差%.4f, 超时%.0fs)'
                   % (source, window, tol, timeout))
        samples = []
        _t0 = time.time()
        clear_failure(self, 'recipe_read')
        while self.running and (time.time() - _t0) < timeout:
            v = self._fc_read_source(source)
            if v is not None:
                clear_failure(self, 'recipe_read')
                samples.append(v)
                if len(samples) > window:
                    samples.pop(0)
                if len(samples) >= window:
                    _mx, _mn = max(samples), min(samples)
                    if (_mx - _mn) <= tol and (not check_trend or self._fc_trend_ok(samples)):
                        self._emit('status', '[自由组合] 判稳成功: %s (波动%.4f<=%.4f, 耗时%.2fs)'
                                   % (source, _mx - _mn, tol, time.time() - _t0))
                        return True
            time.sleep(0.3)
        self._emit('status', '[自由组合] 判稳超时: %s (耗时%.2fs)' % (source, time.time() - _t0))
        remember_failure(self, 'recipe_condition', '%s 判稳%.1fs超时，窗口%d/容差%s，最后样本=%r；%s' %
                         (source, timeout, window, tol, samples,
                          failure_reason(self, 'recipe_read', '窗口未达到稳定条件')))
        return False

    def _fc_judge(self, step):
        """judge: 读 source 一次, 用 _fc_cmp 判定, 结果写 judge_ok/judge_value。"""
        source = step.get('source', 'dmm.voltage')
        op = step.get('op', '>=')
        try:
            target = float(step.get('target', 0))
        except (TypeError, ValueError):
            target = 0.0
        try:
            tol = float(step.get('tol', 0.01))
        except (TypeError, ValueError):
            tol = 0.01
        label = step.get('label') or source
        v = self._fc_read_source(source)
        ok = self._fc_cmp(v, op, target, tol)
        self._fc_set_var('judge_ok', 1 if ok else 0)
        self._fc_set_var('judge_value', v if isinstance(v, (int, float)) else None)
        self._emit('status', '[自由组合] 判定 %s: %s (%s=%s %s %s)'
                   % (label, '通过' if ok else '未通过', source, v, op, target))
        return ok

    def _fc_recover_wait(self, step):
        """recover_wait: 同 _fc_wait_until 轮询; 结果写 recover_ok/recover_elapsed。"""
        source = step.get('source', 'dmm.voltage')
        op = step.get('op', '>=')
        try:
            target = float(step.get('target', 0))
        except (TypeError, ValueError):
            target = 0.0
        try:
            tol = float(step.get('tol', 0.5))
        except (TypeError, ValueError):
            tol = 0.5
        try:
            timeout = float(step.get('timeout', 30))
        except (TypeError, ValueError):
            timeout = 30.0
        label = step.get('label') or source
        self._emit('status', '[自由组合] 等待恢复 %s: %s %s %.3f (±%.3f, 超时%.0fs)'
                   % (label, source, op, target, tol, timeout))
        _t0 = time.monotonic()
        self._fc_set_var('recover_ok', 0)
        self._fc_set_var('recover_elapsed', None)
        clear_failure(self, 'recipe_read')
        v = None
        while self.running and (time.monotonic() - _t0) < timeout:
            v = self._fc_read_source(source)
            cancel = getattr(self, '_cancel_event', None)
            if not self.running or (callable(getattr(cancel, 'is_set', None)) and cancel.is_set()):
                raise _TestStopped('恢复等待已取消: %s' % label)
            valid = not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
            if valid:
                clear_failure(self, 'recipe_read')
            elif v is not None or not failure_reason(self, 'recipe_read', ''):
                remember_failure(self, 'recipe_read', '%s 未返回有效有限数值: %r' % (source, v))
            if valid and self._fc_cmp(v, op, target, tol):
                _el = time.monotonic() - _t0
                self._fc_set_var('recover_ok', 1)
                self._fc_set_var('recover_elapsed', _el)
                self._emit('status', '[自由组合] 恢复成功 %s: %s=%.3f (耗时%.2fs)'
                           % (label, source, v, _el))
                return True
            time.sleep(0.3)
        if not self.running:
            raise _TestStopped('恢复等待已取消: %s' % label)
        self._fc_set_var('recover_ok', 0)
        self._fc_set_var('recover_elapsed', None)
        self._emit('status', '[自由组合] 恢复超时 %s: %s (耗时%.2fs)' % (label, source, time.monotonic() - _t0))
        remember_failure(self, 'recipe_condition', '%s: %s %s %s (容差%s) 恢复%.1fs超时，最后读数=%r；%s' %
                         (label, source, op, target, tol, timeout, v,
                          failure_reason(self, 'recipe_read', '恢复条件未达到')))
        return False

    def _fc_eval_ast(self, node):
        """compute 白名单 AST 求值: 仅 Expression/Num/BinOp(+-*/**)/UnaryOp(+-)/Name。
        Name 从 _fc_vars 取值, 未定义抛 ValueError; 禁止 eval()。"""
        if isinstance(node, ast.Expression):
            return self._fc_eval_ast(node.body)
        def number(value):
            if type(value) not in (int, float) or abs(value) > 1e100 or not math.isfinite(value):
                raise ValueError('Expression must contain bounded finite numbers')
            return value
        if isinstance(node, ast.Num):
            return number(node.n)
        if isinstance(node, ast.BinOp):
            _a = self._fc_eval_ast(node.left)
            _b = self._fc_eval_ast(node.right)
            if isinstance(node.op, ast.Add):
                return number(_a + _b)
            if isinstance(node.op, ast.Sub):
                return number(_a - _b)
            if isinstance(node.op, ast.Mult):
                return number(_a * _b)
            if isinstance(node.op, ast.Div):
                return number(_a / _b)
            if isinstance(node.op, ast.Pow):
                if not isinstance(_b, (int, float)) or abs(_b) > 128:
                    raise ValueError('Exponent is outside the bounded expression range')
                if abs(_a) > 1e12:
                    raise ValueError('Power base is outside the bounded expression range')
                value = _a ** _b
                if not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > 1e100:
                    raise ValueError('Expression result is outside the finite numeric range')
                return value
            raise ValueError('不支持的二元操作符')
        if isinstance(node, ast.UnaryOp):
            _v = self._fc_eval_ast(node.operand)
            if isinstance(node.op, ast.USub):
                return number(-_v)
            if isinstance(node.op, ast.UAdd):
                return number(+_v)
            raise ValueError('不支持的一元操作符')
        if isinstance(node, ast.Name):
            _vars = getattr(self, '_fc_vars', None) or {}
            if node.id not in _vars:
                raise ValueError('变量未定义: %s' % node.id)
            return number(_vars[node.id])
        raise ValueError('不支持的表达式节点: %s' % type(node).__name__)

    def _fc_compute(self, step):
        """Evaluate bounded numeric AST; callers terminate on an explicit failure."""
        var = step.get('var', '')
        expr = step.get('expr', '')
        try:
            if not isinstance(expr, str) or len(expr) > 2048:
                raise ValueError('Expression exceeds the bounded input length')
            tree = ast.parse(expr, mode='eval')
            if sum(1 for _ in ast.walk(tree)) > 128:
                raise ValueError('Expression exceeds the bounded node count')
            val = self._fc_eval_ast(tree.body)
        except Exception as e:
            self._fc_err += 1
            self._emit('error', '配方计算失败', '%s = %s: %s' % (var, expr, e))
            self._emit('status', '[自由组合] 计算失败: %s' % e)
            return False
        self._fc_set_var(var, val)
        self._emit('status', '[自由组合] 计算 %s = %s' % (var, val))
        return True

    def _fc_record(self, step):
        """Resolve a record and emit its canonical domain event.
        (sampler 每拍以同款 step 结构调用本方法, n/timestamp 自动补)"""
        test_type = step.get('test_type', '')
        try:
            canonical = normalize_test_type(test_type)
        except ValueError as error:
            remember_failure(self, 'recipe_record', '记录类型 %r 无效: %s' % (test_type, error))
            return False
        fields = step.get('fields', {}) or {}
        rec = {}
        for _k, _v in fields.items():
            rec[_k] = self._fc_resolve(_v)
        if rec.get('n') is None:
            self._fc_type_seq[canonical] = self._fc_type_seq.get(canonical, 0) + 1
            rec['n'] = self._fc_type_seq[canonical]
        elif type(rec['n']) in (int, float) and math.isfinite(rec['n']) and rec['n'] >= 1 and int(rec['n']) == rec['n']:
            self._fc_type_seq[canonical] = max(self._fc_type_seq.get(canonical, 0), int(rec['n']))
        if not rec.get('timestamp'):
            rec.update(record_time_fields(full=True))
        rec = normalize_record(canonical, rec)
        self._emit(BY_ID[canonical].event, rec)
        self._emit('status', '[自由组合] 记录 %s #%s' % (test_type, rec['n']))
        return True

    def _fc_run_sampler(self, step):
        """sampler: 定时采样单元 (老化测试用) — 每 interval_s 一拍, 直到
        duration_s 耗尽或 running=False。每拍构造采样上下文变量
        (elapsed/temp.ch1~8/load_v/load_i) 合并进 _fc_vars, fields 模板经
        _fc_resolve 解析后按 _fc_record 同款机制追加记录; 结束后恢复
        _fc_vars 原值 (局部快照), 避免污染后续步骤。"""
        test_type = step.get('test_type', '')
        fields = step.get('fields', {}) or {}
        try:
            interval = float(step.get('interval_s', 1.0))
            duration = float(step.get('duration_s', 60.0))
        except (TypeError, ValueError) as error:
            raise ValueError('配方采样 interval_s/duration_s 参数无效: %s' % error) from error
        interval = max(interval, 1e-3)
        duration = max(duration, 1e-3)
        _vars = getattr(self, '_fc_vars', None)
        _saved = dict(_vars) if isinstance(_vars, dict) else {}
        _t0 = time.time()
        try:
            while self.running:
                _el = time.time() - _t0
                if _el >= duration:
                    break
                if isinstance(_vars, dict):
                    _vars['elapsed'] = round(_el, 2)
                    # 温度通道: 通道缺/NaN(断偶/短路/通道关) → None
                    try:
                        temps = _run_test_measure(self, self.temp_meter.read_temperatures)
                    except Exception as error:
                        remember_failure(self, 'recipe_read', '配方采样温度读取失败: %s' % error)
                        temps = None
                    if not isinstance(temps, (list, tuple)):
                        temps = []
                    for _i in range(8):
                        _v = temps[_i] if _i < len(temps) else None
                        _vars['temp.ch%d' % (_i + 1)] = (
                            None if (isinstance(_v, float) and _v != _v) else _v)
                    # 负载回读: 失败 → None
                    try:
                        _lv, _li, _lp = _run_test_measure(self, self.load.read_vi)
                    except Exception as error:
                        remember_failure(self, 'recipe_read', '配方采样负载读取失败: %s' % error)
                        _lv = _li = None
                    _vars['load_v'] = _lv
                    _vars['load_i'] = _li
                    _vars['temps'] = [
                        _vars['temp.ch%d' % (i + 1)] for i in range(8)]
                    _vars['vout'] = _lv
                    _vars['iout'] = _li
                self._fc_step_no += 1
                self._emit('progress', self._fc_step_no, self._fc_total)
                self._emit('status', '[自由组合] 采样 %.1f/%.1fs' % (_el, duration))
                if test_type:
                    # 走 _fc_record 同款机制 (fields 模板解析 + n/timestamp 自动补)
                    if self._fc_record({'type': 'record', 'test_type': test_type, 'fields': fields}) is False:
                        raise ValueError(failure_reason(self, 'recipe_record', '配方采样记录类型无效'))
                self._fc_sleep(interval)
        finally:
            if isinstance(_vars, dict):
                _vars.clear()
                _vars.update(_saved)
