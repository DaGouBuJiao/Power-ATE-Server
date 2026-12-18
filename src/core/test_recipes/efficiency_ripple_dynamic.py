# -*- coding: utf-8 -*-
"""官方配方库: 效率 / 纹波 / 动态响应 三配方构建器 (纯函数, 无硬件依赖)。

配方输出为自由组合步骤序列 (与 ``bp_test._fc_validate_steps`` / ``test_engine._fc_run_steps``
契约一致), 由自由组合引擎执行。本模块只定义纯函数, 不 import 包内其它子模块;
``src/core/test_recipes/__init__.py`` 包骨架由并行任务创建且为延迟 import,
本模块可直接被独立 import, 不依赖包骨架存在。

配方逐一镜像旧循环 (``test_engine._test_loop`` / ``_ripple_test_loop`` /
``_dynamic_test_loop``) 的流程与记录键。配方语言无法表达的控制流
(条件分支 / 重试 / 硬件回读验证门 / 驱动私有状态操作) 在代码中以
「与旧循环差异」注释标注, 供实机验证对比。

变量命名约定 (包级契约):
  vf_groups 组 -> vf/f;  pd_v_list -> pdv (无 PD 档位的点用空串 '');  电流点 -> cur;
  use_pd -> use_pd;  fast_charge_protocol -> proto;  其余按 config 键名。
"""

_DEF_AC_SLEEP = 0.2      # AC 切换后等待 (旧循环修复88: 0.2s, 回读验证门兜底)
_DEF_PD_SETTLE = 0.2     # PD 切压后等待 (旧循环: 0.05~0.2s, Vout 轮询兜底)
_DEF_CUR_SLEEP = 0.05    # 负载设流后等待 (旧循环: 0.05s, 命令缓冲等待)
_DEF_RIPPLE_SETTLE = 2.0  # 纹波点稳定时间 (旧循环固化 2.0s, 前端不再传参)
_DEF_DYN_SETTLE = 2.0    # 动态点稳定时间 (旧循环默认 2.0s)
_DEF_RIPPLE_TIMEBASE = 0.02  # 纹波时基固化 20ms/div (不受 cfg 覆盖)
_DEF_RIPPLE_SCALE = 0.02     # 纹波垂直档位默认 0.02 V/div
_DEF_DYN_SCALE = 0.5         # 动态垂直档位默认 0.5 V/div
_DEF_DYN_TIMEBASE = 0.01     # 动态时基默认 10ms/div
_DEF_CHANNEL = 3             # 纹波/动态固定 CH3 (接线约定)


def _norm_vf_groups(vf_groups):
    """归一化 vf_groups 为 [(组号, V, Hz), ...]; 效率按 (V, Hz) 升序执行
    (对齐旧效率循环 _sort_vf_groups), 纹波/动态保持配置顺序 (对齐旧循环直接遍历)。"""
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


def _norm_cur_list(items):
    """归一化电流列表为 float 列表, 非法元素丢弃。"""
    out = []
    for c in items or []:
        try:
            out.append(float(c))
        except (TypeError, ValueError):
            continue
    return out


def _action(instrument, action, params=None, bind=None):
    """构造动作步骤。"""
    step = {'type': 'action', 'instrument': instrument, 'action': action,
            'params': params or {}}
    if bind:
        step['bind'] = bind
    return step


def _delay(seconds):
    return {'type': 'delay', 'seconds': float(seconds)}


def _wait_until(source, op, target, tol=0.0, timeout=15.0):
    return {'type': 'wait_until', 'source': source, 'op': op,
            'target': target, 'tol': tol, 'timeout': timeout}


def _wait_stable(window, tol, timeout, check_trend=True):
    return {'type': 'wait_stable', 'source': 'pwr.power', 'window': window,
            'tol': tol, 'timeout': timeout, 'check_trend': check_trend}


def _compute(var, expr):
    return {'type': 'compute', 'var': var, 'expr': expr}


def _record(test_type, fields):
    return {'type': 'record', 'test_type': test_type, 'fields': fields}


def _sweep(vars_, values, steps):
    return {'type': 'sweep', 'vars': list(vars_), 'values': values, 'steps': steps}


def _proto_step(config):
    """PD 模式协议切换前置步骤 (对齐旧循环: use_pd 且 proto != 'pd' 时切换)。"""
    use_pd = bool(config.get('use_pd', False))
    proto = str(config.get('fast_charge_protocol', 'pd') or 'pd')
    if use_pd and proto and proto != 'pd':
        return [_action('pd', 'set_protocol', {'protocol': proto})]
    return []


def _scope_prep_steps(channel, coupling, scale, timebase, edge='rise'):
    """示波器一次性初始配置 (对齐旧循环循环体外的 scope_setup_channel)。

    与旧循环差异: 纹波循环的 scope_clear_for_ripple (清光标+原生Vpp显示)、
    _prepare_scope_once 的 MEAS OFF/活跃通道接线校验为驱动私有操作或需回读检测,
    配方语言无法表达, 由用户接线与示波器面板状态保证。
    触发模式显式回 AUTO: 上一条测试 (如动态 arm_wait) 可能把示波器停在 SINGLE,
    不回 AUTO 会导致本配方的 measure_multi 读到旧冻结波形 (测试间状态隔离)。
    """
    return [
        _action('scope', 'setup_channel',
                {'channel': channel, 'scale': scale, 'offset': 0, 'coupling': coupling}),
        _action('scope', 'set_timebase', {'channel': channel, 'tdiv': timebase}),
        _action('scope', 'setup_trigger', {'channel': channel, 'edge': edge}),
        _action('scope', 'set_trigger_mode', {'mode': 'AUTO'}),
    ]


def _ripple_prep_steps(channel):
    """纹波专项示波器准备 (对齐旧循环 _prepare_scope_once 可表达部分)。

    探头衰减比 ATTN=1 (CH3 接 1x 探头) + 关余辉 (防截图残影)。
    MEAS OFF / 活跃通道接线校验仍无法表达, 见 _scope_prep_steps 差异说明。
    """
    return [
        _action('scope', 'set_attenuation', {'channel': channel, 'attn': 1}),
        _action('scope', 'set_persistence', {'on': False}),
    ]


def _cleanup_steps():
    """收尾清理 (对齐 _test_cleanup 的负载/AC 部分: 归零电流→关负载→关AC)。

    与旧循环差异: PD 软件状态清理 (_pdm_ready/_pdos/_voltage/_current_protocol) 为
    驱动内部状态, 配方语言无法表达; 按旧循环注释不调用 pd.reset()/disconnect()
    避免触发 CC disconnect, 串口连接保留供下次测试复用。
    """
    return [
        _action('load', 'set_current', {'current': 0}),
        _action('load', 'output_off', {}),
        _action('ac', 'output_off', {}),
    ]


# ============================================================
# 效率配方
# ============================================================
def build_efficiency_recipe(config):
    """构建效率测试配方 (镜像 test_engine._test_loop)。

    config 键 (对齐 bp_test.api_run 解析后的 config):
      vf_groups [(组号,V,Hz)], pd_v_list, currents, pd_currents {pdv: [cur,...]},
      use_pd, fast_charge_protocol(proto), stability_* / settle_delay / window_size /
      convergence_threshold / pin_pout_std / check_trend / max_timeout,
      use_integ / integ_wait / opt_load_mode, use_thd_pf, fast_mode, use_warmup。

    点矩阵: PD 模式 = vf_groups × pd_v_list × pd_currents[pdv](缺省 currents);
    适配器模式 = vf_groups × len(pd_v_list) × currents, pdv 列空串 ''。

    每点流程: AC 设压→输出→(PD 诱骗)→负载 CC 设流→稳定判据(wait_stable)→
    功率计/负载/万用表读数→效率计算→记录。集成积分时在 sweep 前后放
    pwr.integration_on/off (旧循环实际时序: collect_one_point 在积分点时由后台
    测量线程 set_integration(True→False), 且仅固定/PD固定负载模式的首电流点;
    配方简化为整个 sweep 期间保持积分, 见「与旧循环差异」)。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. 稳定判据 wait_stable 为 pin 窗口极差判稳 (tol=pin_pout_std W), 旧循环为
         collect_stable_point 三阶段 (自适应 settle + 一阶差分收敛 + eff/pin/pout
         窗口 std + 趋势); 切换后首点收敛阈值放宽 / fast 电流达标门禁无法表达。
      2. AC 输出电压回读验证门 (_ac_voltage_gate) 无法表达, 以 wait_until
         load.voltage>=1V 近似 (首上电/AC切换输出建立确认)。
      3. PD 协商失败跳过该电压组全部电流点 + 失败点重试机制 (≤2 次保护恢复/
         测量失败重试) 无法表达; pd.set_voltage 默认 force=False (同电压跳过
         协商, 对齐旧循环; 驱动层 skip-if-same)。
      4. 充电器保护检测/恢复 (_eff_is_protected/_eff_recover_pd/_eff_ramp_current)
         无法表达。
      5. QC/UFCS 等非 PD 协议在 AC 切换后重新进入协议 (open_pdm/entry_qc) 无法表达,
         仅保留循环外一次性 pd.set_protocol。
      6. use_warmup 老化稳定检测 (600s 级) 无法表达, 忽略该配置项。
      7. 每点重设 AC/PD (点间不再切换), 组内点间负载输出保持常开, 组间切换语义
         由每点流程覆盖 (等价但更慢, 点矩阵为预计算行, 无嵌套循环)。
    """
    use_pd = bool(config.get('use_pd', False))
    vf_groups = _norm_vf_groups(config.get('vf_groups', []))
    if use_pd:
        # 效率旧循环允许 PD 模式混入 None 档位 (走统一 currents); 配方点步长无法
        # 按行分支, 故 PD 模式要求档位全部非 None (api_run 前端勾选电压均为非 None)。
        pd_v_list = [p for p in config.get('pd_v_list', []) if p is not None]
        if not pd_v_list:
            raise ValueError('PD 模式: pd_v_list 全为 None, 无法构建配方')
    else:
        pd_v_list = list(config.get('pd_v_list', [None]))
    currents = _norm_cur_list(config.get('currents', []))
    pd_currents = config.get('pd_currents', {}) or {}
    fast_mode = bool(config.get('fast_mode', False))
    window_size = int(config.get('window_size', 4))
    if fast_mode:
        window_size = min(window_size, 3)  # 极速: 窗口 4→3 (修复93 语义)
    window_size = max(2, min(200, window_size))
    tol = max(float(config.get('pin_pout_std', 0.08)), 1e-6)
    timeout = float(config.get('max_timeout', 30))
    check_trend = bool(config.get('check_trend', True))
    settle_delay = float(config.get('settle_delay', 1))
    use_integ = bool(config.get('use_integ', False))
    opt_load_mode = str(config.get('opt_load_mode', 'fixed'))
    integ_ok = use_integ and opt_load_mode in ('fixed', 'pd_fixed')

    # 点矩阵 (预计算行): [vf, f, pdv, cur]
    rows = []
    for _grp_no, v, f in vf_groups:
        for pd_v in pd_v_list:
            if use_pd:
                v_curs = pd_currents.get(pd_v, currents) if pd_currents else currents
                pdv_cell = pd_v
            else:
                v_curs = currents
                pdv_cell = ''  # 适配器模式无 PD 档位 → 运行时绑定 None
            for cur in v_curs:
                rows.append([v, f, pdv_cell, float(cur)])
    if not rows:
        raise ValueError('效率点矩阵为空 (vf_groups/currents 为空), 无法构建配方')

    point_steps = []
    # 1. 关闭负载输出 (避免带载切换AC导致PD合约失效) + AC 设压
    point_steps.append(_action('load', 'output_off', {}))
    point_steps.append(_delay(_DEF_AC_SLEEP))
    point_steps.append(_action('ac', 'set_vf', {'v': '{{vf}}', 'f': '{{f}}'}))
    point_steps.append(_delay(_DEF_AC_SLEEP))
    point_steps.append(_action('ac', 'output_on', {}))
    # AC 输出建立回读确认 (旧循环 _wait_output_established; AC 回读验证门见差异3)
    point_steps.append(_wait_until('load.voltage', '>=', 1.0, timeout=3.0))
    if use_pd:
        # 2. PD 诱骗: 卸载(修复78)→切压→负载输出→Vout 达标等待
        #    与旧循环差异: _set_pd_voltage_with_em_switch 的 EM 切换(SPR→EPR
        #    AC 电源循环)与协议失败跳过/重试无法表达; Vout 容差简化为固定 1.0V
        #    (旧循环 max(pdv*0.15, 1.0), 高压档更紧)。
        point_steps.append(_action('load', 'set_current', {'current': 0}))
        point_steps.append(_action('pd', 'set_voltage', {'v': '{{pdv}}'}))
        point_steps.append(_delay(_DEF_PD_SETTLE))
        point_steps.append(_action('load', 'output_on', {}))
        point_steps.append(_wait_until('load.voltage', '~=', '{{pdv}}', tol=1.0, timeout=15.0))
    else:
        # 2'. 适配器模式: 直接开启负载输出
        point_steps.append(_action('load', 'output_on', {}))
        point_steps.append(_delay(_DEF_AC_SLEEP))
    # 3. 负载 CC 设流 + settle (极速模式跳过 settle, 对齐旧循环 _point_settle)
    point_steps.append(_action('load', 'set_current', {'current': '{{cur}}'}))
    point_steps.append(_delay(_DEF_CUR_SLEEP))
    if not fast_mode:
        # 与旧循环差异: 切换后首点 max(settle_delay,3.0) / 非切换点 min(settle_delay,1.0)
        # 的分级 settle 无法在扁平 sweep 中表达, 统一取 settle_delay。
        point_steps.append(_delay(settle_delay))
    # 4. 稳定判据 (wait_stable 参数取自 config: 窗口/容差/超时/趋势)
    point_steps.append(_wait_stable(window_size, tol, timeout, check_trend))
    # 5. 读数: 功率计 pin/thd/pf + 负载 load_v/load_i + 万用表 vout (action bind)
    point_steps.append(_action('pwr', 'measure', {}, bind={'pin': 'pin', 'thd': 'thd', 'pf': 'pf'}))
    point_steps.append(_action('load', 'measure', {}, bind={'load_v': 'load_v', 'load_i': 'load_i'}))
    point_steps.append(_action('dmm', 'measure', {}, bind={'vout': 'vout'}))
    # 6. 效率计算: eff = pout/pin*100, pout = vout_dmm×iout_load
    #    (实机验证: 负载端电压在 3A 时因线损低约 0.8V, 用 load_v 会使效率
    #    系统性偏低且随负载反向走低 — 与旧循环一致用万用表 vout)
    point_steps.append(_compute('pout', 'vout*load_i'))
    point_steps.append(_compute('eff', 'pout/pin*100'))
    # 7. 记录 (fields 对照 _test_loop _emit('data') 键: ac_v/ac_f/pd_v/cur/pin/
    #    vout/iout/pout/eff/thd/pf; n/timestamp 由引擎自动补)
    point_steps.append(_record('efficiency', {
        'ac_v': '{{vf}}', 'ac_f': '{{f}}', 'pd_v': '{{pdv}}', 'cur': '{{cur}}',
        'pin': '{{pin}}', 'vout': '{{vout}}', 'iout': '{{load_i}}',
        'pout': '{{pout}}', 'eff': '{{eff}}', 'thd': '{{thd}}', 'pf': '{{pf}}',
    }))

    steps = []
    steps.extend(_proto_step(config))
    # 负载电流爬升率 (修复83: 拉高到 0.15A/uS, 失败不阻塞)
    steps.append(_action('load', 'set_slew', {'rise': 0.15}))
    if integ_ok:
        steps.append(_action('pwr', 'integration_on', {}))
    steps.append(_sweep(['vf', 'f', 'pdv', 'cur'], rows, point_steps))
    if integ_ok:
        steps.append(_action('pwr', 'integration_off', {}))
    steps.extend(_cleanup_steps())
    return steps


# ============================================================
# 纹波配方
# ============================================================
def build_ripple_recipe(config):
    """构建纹波测试配方 (镜像 test_engine._ripple_test_loop)。

    config 键 (对齐 bp_test.api_run_ripple 解析后的 config):
      vf_groups, pd_v_list, test_currents {pdv: [cur,...]} 或 {None: [cur,...]},
      use_pd, fast_charge_protocol(proto), scope_coupling / scope_scale /
      scope_bandwidth / scope_trigger, settle_time(旧循环固化 2.0s)。

    点矩阵: PD 模式 = vf_groups × pd_v_list(非 None) × test_currents[pdv];
    适配器模式 = vf_groups × test_currents[None], pdv 列空串 ''。

    每点流程: (组边界 AC 设压→输出) → PD 诱骗→负载设流→settle(delay)→
    scope.auto_scale_fast→scope.measure_multi(vpp/vrms/freq, bind)→
    scope.freeze_capture(bind 截图)→load 回读→record(ripple)。
    削顶复查/衰减比/接线校验见「与旧循环差异」。

    修复102 (提速): 双层 sweep — 外层 [vf,f] 组边界切 AC (旧循环语义:
    仅组边界 AC 切换, 组内点保持), 内层 [pdv,cur] 组内点不再重复 AC
    (旧扁平结构每点 output_off+set_vf+1.5s+output_on+0.5s = 2.2s/点白等);
    PD 固定 1.0s 协商等待 → wait_until 电压达标 (同电压档 skip 后立即过);
    freeze_capture hold_s 1.0→0.5 (STOP 后波形已静止, 旧循环仅 0.5s)。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. 档位自适应按每点执行 (旧循环: 每组 AC 首点全量自适应 + 后续点 check_clipping
         削顶复查重调); 配方用 auto_scale_fast 程序化设定 (修复101: 大档位粗测 →
         按占屏比算档位 → 回读确认; 修复102: 删除复查削波 — 粗测 vpp<5格 ⇔ 未削波,
         写档后占屏 = 8×0.6 = 4.8 格 < 8 格, 数学上不可能削波, 典型 1 次 PAVA ~3-5s)。
      2. Vpp 可信区间校验 (_RIPPLE_VPP_MIN/MAX) 与失败点重试 3 次、读数异常告警、
         clipped/valid 标记无法表达 (freeze_capture 失败时 screenshot=None)。
      3. 探头衰减比 ATTN=1 / 关余辉已可表达 (_ripple_prep_steps, 带回读确认);
         MEAS OFF / 活跃通道接线校验 (detect_active_channel) 仍无法表达,
         依赖接线约定 CH3。
      4. 截图时序 freeze_capture (STOP→hold→抓图→AUTO 恢复) 对齐旧循环的
         冻结后截图语义; 旧循环截图由后台线程完成、先记路径, 配方为同步完成。
      5. PD 协商失败自动重试 3 次 (重连串口后重新协商) 无法表达;
         pd.set_voltage 默认 force=False (同电压跳过协商, 对齐旧循环)。
      6. Vout 达标等待: 旧纹波循环 PD 协商后固定 sleep 1.0s 无轮询;
         配方用 wait_until(load.voltage ~= pdv) 条件等待 (修复102,
         对齐动态配方已验证语义, 同电压档立即通过)。
    """
    use_pd = bool(config.get('use_pd', False))
    vf_groups = _norm_vf_groups(config.get('vf_groups', []))
    test_currents = config.get('test_currents', {}) or {}
    channel = int(config.get('scope_channel', _DEF_CHANNEL) or _DEF_CHANNEL)
    coupling = str(config.get('scope_coupling', 'AC') or 'AC')
    try:
        scale = float(config.get('scope_scale', _DEF_RIPPLE_SCALE))
    except (TypeError, ValueError):
        scale = _DEF_RIPPLE_SCALE
    settle = float(config.get('settle_time', _DEF_RIPPLE_SETTLE))

    # 点矩阵 (修复102: 双层 sweep — 外层 [vf,f] 组边界, 内层 [pdv,cur] 组内点;
    # 内层 values 与 vf 组无关 (test_currents 按 pdv 索引), 全组共享一份)
    if use_pd:
        pd_v_list = [p for p in config.get('pd_v_list', []) if p is not None]
        inner_values = []
        for pd_v in pd_v_list:
            for cur in _norm_cur_list(test_currents.get(pd_v, [])):
                inner_values.append([pd_v, float(cur)])
    else:
        inner_values = [['', float(cur)]
                        for cur in _norm_cur_list(test_currents.get(None, []))]
    if not inner_values:
        raise ValueError('纹波点矩阵为空 (test_currents 无有效电流), 无法构建配方')
    group_rows = [[v, f] for _grp_no, v, f in vf_groups]

    point_steps = []
    if use_pd:
        # 2. PD 诱骗 (修复102: 固定 1.0s 协商等待 → wait_until 电压达标;
        #    同电压档驱动层 skip 后立即通过, 切压后等电压建立, 见差异6)
        point_steps.append(_action('load', 'set_current', {'current': 0}))
        point_steps.append(_action('pd', 'set_voltage', {'v': '{{pdv}}'}))
    # 3. 负载设流 + 输出 + settle (delay, 对齐旧循环 sleep(settle_time))
    point_steps.append(_action('load', 'set_current', {'current': '{{cur}}'}))
    point_steps.append(_action('load', 'output_on', {}))
    if use_pd:
        point_steps.append(_wait_until('load.voltage', '~=', '{{pdv}}', tol=1.0, timeout=15.0))
    point_steps.append(_delay(settle))
    # 4. 档位自适应 + 多参数测量 (bind)
    #    auto_scale_fast (修复101/103): 程序化档位设定 (小档位粗测 → 算档位 →
    #    回读确认), 典型 1 次 PAVA ~3-5s (修复102 删复查); auto_scale 内部
    #    5-7 次 PAVA 实测 ~21s/点 (SDS 250M depth 锁定, PAVA 单查 2-4s)。
    #    修复103: probe_vdiv 0.2→0.05 (0.2 大档对小信号 PAVA '****' 且永久
    #    死锁, 实机 15V/20V 点全 None 根因; 小档实测无持久失效)。
    #    粗测后加 0.2s 稳定延时; measure_multi 内部对 None 读数重试 5×0.5s 兜底
    point_steps.append(_action('scope', 'auto_scale_fast',
                               {'channel': channel, 'probe_vdiv': 0.05}))
    point_steps.append(_delay(0.2))
    point_steps.append(_action('scope', 'measure_multi', {
        'channels': [
            {'channel': channel, 'param': 'vpp'},
            {'channel': channel, 'param': 'vrms'},
            {'channel': channel, 'param': 'freq'},
        ]}, bind={'vpp': 'ch%d_vpp' % channel,
                  'vrms': 'ch%d_vrms' % channel,
                  'freq': 'ch%d_freq' % channel}))
    # 5. 负载回读 (旧循环 vout = 负载端电压, 非效率场景不用万用表)
    #    实机验证: bind 变量名曾误写 v_load/i_load 而记录引用 {{load_v}}/{{load_i}}
    #    (变量从未绑定 → vout/v_load 全 None), 对齐效率配方命名 load_v/load_i。
    point_steps.append(_action('load', 'measure', {},
                               bind={'load_v': 'load_v', 'load_i': 'load_i'}))
    # 6. 冻结波形 + 截图 (bind screenshot)
    #    hold_s: STOP 冻结后波形已静止, 截图随时可抓 (旧循环 STOP 后仅 0.5s),
    #    5.0→1.0 (修复100) → 0.5 (修复102, 对齐旧循环实证值)
    point_steps.append(_action('scope', 'freeze_capture',
                               {'channel': channel, 'hold_s': 0.5},
                               bind={'screenshot': 'screenshot'}))
    # 7. 记录 (fields 对照 _sample_point 返回键: ac_v/ac_f/pd_v/cur/vout/vpp/vrms/
    #    freq/v_load/i_load/screenshot; n/timestamp 自动补, auto_vdiv/clipped/valid
    #    无法表达)
    point_steps.append(_record('ripple', {
        'ac_v': '{{vf}}', 'ac_f': '{{f}}', 'pd_v': '{{pdv}}', 'cur': '{{cur}}',
        'mode': 'PD' if use_pd else '适配器',
        'vout': '{{load_v}}', 'vpp': '{{vpp}}', 'vrms': '{{vrms}}', 'freq': '{{freq}}',
        'v_load': '{{load_v}}', 'i_load': '{{load_i}}', 'screenshot': '{{screenshot}}',
    }))

    # 组边界体 (修复102: AC 切换只在此处, 组内点不再重复 — 旧结构每点白等 2.2s)
    group_steps = [
        _action('load', 'output_off', {}),
        _delay(0.2),
        _action('ac', 'set_vf', {'v': '{{vf}}', 'f': '{{f}}'}),
        _delay(1.5),  # 等待充电器输入稳定 (旧循环 1.5s)
        _action('ac', 'output_on', {}),
        _delay(0.5),
        _sweep(['pdv', 'cur'], inner_values, point_steps),
    ]

    steps = []
    steps.extend(_proto_step(config))
    steps.extend(_scope_prep_steps(channel, coupling, scale,
                                   _DEF_RIPPLE_TIMEBASE, edge='rise'))
    steps.extend(_ripple_prep_steps(channel))
    steps.append(_sweep(['vf', 'f'], group_rows, group_steps))
    steps.extend(_cleanup_steps())
    return steps


# ============================================================
# 动态响应配方
# ============================================================
def build_dynamic_recipe(config):
    """构建动态响应测试配方 (镜像 test_engine._dynamic_test_loop)。

    config 键 (对齐 bp_test.api_run_dynamic 解析后的 config):
      vf_groups, pd_v_list, test_currents {pdv: (cur_low, cur_high)}, use_pd,
      fast_charge_protocol(proto), freq_hz, duty_pct, slew_a_per_us, cycles,
      scope_channel, scope_scale, scope_bandwidth, scope_timebase, scope_trigger,
      settle_time, screenshot。

    点矩阵: 每点 = vf × (pdv 的跳变对); PD 模式 pdv 非 None, 适配器模式 pdv 空串 ''。
    每点流程: (组边界 AC 设压→输出)→PD 诱骗→load.set_current→load.dynamic(low,high,
    freq,duty)→settle→scope.arm_wait(bind)→scope.measure_multi(vpp/vmax/vmin,
    bind)→record(dynamic)→load.stop_dynamic。

    修复102 (提速): 双层 sweep — 外层 [vf,f] 组边界切 AC (旧循环语义),
    内层 [pdv,cur_low,cur_high] 组内点不再重复 AC + 组边界 AC 后 settle 2.0→1.0s
    (组内首点 wait_until 电压达标 / 动态触发后 settle 2.0s 兜底充电器建立)。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. 垂直两阶段自适应 (_dyn_coarse_probe 极性探测/削波放大 + _dyn_setup_vertical
         VDIV/OFST 居中 + OFST 回读) 无法表达 — 垂直档位/偏置依赖示波器面板或
         前序状态, 是本配方与旧循环差异最大处, 实机需人工确认波形未削波。
      2. 触发电平 = 粗测中点 (对齐旧循环 _trig_level=(vmax_c+vmin_c)/2):
         dyn_vertical 动作内部完成粗测并返回 midpoint 读数, 配方绑定传入
         arm_wait。实机验证 vout*0.95 推导在跌落幅度小时电平落在谷底之下
         (20V 点 dip 谷底 19.0V > 电平 18.9V) 永不触发, 已废弃。
         周期数 cycles>1 时取 Vmin 最大那次 (修复93) 无法表达, 配方只采 1 次。
      3. 测量前 MEAS 系统配置 (MEAS ON / SIMP / PKPK/MAX/MIN ITEM) 无法表达,
         measure_multi 直读 PAVA; dyn_vertical 粗测前会 MEAS OFF (对齐旧循环
         _prepare_scope_once 干净状态, 避免上一点 SIMP 遗留致 PAVA 超时);
         Vmax-Vmin 有效性校验 (100~5000mV)、recovery_time/duration/valid
         字段无法表达。
      4. PD 协商失败记录失败点并在循环结束重试 (含 AC 重切+强协商) 无法表达;
         PD 同电压(±0.5V)跳过协商已对齐旧循环 (pd.set_voltage 默认 force=False
         → 驱动层 skip-if-same)。
      5. 示波器恢复 (setup_channel 回 AUTO) 无法表达 — freeze_capture 内部已含
         AUTO 恢复, 覆盖此语义。
      6. 截图在动态运行期间同步抓取 (旧循环 SINGLE 冻结后抓), freeze_capture
         语义近似。
    """
    use_pd = bool(config.get('use_pd', False))
    vf_groups = _norm_vf_groups(config.get('vf_groups', []))
    test_currents = config.get('test_currents', {}) or {}
    channel = int(config.get('scope_channel', _DEF_CHANNEL) or _DEF_CHANNEL)
    try:
        scale = float(config.get('scope_scale', _DEF_DYN_SCALE))
    except (TypeError, ValueError):
        scale = _DEF_DYN_SCALE
    try:
        timebase = float(config.get('scope_timebase', _DEF_DYN_TIMEBASE))
    except (TypeError, ValueError):
        timebase = _DEF_DYN_TIMEBASE
    try:
        freq_hz = float(config.get('freq_hz', 100))
    except (TypeError, ValueError):
        freq_hz = 100.0
    try:
        duty_pct = float(config.get('duty_pct', 50))
    except (TypeError, ValueError):
        duty_pct = 50.0
    slew = config.get('slew_a_per_us', 0.1)
    try:
        slew = float(slew) if slew is not None else None
    except (TypeError, ValueError):
        slew = 0.1
    settle = float(config.get('settle_time', _DEF_DYN_SETTLE))

    # 点矩阵 (修复102: 双层 sweep — 外层 [vf,f] 组边界, 内层 [pdv,cur_low,cur_high])
    if use_pd:
        pd_v_list = [p for p in config.get('pd_v_list', []) if p is not None]
        inner_values = []
        for pd_v in pd_v_list:
            pair = test_currents.get(pd_v, (0, 0))
            inner_values.append([pd_v, float(pair[0]), float(pair[1])])
    else:
        pair = test_currents.get(None, (0, 0))
        inner_values = [['', float(pair[0]), float(pair[1])]]
    if not inner_values:
        raise ValueError('动态点矩阵为空 (test_currents 无跳变对), 无法构建配方')
    group_rows = [[v, f] for _grp_no, v, f in vf_groups]

    point_steps = []
    if use_pd:
        # 2. PD 诱骗 (对齐: 卸载→切压→电压验证 20% 偏差近似为 wait_until ~=)
        point_steps.append(_action('load', 'set_current', {'current': 0}))
        point_steps.append(_action('pd', 'set_voltage', {'v': '{{pdv}}'}))
        point_steps.append(_delay(0.2))
        point_steps.append(_wait_until('load.voltage', '~=', '{{pdv}}', tol=1.0, timeout=15.0))
    # 3. 负载: 设流 → 动态模式 (含 set_output(True)+trigger, 对齐旧循环顺序)
    point_steps.append(_action('load', 'set_current', {'current': '{{cur_low}}'}))
    point_steps.append(_action('load', 'dynamic', {
        'low_a': '{{cur_low}}', 'high_a': '{{cur_high}}',
        'freq': freq_hz, 'duty': duty_pct}))
    point_steps.append(_delay(settle))  # 触发后 settle (对齐旧循环 sleep(settle_time))
    # 4. 负载回读 Vout (旧循环 _read_vout_load; 垂直居中依赖 Vout 见差异1)
    point_steps.append(_action('load', 'measure', {}, bind={'vout': 'load_v'}))
    # 4.5 触发电平: 由 dyn_vertical 返回的粗测中点读数 midpoint 绑定
    #     (对齐旧循环 _trig_level=(vmax_c+vmin_c)/2; 粗测失败回退 vout)。
    #     实机验证 vout*0.95 推导在跌落幅度小时电平落在谷底之下
    #     (20V 点 dip 谷底 19.0V > 电平 18.9V) → 触发恒不命中。
    # 4.6 垂直定位 (旧循环每点两阶段自适应 _dyn_coarse_probe→_dyn_setup_vertical:
    #     粗测找信号 + OFST=-(vmax+vmin)/2 居中 + 回读确认; 配方语言无法表达
    #     先测后设的条件分支, 封装为 scope.dyn_vertical 引擎动作)。
    #     实机验证: 不定位时 OFST=0 屏窗 ±2V, 20V 档信号离屏 40 格,
    #     PAVA 读数是垃圾值 → 动态测量恒 None)
    point_steps.append(_action('scope', 'dyn_vertical',
                               {'channel': channel, 'vout': '{{vout}}'},
                               bind={'trig_level': 'midpoint'}))
    # 5. SINGLE 布防等待触发 (bind triggered; edge=fall 对齐旧循环下降沿)
    point_steps.append(_action('scope', 'arm_wait',
                               {'channel': channel, 'edge': 'fall',
                                'level': '{{trig_level}}', 'timeout': 10.0},
                               bind={'triggered': 'triggered'}))
    # 6. 测量系统配置 + 测量 vpp/vmax/vmin (bind)
    #    实机验证: 不先 setup_dynamic_measurements 时 MEAS 项未装载,
    #    get_measurement 恒 None (5 点全 None 根因)
    point_steps.append(_action('scope', 'setup_measurements', {'channel': channel}))
    point_steps.append(_action('scope', 'measure_multi', {
        'channels': [
            {'channel': channel, 'param': 'vpp'},
            {'channel': channel, 'param': 'vmax'},
            {'channel': channel, 'param': 'vmin'},
        ]}, bind={'vpp': 'ch%d_vpp' % channel,
                  'vmax': 'ch%d_vmax' % channel,
                  'vmin': 'ch%d_vmin' % channel}))
    # 7. 冻结波形 + 截图 (动态运行期间, 先于 stop_dynamic)
    point_steps.append(_action('scope', 'freeze_capture',
                               {'channel': channel, 'hold_s': 0.0},
                               bind={'screenshot': 'screenshot'}))
    # 8. 记录 (fields 对照旧循环 record 键: ac_v/ac_f/pd_v/mode/cur_low/cur_high/
    #    freq_hz/duty_pct/slew/vout/vpp/vmax/vmin/recovery_time/screenshot;
    #    n/timestamp 自动补, duration/valid 无法表达)
    point_steps.append(_record('dynamic', {
        'ac_v': '{{vf}}', 'ac_f': '{{f}}', 'pd_v': '{{pdv}}',
        'mode': 'PD' if use_pd else '适配器',
        'cur_low': '{{cur_low}}', 'cur_high': '{{cur_high}}',
        'freq_hz': freq_hz, 'duty_pct': duty_pct, 'slew': slew,
        'vout': '{{vout}}', 'vpp': '{{vpp}}', 'vmax': '{{vmax}}', 'vmin': '{{vmin}}',
        'recovery_time': None, 'screenshot': '{{screenshot}}',
    }))
    # 9. 停止动态负载 (对齐旧循环 stop_dynamic_mode)
    point_steps.append(_action('load', 'stop_dynamic', {}))

    # 组边界体 (修复102: AC 切换只在此处, 组内点不再重复 — 旧结构每点白等 2.8s;
    # AC on 后 1.0s (原 settle 2.0): 充电器建立由组内首点 wait_until (PD 模式)
    # 或动态触发后 settle 2.0s (适配器模式) 兜底)
    group_steps = [
        _action('load', 'output_off', {}),
        _delay(0.3),
        _action('ac', 'set_vf', {'v': '{{vf}}', 'f': '{{f}}'}),
        _delay(0.5),  # 等待充电器输入稳定
        _action('ac', 'output_on', {}),
        _delay(1.0),
        _sweep(['pdv', 'cur_low', 'cur_high'], inner_values, point_steps),
    ]

    steps = []
    steps.extend(_proto_step(config))
    steps.extend(_scope_prep_steps(channel, 'DC', scale, timebase, edge='fall'))
    steps.append(_sweep(['vf', 'f'], group_rows, group_steps))
    steps.extend(_cleanup_steps())
    return steps
