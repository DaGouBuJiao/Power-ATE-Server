# -*- coding: utf-8 -*-
"""官方配方库: OCP / 短路保护 / 恒功率扫描 三配方构建器 (纯函数, 无硬件依赖)。

配方输出为自由组合步骤序列 (与 ``bp_test._fc_validate_steps`` / ``test_engine._fc_run_steps``
契约一致), 由自由组合引擎执行。本模块只定义纯函数, 不 import 包内其它子模块;
``src/core/test_recipes/__init__.py`` 包骨架由并行任务创建且为延迟 import,
本模块可直接被独立 import, 不依赖包骨架存在。

镜像对象 (test_engine.py): ``_ocp_test_loop`` / ``_short_test_loop`` / ``_cpscan_test_loop``;
参数解析对齐 ``bp_test.api_run_ocp`` / ``api_run_short`` / ``api_run_cpscan`` (解析后 config)。
配方语言无法表达的控制流 (条件分支 / 重试 / 硬件回读验证门 / 驱动私有状态操作) 在各
builder 的「与旧循环差异」注释中标注, 供实机验证对比。

变量命名约定 (包级契约, 见 test_recipes/__init__.py):
  vf_groups 组 -> vf / f;  pd_v_list 档位 -> pdv (无 PD 的点用空串 '');  电流点 -> cur;
  use_pd -> use_pd;  fast_charge_protocol -> proto;  rated_current -> rated_current。
  OCP/短路配方的 vf/f/pdv 为构建期静态值内联 (每点独立展开的步骤序列, 见 build_ocp_recipe
  点表差异); cpscan 配方用多变量 sweep 点表在运行时绑定 vf / f / cur。
"""
import math

# 各级扫描步进默认值 (与 ocp_logic.COARSE_STEP / FINE_STEP 一致; 经延迟 import 取默认,
# 此处仅作兜底常量, 实际默认值优先 ocp_logic)
_DEF_COARSE_STEP = 0.1
_DEF_FINE_STEP = 0.01
# sweep values 上限 (bp_test._fc_validate_steps: 1~1000), 电流表超限时截断
_SWEEP_VALUES_CAP = 1000


# ----------------------------------------------------------------------------
# 步骤构造小工具 (与 efficiency_ripple_dynamic 同款形态, 模块内自持不跨子模块 import)
# ----------------------------------------------------------------------------
def _action(instrument, action, params=None, bind=None):
    """构造动作步骤。"""
    step = {'type': 'action', 'instrument': instrument, 'action': action,
            'params': params or {}}
    if bind:
        step['bind'] = bind
    return step


def _delay(seconds):
    return {'type': 'delay', 'seconds': float(seconds)}


def _compute(var, expr):
    return {'type': 'compute', 'var': var, 'expr': expr}


def _judge(source, op, target):
    return {'type': 'judge', 'source': source, 'op': op, 'target': target}


def _recover_wait(source, op, target, timeout):
    return {'type': 'recover_wait', 'source': source, 'op': op,
            'target': target, 'timeout': float(timeout)}


def _record(test_type, fields):
    return {'type': 'record', 'test_type': test_type, 'fields': fields}


def _cur_sweep(values, children):
    """单变量电流扫描 (var=cur), judge_ok=1 即提前终止整个扫描。

    对应旧循环的 while cur <= max 阶梯步进 + 掉电判定 break; 旧循环的
    「首步触发回退重扫 / 精扫触发后重载确认」为条件分支, 配方语言无法表达
    (见 build_ocp_recipe 差异 2)。
    """
    return {'type': 'sweep', 'var': 'cur', 'values': values,
            'break_when': {'var': 'judge_ok', 'value': 1}, 'steps': children}


def _norm_vf_groups(vf_groups):
    """归一化 vf_groups 为 [(组号, V, Hz), ...], 保持配置顺序 (对齐旧保护循环直接遍历)。"""
    out = []
    for item in vf_groups or []:
        try:
            if len(item) >= 3:
                out.append((int(item[0]), float(item[1]), float(item[2])))
            elif len(item) == 2:
                out.append((len(out) + 1, float(item[0]), float(item[1])))
        except (TypeError, ValueError, IndexError):
            continue
    if not out:
        raise ValueError('vf_groups 为空或全部非法, 无法构建配方')
    return out


def _num(x):
    """整数浮点 int 化 (110.0 → 110), 保持记录/点表数值与旧循环 %d 风格一致。"""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return x
    return int(f) if f.is_integer() else f


def _arange(start, stop, step, ndigits=3):
    """闭区间 [start, stop] 步进 step 的电流表。

    round(v, ndigits) 逐点防浮点漂移 (对齐旧循环 cur += step 的累加口径,
    记录值 round(cur, 3)); 上限 _SWEEP_VALUES_CAP 与校验器 1~1000 对齐,
    超限截断 (触发点远低于上限时不受影响, 见 build_ocp_recipe 差异 8)。
    """
    vals = []
    v = float(start)
    stop = float(stop)
    step = float(step)
    while v <= stop + 1e-9 and len(vals) < _SWEEP_VALUES_CAP:
        vals.append(round(v, ndigits))
        v = round(v + step, ndigits)
    if not vals:  # start > stop 的防御兜底 (正常推导下不会发生: max >= start)
        vals = [round(float(start), ndigits)]
    return vals


def _proto_step(config):
    """PD 模式协议切换前置步骤 (对齐旧循环: use_pd 且 proto != 'pd' 时切换)。"""
    use_pd = bool(config.get('use_pd', False))
    proto = str(config.get('fast_charge_protocol', 'pd') or 'pd')
    if use_pd and proto and proto != 'pd':
        return [_action('pd', 'set_protocol', {'protocol': proto})]
    return []


# ----------------------------------------------------------------------------
# OCP 配方
# ----------------------------------------------------------------------------
# OCP record fields 对照旧循环 _ocp_test_loop 的 append 键 (4789 行 record 字典):
#   n/ac_v/ac_f/pd_v/mode/rated_current/start_current/max_current/coarse_step/
#   fine_step/v_no_load/drop_threshold/ocp_current/ocp_voltage/confirmed/
#   duration/timestamp
# 配方映射: n/timestamp 由 record 引擎自动补; duration (单点耗时, 引擎无墙钟
# 来源) 省略; 其余键全量覆盖, 运行时值经模板引用 (cur/judge_ok/judge_value/
# base_vout/threshold)。


def _ocp_rated(rated_map, pdv, fallback, use_pd):
    """本档额定电流: PD 模式 rated_map[pdv] (兼容 str 键), 缺省回退 rated_current。"""
    if use_pd and pdv not in ('', None):
        try:
            return float(rated_map.get(pdv, rated_map.get(str(pdv), fallback)))
        except (TypeError, ValueError):
            return float(fallback)
    return float(fallback)


def _ocp_scan_children(wait_seconds, fields):
    """扫描步 (粗扫/精扫共用): 设流→等待稳定→负载回读→掉电判定→记录。

    与旧循环差异: 旧循环每步 _read_vout_load 后先做 KM003C 重启检测 (电压
    跳变到另一 PD 档 → 重新协商并重扫), 再判掉电; 配方以 judge 对
    load.voltage 的复读做唯一判定源, 重启检测无法表达 (见 build_ocp_recipe 差异 3)。
    """
    return [
        _action('load', 'set_current', {'current': '{{cur}}'}),
        _delay(wait_seconds),
        _action('load', 'measure', {}),  # 对齐旧循环每步 v_now 回读 (记录取 judge_value)
        _judge('load.voltage', '<=', '{{threshold}}'),
        _record('ocp', fields),
    ]


def build_ocp_recipe(config):
    """构建 OCP 过流点测试配方 (镜像 test_engine._ocp_test_loop)。

    config 键 (对齐 bp_test.api_run_ocp 解析后的 config):
      vf_groups [(组号,V,Hz)], use_pd, pd_v_list, rated_map {pdv: 额定电流},
      rated_current (适配器模式), coarse_step / fine_step / ocp_threshold_pct /
      step_wait / recover_timeout / settle_time, fast_charge_protocol(proto)。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. 记录粒度: 旧循环每电压点仅 1 条记录 (扫描中间值不记录), 字段
         ocp_current/ocp_voltage/confirmed 取两级扫描最终结果; 配方每扫描步
         1 条记录 (粗扫+精扫各一次触发), 触发行 confirmed=judge_ok=1, 精扫
         触发行即最终 OCP 结果, 消费端按 confirmed=1 取点。
      2. 回退确认 (粗扫首步即触发 → 起始点回退 0.5A 重扫; 精扫触发后关载恢复、
         重载 cur 复读确认 OCP=cur) 为条件分支, 无法表达; 精扫已收敛到有界窗口
         [触发点-粗步进, 触发点] (compute 链 + 模板 values, 见点表展开处),
         精度 ±fine_step, 对齐旧循环区间收敛语义。
      3. KM003C 重启检测 (detect_km003c_restart: 电压跳变到另一 PD 档) +
         串口检查/重连 + PD 状态重置 (最多重试 2 次) 无法表达; 恢复段以
         pd.set_voltage(force) 强制重新协商 + recover_wait 轮询近似。
      4. PD 协商电压验证 (v_no_load 与请求档位容差校验, 不匹配重新协商 3 次)
         无法表达; 协商失败在后续 judge 恒不满足时表现为 confirmed=0 记录。
      5. 粗扫未触发 (扫满表) 时旧循环跳过恢复与精扫, ocp_current=None; 配方
         恢复段与精扫无条件执行 (无分支), 未触发时精扫同样扫满表, 全部记录
         confirmed=0。
      6. 恢复失败 (recover_wait 超时, recover_ok=0) 时旧循环跳过精扫并标记
         未确认; 配方精扫照常执行 — 若充电器未恢复, 精扫首步即判掉电并记录
         confirmed=1 假确认, 实机需结合 recover_ok 甄别。
      7. 每点独立展开为静态步骤序列: 两级扫描的起始/上限随本档额定电流变化
         (rated_map), 无法共享同一扫描体 (点表 cells 只能承载标量);
         vf/f/pdv 因此为构建期内联值而非 sweep 变量。
      8. AC 输出回读验证门 (_ac_voltage_gate)、失败点重试队列 (≤3 次) 无法
         表达; EPR (>20V) 时序保留: 协商前冷却 3s、协商后 2s、点间 5s 冷却。
      9. 同电压档跳过重新协商已对齐旧循环 (dispatch pd.set_voltage 默认
         force=False → 驱动层 skip-if-same); 恢复段 (粗扫触发后) 显式
         force=True 强制重协商, 充电器可能已保护/重启, 不可跳过。
    """
    use_pd = bool(config.get('use_pd', False))
    vf_groups = _norm_vf_groups(config.get('vf_groups', []))
    proto = str(config.get('fast_charge_protocol', 'pd') or 'pd')
    # 起始电流/扫描步进推导: 延迟 import ocp_logic 取同源默认与额定电流起始点
    from src.core.ocp_logic import COARSE_STEP, FINE_STEP, compute_start_from_rated
    coarse_step = float(config.get('coarse_step', COARSE_STEP))
    fine_step = float(config.get('fine_step', FINE_STEP))
    ocp_threshold_pct = float(config.get('ocp_threshold_pct', 20))
    step_wait = float(config.get('step_wait', 1.0))
    recover_timeout = float(config.get('recover_timeout', 15))
    settle_time = float(config.get('settle_time', 2.0))
    rated_map = config.get('rated_map') or {}
    rated_current = float(config.get('rated_current', 3.0))
    # 保护判据: QC/UFCS 过流为 fold-back 到低档有效电压 (非 PD 跌至≈0V),
    # 用更高阈值 80% 捕获回落; PD/适配器保持 20% 深度崩溃判据
    eff_pct = 80.0 if (use_pd and proto in ('qc', 'ufcs')) else ocp_threshold_pct
    mode_label = 'PD' if use_pd else '适配器'
    if use_pd:
        pd_v_list = [p for p in config.get('pd_v_list', []) if p is not None]
        if not pd_v_list:
            raise ValueError('PD 模式: pd_v_list 为空, 无法构建配方')
    else:
        pd_v_list = ['']  # 无 PD 档位 → 空串 (运行时按包级约定绑定 None 语义)
    # 点表: (ac_v, ac_f, pdv, rated, start_current, max_current)
    points = []
    for _grp_no, ac_v, ac_f in vf_groups:
        for pdv in pd_v_list:
            rated = _ocp_rated(rated_map, pdv, rated_current, use_pd)
            start = compute_start_from_rated(rated, 1.0)  # 起始 = 额定×1.0 (下限 0.1A)
            maxc = max(rated * 2.0, start + 1.0)          # 安全上限 = 额定×2
            points.append((_num(ac_v), _num(ac_f), pdv, rated, start, maxc))
    if not points:
        raise ValueError('OCP 点矩阵为空, 无法构建配方')

    coarse_wait = max(0.5, step_wait)        # 粗扫每步等待 (旧循环 max(0.5, step_wait))
    fine_wait = max(0.2, step_wait * 0.3)    # 精扫每步等待 (旧循环 max(0.2, step_wait*0.3))
    steps = []
    steps.extend(_proto_step(config))
    for _i, (ac_v, ac_f, pdv, rated, start, maxc) in enumerate(points):
        pdv_out = None if pdv == '' else pdv  # 记录键 pd_v: 适配器模式为 None (对齐旧循环)
        # 点内收尾冷却 (旧循环: 下一点 >20V 时 5s pre-EPR cool-down, 否则 3s)
        next_pdv = points[_i + 1][2] if _i + 1 < len(points) else None
        cooldown = 5.0 if (next_pdv not in ('', None) and next_pdv > 20) else 3.0
        ocp_fields = {
            'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv_out, 'mode': mode_label,
            'rated_current': rated, 'start_current': start, 'max_current': maxc,
            'coarse_step': coarse_step, 'fine_step': fine_step,
            'v_no_load': '{{base_vout}}', 'drop_threshold': '{{threshold}}',
            'ocp_current': '{{cur}}', 'ocp_voltage': '{{judge_value}}',
            'confirmed': '{{judge_ok}}',
        }
        p = []
        # 1. AC 设压→输出 (旧循环: set_vf → 0.3s → output_on → settle_time)
        p.append(_action('ac', 'set_vf', {'v': ac_v, 'f': ac_f}))
        p.append(_delay(0.3))
        p.append(_action('ac', 'output_on', {}))
        p.append(_delay(settle_time))
        if use_pd:
            # 2. PD 诱骗 (旧循环: EPR>20V 先冷却 3s 再协商, 协商后 2s/0.8s;
            #    同电压档仅等 0.3s 不重协商的优化无法表达, 见差异 9)
            p.append(_delay(0.3))
            p.append(_action('pd', 'set_voltage', {'v': pdv}))
            p.append(_delay(2.0 if pdv > 20 else 0.8))
        # 3. 空载 Vout 基准 (旧循环: load off → 0.3s → 读 v_no_load)
        p.append(_action('load', 'output_off', {}))
        p.append(_delay(0.3))
        p.append(_action('load', 'measure', {}, bind={'base_vout': 'load_v'}))
        # 4. 掉电阈值变量 (旧循环 compute_drop_threshold: v_no_load × pct/100)
        p.append(_compute('threshold', 'base_vout*%s' % (eff_pct / 100.0)))
        # 5. 粗扫前开负载 (旧循环: output_on → 1.0s)
        p.append(_action('load', 'output_on', {}))
        p.append(_delay(1.0))
        # 6. 粗扫: [start .. max] 步进 coarse_step, 触发即断
        p.append(_cur_sweep(_arange(start, maxc, coarse_step),
                            _ocp_scan_children(coarse_wait, ocp_fields)))
        # 7. 恢复段 (旧循环: load off → 1.0s → _ocp_recover_pd 重协商 →
        #    _ocp_poll_vout_recover 轮询 Vout ≥ 90% 基准)
        p.append(_action('load', 'output_off', {}))
        p.append(_delay(1.0))
        if use_pd:
            # force=True: 粗扫触发后充电器可能已保护/重启, 必须强制重新协商
            # (差异 3 语义; 同电压跳过会致下一点空载基准=0V 假数据)
            p.append(_action('pd', 'set_voltage', {'v': pdv, 'force': True}))
            p.append(_delay(3.0 if pdv > 20 else 0.5))
        p.append(_compute('recover_target', 'base_vout*0.9'))
        recovery_step = _recover_wait('load.voltage', '>=', '{{recover_target}}', recover_timeout)
        recovery_step['required'] = True
        p.append(recovery_step)
        # 7.5 精扫窗口变量链: 粗扫断点 cur 即触发点, 精扫收敛到有界窗口
        #     [cur - coarse_step, cur] (对齐旧循环区间收敛, 差异 2 修复)。
        #     compute 链在构建期静态展开 (n_vals 个), 运行时逐级递推;
        #     精扫 values 用 {{fine_i}} 模板, _fc_run_sweep 运行时解析,
        #     break_when 命中即断, 多余值不执行。
        fine_lo = start - coarse_step
        if fine_lo < 0.1:
            # 小额定档 (start < 0.1+coarse_step): 窗口下界钳到 0.1A
            # (粗扫首步即触发时 cur=start, cur-coarse_step 可能为负/近零),
            # 上界仍为触发点; 窗口最大长度按 maxc 静态覆盖, break_when 截断
            fine_exprs = ['0.1']
            n_vals = int(math.ceil((maxc - 0.1) / fine_step)) + 1
        else:
            fine_exprs = ['cur-%s' % coarse_step]
            n_vals = int(math.ceil(coarse_step / fine_step)) + 1
        n_vals = min(n_vals, _SWEEP_VALUES_CAP)
        for _j in range(1, n_vals):
            fine_exprs.append('fine_%d+%s' % (_j - 1, fine_step))
        for _j, _e in enumerate(fine_exprs):
            p.append(_compute('fine_%d' % _j, _e))
        # 8. 精扫: 有界窗口 [触发点-粗步进, 触发点], 步进 fine_step
        p.append(_action('load', 'output_on', {}))
        p.append(_delay(0.3))
        p.append(_cur_sweep(['{{fine_%d}}' % _j for _j in range(n_vals)],
                            _ocp_scan_children(fine_wait, ocp_fields)))
        # 9. 点收尾 (旧循环 finally: load off + 冷却)
        p.append(_action('load', 'output_off', {}))
        p.append(_delay(cooldown))
        steps.extend(p)
    return steps


# ----------------------------------------------------------------------------
# 短路保护配方
# ----------------------------------------------------------------------------
# 短路 record fields 对照旧循环 _short_test_loop 的 append 键 (5413 行 record 字典):
#   n/mode/ac_v/ac_f/pd_v/type/pre_current/v_base/v_drop/protected/triggered/
#   recovery_time/screenshot/timestamp
# 配方映射: n/timestamp 由 record 引擎自动补; 其余键全量覆盖, 运行时值经模板
# 引用 (base_vout/judge_ok/judge_value/triggered/recover_elapsed/screenshot)。
_SHORT_RECOVER_TIMEOUT = 30.0   # 解除短路及负载输出后确认输出恢复的上限


def build_short_recipe(config):
    """构建短路保护测试配方 (镜像 test_engine._short_test_loop)。

    config 键 (对齐 bp_test.api_run_short 解析后的 config):
      use_pd, pd_v_list, load_points [(label, current), ...], rated_current,
      ac_v, ac_f, screenshot, scope {ch_map{vout,vds}, vout_scale/vout_coupling/
      vout_bandwidth/vds_scale/vds_coupling/vds_bandwidth, timebase,
      trigger_source/trigger_edge/trigger_level}。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. 保护判据: 旧循环 (示波器冻结波形 VOUT Vmin < 20% 基准) OR (负载回读
         v_now < 20% 基准) 二选一; 配方 judge 只用负载回读判据 (Vmin 判定与
         OR 合并无法表达), vmin_scope 字段省略。
      2. 示波器测量项 (add_measurement vmax/vmin/vds) 与 clear_measurements
         无白名单动作, 省略; arm_wait 内部已含 SINGLE 布防 (TRIG:STAT Ready
         轮询) + wait_triggered (timeout 5s), 对齐旧循环布防+触发等待。
      3. 截图文件名由引擎统一生成 (dispatch 内固定 freecombo_ 前缀), 与旧循环
         short_<ts>_<v>_... 命名不同; screenshot=False 时无截图动作, 记录
         screenshot=None (对齐旧循环 shot=None)。
      4. 短路及负载输出关闭后轮询 Vout ≥ 90% 基准；恢复失败中止后续
         步骤并保留具体错误。截图在恢复后读取原 SINGLE 冻结帧。
      5. 示波器配置包含各通道带宽；触发边沿/电平经 arm_only 参数下发。
    """
    use_pd = bool(config.get('use_pd', False))
    ac_v = _num(config.get('ac_v', 264))
    ac_f = _num(config.get('ac_f', 50))
    screenshot = bool(config.get('screenshot', True))
    settle = 2.0  # 旧循环 _setup_ac_pd_load 固化 settle=2.0
    scope_cfg = config.get('scope') or {}
    ch_map = scope_cfg.get('ch_map') or {}
    ch_vout = int(ch_map.get('vout', 1) or 1)
    ch_vds = int(ch_map.get('vds', 2) or 2)
    vout_scale = float(scope_cfg.get('vout_scale', 8) or 8)
    vout_coupling = str(scope_cfg.get('vout_coupling', 'DC') or 'DC')
    vds_scale = float(scope_cfg.get('vds_scale', 8) or 8)
    vds_coupling = str(scope_cfg.get('vds_coupling', 'DC') or 'DC')
    timebase = float(scope_cfg.get('timebase', 0.4) or 0.4)
    trig_ch = int(scope_cfg.get('trigger_source', ch_vout) or ch_vout)
    trig_edge = str(scope_cfg.get('trigger_edge', 'FALL') or 'FALL').lower()
    trig_level = float(scope_cfg.get('trigger_level', 0) or 0)
    mode_label = 'PD' if use_pd else '适配器'
    if use_pd:
        pd_v_list = [p for p in config.get('pd_v_list', []) if p is not None]
        if not pd_v_list:
            raise ValueError('PD 模式: pd_v_list 为空, 无法构建配方')
    else:
        pd_v_list = ['']
    load_points = []
    for item in config.get('load_points', []) or []:
        try:
            load_points.append((str(item[0]), float(item[1])))
        except (TypeError, ValueError, IndexError):
            continue
    if not load_points:
        raise ValueError('load_points 为空或全部非法, 无法构建配方')

    steps = []
    for pdv in pd_v_list:
        pdv_out = None if pdv == '' else _num(pdv)
        for label, cur in load_points:
            p = []
            # 1. AC + PD + 负载预设 (旧循环 _setup_ac_pd_load: 先关负载→AC 设压→
            #    0.5s→输出→2.0s→PD 协商→2.0s→读 Vout 基准)
            p.append(_action('load', 'output_off', {}))
            p.append(_action('ac', 'set_vf', {'v': ac_v, 'f': ac_f}))
            p.append(_delay(0.5))
            p.append(_action('ac', 'output_on', {}))
            p.append(_delay(settle))
            if use_pd:
                p.append(_action('pd', 'set_voltage', {'v': pdv}))
                p.append(_delay(2.0))
            # 2. 空载 Vout 基准 (bind base_vout; 对齐旧循环先读后设流)
            p.append(_action('load', 'measure', {}, bind={'base_vout': 'load_v'}))
            # 3. 负载预设 (满载到短路: 加载到额定电流; 空载到短路: 0A 不开输出)
            p.append(_action('load', 'set_current', {'current': cur}))
            if cur > 0:
                p.append(_action('load', 'output_on', {}))
                p.append(_delay(settle))
            else:
                p.append(_action('load', 'output_off', {}))
            # 4. 派生阈值/偏置变量 (compute 先行, 供后续步骤模板引用)
            p.append(_compute('offset_vout', '-base_vout'))   # CH1 偏置 -v_base (波形居中)
            p.append(_compute('vmin_thr', 'base_vout*0.2'))   # 保护判据: Vout < 20% 基准
            p.append(_compute('recover_target', 'base_vout*0.9'))  # 恢复判定 90% 基准
            if trig_level <= 0:
                p.append(_compute('trig_level', 'base_vout*0.5'))  # 触发电平缺省 = 50% 基准
            # 5. 示波器双通道显式配置 (旧循环: 双通道 setup_channel + 时基;
            #    带宽引擎未透传, 见差异 5)
            p.append(_action('scope', 'setup_channel',
                             {'channel': ch_vout, 'scale': vout_scale,
                              'offset': '{{offset_vout}}', 'coupling': vout_coupling,
                              'bandwidth': scope_cfg.get('vout_bandwidth', '20M')}))
            p.append(_action('scope', 'setup_channel',
                             {'channel': ch_vds, 'scale': vds_scale,
                              'offset': 0, 'coupling': vds_coupling,
                              'bandwidth': scope_cfg.get('vds_bandwidth', '20M')}))
            p.append(_action('scope', 'set_timebase', {'tdiv': timebase}))
            # 6. SINGLE 布防 (bind triggered; 触发后短路, 对齐旧循环布防→short_on)
            arm_params = {'channel': trig_ch, 'edge': trig_edge, 'timeout': 5.0}
            if trig_level > 0:
                arm_params['level'] = trig_level
            else:
                arm_params['level'] = '{{trig_level}}'
            p.append(_action('scope', 'arm_only', arm_params))
            # 7. 触发短路 + 判定 (旧循环: set_short(True) → 0.3s → 回读 → 判保护)
            p.append(_action('load', 'short_on', {}))
            p.append(_action('scope', 'wait_trigger', {'channel': trig_ch, 'timeout': 5.0},
                             bind={'triggered': 'triggered'}))
            p.append(_delay(0.3))
            p.append(_judge('load.voltage', '<=', '{{vmin_thr}}'))
            # Release SHORT and disable load before any recovery wait or PNG
            # transfer. The scope remains on the triggered SINGLE frame.
            p.append(_action('load', 'short_off', {}))
            p.append(_action('load', 'output_off', {}))
            recovery = _recover_wait('load.voltage', '>=', '{{recover_target}}',
                                     _SHORT_RECOVER_TIMEOUT)
            recovery.update(required=True, label='短路解除后输出恢复')
            p.append(recovery)
            if screenshot:
                p.append(_action('scope', 'screenshot', {'channel': ch_vout},
                                 bind={'screenshot': 'screenshot'}))
            # 10. 记录 (置于恢复轮询后以取 recovery_time; 对齐旧循环记录顺序)
            p.append(_record('short', {
                'mode': mode_label, 'ac_v': ac_v, 'ac_f': ac_f, 'pd_v': pdv_out,
                'type': label, 'pre_current': cur,
                'v_base': '{{base_vout}}', 'v_drop': '{{judge_value}}',
                'protected': '{{judge_ok}}', 'triggered': '{{triggered}}',
                'recovered': '{{recover_ok}}',
                'recovery_time': '{{recover_elapsed}}', 'screenshot': '{{screenshot}}',
            }))
            steps.extend(p)
    return steps


# ----------------------------------------------------------------------------
# 恒功率扫描配方
# ----------------------------------------------------------------------------
# cpscan record fields 对照旧循环 _cpscan_test_loop 的 append 键 (5268 行 record 字典):
#   n/ac_v/ac_f/vf_group/cur/vout/iout/power/dropout/timestamp
# 配方映射: n/timestamp 由 record 引擎自动补; 其余键全量覆盖, 运行时值经模板
# 引用 (vf/f/cur 由点表绑定, vout/iout 由 measure bind, power 由 compute 求值,
# dropout 取 judge_ok)。


def build_cpscan_recipe(config):
    """构建恒功率扫描测试配方 (镜像 test_engine._cpscan_test_loop)。

    config 键 (对齐 bp_test.api_run_cpscan 解析后的 config):
      vf_groups [(组号,V,Hz)], max_current, step_current, step_wait, dropout_threshold。

    点表: 每 VF 组 cur 从 0.0 以 step_current 步进到 max_current (round 3 位,
    对齐旧循环记录 round(cur,3)); 多变量 sweep [vf, f, cur] 逐行绑定执行。
    掉电点 (vout < dropout_threshold) 也记录 — record 在 judge 之后,
    break_when 判定在前, 最后一条记录即掉电点。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. judge 对 load.voltage 复读一次作为掉电判定源 (与 measure 绑定值同源
         复读, 间隔 ~50ms); 旧循环单次回读 vout 既记录又判定。
      2. AC set_vf 在点表每行重设 (幂等, 覆盖首组外的其余组; 旧循环每组一次);
         组间「先关负载再切 AC」的安全顺序简化为点表末尾统一关断。
      3. 回读失败 (vout=None): 旧循环跳过该点并告警; 配方 bind 得 None → power
         计算失败 (compute 记 _fc_err 不中断) → 记录 vout=None/dropout=0。
      4. 掉电判据 '<=' (旧循环严格 '<', vout 恰等于阈值时配方判掉电)。
      5. 恒功率保护语义 (掉电即止) 与旧循环一致, break_when judge_ok=1 提前
         终止整个点表扫描。
    """
    vf_groups = _norm_vf_groups(config.get('vf_groups', []))
    max_current = float(config.get('max_current', 5.0))
    step_current = float(config.get('step_current', 0.1))
    step_wait = float(config.get('step_wait', 3.0))
    dropout_threshold = float(config.get('dropout_threshold', 1.0))
    # 预计算点表 [vf, f, cur] (每 VF 组 0 → max_current 步进)
    rows = []
    for _grp_no, v, f in vf_groups:
        for cur in _arange(0.0, max_current, step_current):
            rows.append([_num(v), _num(f), cur])
    if not rows:
        raise ValueError('cpscan 点表为空, 无法构建配方')
    first_v, first_f = rows[0][0], rows[0][1]

    steps = []
    # 1. AC 设压→输出 (旧循环: set_vf → output_on → 0.5s; 首组值静态内联,
    #    其余组由点表首行 set_vf 覆盖, 见差异 2)
    steps.append(_action('load', 'output_off', {}))
    steps.append(_action('ac', 'set_vf', {'v': first_v, 'f': first_f}))
    steps.append(_action('ac', 'output_on', {}))
    steps.append(_delay(0.5))
    # 2. 负载输出 (旧循环: output_on → 0.3s)
    steps.append(_action('load', 'output_on', {}))
    steps.append(_delay(0.3))
    # 3. 点表扫描: 每行 设AC→设流→稳定等待→回读(bind)→功率→掉电判定→记录
    scan_steps = [
        _action('ac', 'set_vf', {'v': '{{vf}}', 'f': '{{f}}'}),
        _action('load', 'set_current', {'current': '{{cur}}'}),
        _delay(step_wait),  # 等待输出稳定 (旧循环 sleep(step_wait))
        _action('load', 'measure', {}, bind={'vout': 'load_v', 'iout': 'load_i'}),
        _compute('power', 'vout*iout'),
        _judge('load.voltage', '<=', dropout_threshold),
        _record('cpscan', {
            'ac_v': '{{vf}}', 'ac_f': '{{f}}', 'vf_group': '{{vf}}V_{{f}}Hz',
            'cur': '{{cur}}', 'vout': '{{vout}}', 'iout': '{{iout}}',
            'power': '{{power}}', 'dropout': '{{judge_ok}}',
        }),
    ]
    steps.append({'type': 'sweep', 'vars': ['vf', 'f', 'cur'], 'values': rows,
                  'break_when': {'var': 'judge_ok', 'value': 1}, 'steps': scan_steps})
    # 4. 收尾 (旧循环: 归零→关负载→1s→关 AC→0.5s; 组间关断简化为末尾统一执行)
    steps.append(_action('load', 'set_current', {'current': 0}))
    steps.append(_action('load', 'output_off', {}))
    steps.append(_delay(1.0))
    steps.append(_action('ac', 'output_off', {}))
    steps.append(_delay(0.5))
    return steps


__all__ = ['build_ocp_recipe', 'build_short_recipe', 'build_cpscan_recipe']
