# -*- coding: utf-8 -*-
"""官方配方库: 波形测试四配方 — 原边Vds / 副边Vds / ZVS / CS (纯函数, 无硬件依赖)。

配方输出为自由组合步骤序列 (与 ``bp_test._fc_validate_steps`` / ``test_engine._fc_run_steps``
契约一致), 由自由组合引擎执行。本模块只定义纯函数, 不 import 包内其它子模块;
``src/core/test_recipes/__init__.py`` 包骨架为延迟 import, 本模块可直接被独立 import。

配方逐一镜像旧循环 (``test_engine._run_vds_test`` / ``_zvs_test_loop`` /
``_cs_test_loop``) 的流程与记录键 (fields 对照旧循环 append 键, n/timestamp 由引擎自动补)。
配方语言无法表达的控制流 (条件分支 / 削顶判定 / 失败点重试 / 驱动私有操作) 在各构建
函数 docstring 的「与旧循环差异」中标注, 供实机验证对比。

变量命名约定 (包级契约):
  AC 组 (ac_groups / ac_v+ac_f) -> vf / f;  pd_v_list -> pdv (适配器模式空串 '');
  负载点电流 -> cur;  use_pd -> use_pd;  rated_current -> rated_current (配方不直接使用);
  其余参数按旧循环 config 键名直用 (scope.ch_map / scale / attn / timebase / coupling)。

点矩阵:
  Vds (原边/副边) = pd_v_list × load_points, AC 为固定单点 (ac_v/ac_f, 同旧循环);
  ZVS / CS     = ac_groups × pd_v_list × load_points (旧循环三层嵌套, 配方扁平化为行)。
"""

from src.domain.test_case_configs import parse_test_case_config

# 显示端档位 1-2-5 序列 (旧循环 _vds_prescan 的 _disp_steps; ADC 端上限 10V/div =>
# 显示端上限 10×ATTN, 见 build_primary_vds_recipe)
_DISP_STEPS = [1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0, 5000.0]

# 设点时序 (旧循环 _setup_ac_pd_load: 关负载 0.3s → AC 设压 0.5s → 输出建立 settle →
# PD 切压 2.0s → 负载设流 → 输出开启 settle; 波形三循环统一传 settle=2.0)
_DEF_LOAD_OFF_SLEEP = 0.3
_DEF_AC_SET_SLEEP = 0.5
_DEF_SETTLE = 2.0

# 各测试默认值 (对齐旧循环 / bp_test.api_run_* 解析后的 config)
_DEF_AC_V = 264.0
_DEF_AC_F = 50.0
_DEF_SCALE_PRIMARY = 200.0     # 原边等效 200V/div (100x 差分探头)
_DEF_SCALE_SECONDARY = 20.0    # 副边等效 20V/div (10x 探头)
_DEF_ATTN_PRIMARY = 100.0
_DEF_ATTN_SECONDARY = 10.0
_DEF_TIMEBASE = 0.01
_DEF_COUPLING = 'DC'
_DEF_ZVS_AC_GROUPS = [(115, 60, 'ZVS禁用'), (230, 50, 'ZVS启用')]
_ZVS_CH_LABELS = {1: '原边Vds', 2: '副边整流Vds', 3: '副边整流Vgs'}


# ============================================================
# 步骤构造助手
# ============================================================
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


def _record(test_type, fields):
    return {'type': 'record', 'test_type': test_type, 'fields': fields}


def _sweep(var_or_vars, values, steps, break_when=None):
    """构造 sweep 步骤: 传 str 为单变量 (var) 形式, 传 list 为多变量 (vars) 形式。
    break_when 命中即终止整个扫描 (引擎 _fc_run_sweep 语义)。"""
    step = {'type': 'sweep', 'values': values, 'steps': steps}
    if isinstance(var_or_vars, (list, tuple)):
        step['vars'] = list(var_or_vars)
    else:
        step['var'] = var_or_vars
    if break_when:
        step['break_when'] = break_when
    return step


# ============================================================
# config 归一化助手
# ============================================================
def _norm_load_points(config):
    """归一化 load_points 为 [(label, float cur), ...]; 旧循环 (label, current) 二元组。
    非法元素丢弃; 全空抛 ValueError (对齐 api_run_* 的 400 校验)。"""
    out = []
    for item in config.get('load_points', []) or []:
        try:
            out.append((str(item[0]), float(item[1])))
        except (TypeError, ValueError, IndexError):
            continue
    if not out:
        raise ValueError('load_points 为空或全部非法, 无法构建配方')
    return out


def _norm_pd_list(config, use_pd):
    """归一化 pd_v_list。PD 模式: 全部非 None (与效率配方同约束, 配方无法按行跳过
    None 档位); 适配器模式: 单列空串 '' 行 (运行时绑定 None)。"""
    if use_pd:
        pd_v_list = [p for p in config.get('pd_v_list', []) if p is not None]
        if not pd_v_list:
            raise ValueError('PD 模式: pd_v_list 全为 None, 无法构建配方')
        return [float(p) for p in pd_v_list]
    return [None]


def _norm_ac_groups(config, default):
    """归一化 ac_groups 为 [(float v, float f)]。备注 note (如 'ZVS禁用') 为字符串,
    sweep 值仅限数字/空串, 无法随行传入, 记录 'note' 键为 None (见各构建函数)。
    键缺失用默认组 (对齐旧循环 cfg.get 默认); 显式空/全非法抛 ValueError
    (点矩阵为空, 同效率配方约束)。"""
    groups = config.get('ac_groups')
    if groups is None:
        groups = default
    out = []
    for item in groups:
        try:
            out.append((float(item[0]), float(item[1])))
        except (TypeError, ValueError, IndexError):
            continue
    if not out:
        raise ValueError('ac_groups 为空或全部非法, 无法构建配方')
    return out


def _point_setup_steps(use_pd):
    """每点 AC→PD→负载设点 (镜像 _setup_ac_pd_load: 关负载→AC 设压输出→PD 切压→
    负载设流开输出, settle 统一 2.0s)。

    与旧循环差异: cur==0 的负载点旧循环 set_output(False), 配方统一 output_on +
    delay (CC 0A 与空载断开语义等价); 负载端 Vout 基准回读 (读后未使用) 省略。
    """
    steps = [
        _action('load', 'output_off', {}),
        _delay(_DEF_LOAD_OFF_SLEEP),
        _action('ac', 'set_vf', {'v': '{{vf}}', 'f': '{{f}}'}),
        _delay(_DEF_AC_SET_SLEEP),
        _action('ac', 'output_on', {}),
        _delay(_DEF_SETTLE),
    ]
    if use_pd:
        steps.append(_action('pd', 'set_voltage', {'v': '{{pdv}}'}))
        steps.append(_delay(_DEF_SETTLE))
    steps.append(_action('load', 'set_current', {'current': '{{cur}}'}))
    steps.append(_action('load', 'output_on', {}))
    steps.append(_delay(_DEF_SETTLE))
    return steps


def _cleanup_steps():
    """收尾清理 (对齐 _test_cleanup 的负载/AC 部分: 归零电流→关负载→关AC)。

    与旧循环差异: PD 软件状态清理 (_pdm_ready/_pdos/_voltage 等) 与健康检查恢复
    (pause/resume_health_check) 为引擎/驱动私有操作, 配方语言无法表达; 按旧循环注释
    不调用 pd.reset()/disconnect() 避免触发 CC disconnect (由自由组合引擎的
    _fc_uses_pd 统一处理 PD 连接与健康检查暂停/恢复)。
    """
    return [
        _action('load', 'set_current', {'current': 0}),
        _action('load', 'output_off', {}),
        _action('ac', 'output_off', {}),
    ]


def _vds_record_fields(kind, use_pd, attn):
    """Vds 记录 fields, 对照旧循环 append 键:
    n/mode/ac_v/ac_f/pd_v/type/load_current/attn/scale/clipped/trig_level/vmax_pre/
    vmax/triggered/valid/screenshot/timestamp (n/timestamp 自动补)。

    与旧循环差异: 'type' (负载点标签, 如 满载/空载) 为字符串, sweep 值仅限数字/空串
    无法随行传入 → None; 'clipped' 削顶判定无法表达 → None; 'valid' 无失败分支恒 True
    (旧循环触发失败时记 valid=False 行后 continue)。
    """
    return {
        'mode': 'PD' if use_pd else '适配器',
        'ac_v': '{{vf}}', 'ac_f': '{{f}}', 'pd_v': '{{pdv}}',
        'type': None, 'load_current': '{{cur}}',
        'attn': attn, 'scale': '{{vdiv}}', 'clipped': '{{clipped}}',
        'trig_level': '{{trig_level}}', 'vmax_pre': '{{vmax_pre}}',
        'vmax': '{{vmax}}', 'triggered': '{{triggered}}',
        'valid': True, 'screenshot': '{{screenshot}}',
    }


def _vds_point_steps(channel, coupling, scale, attn, timebase, screenshot, use_pd):
    """单点流程: 设点 → 档位预扫描 (初始档 + 1-2-5 序列逃离) → AUTO 读 vmax 定触发
    阈值 → SINGLE 布防 (arm_wait) → 读 vmax → 截图 (镜像 _run_vds_test 每点)。

    档位预扫描与旧循环差异 (配方语言无法表达):
      1. 削顶判定 (scope.check_clipping) 无 judge 源/动作白名单可表达 — 逃离截止
         以 sweep(档位表, break_when={'var': 'clipped', 'value': False}) 表达:
         clipped 由运行侧提供 (0=未削顶 停档 / 1=削顶 继续放大), 未提供 (None) 时
         bool(None)==bool(False) 命中 → 停在配置档位 (旧循环典型路径, 削顶才放大)。
      2. 测量项配置 (add_measurement / MEAS:SIMP / ITEM MAX) 与 AUTO 触发模式设置
         无法表达 — measure_multi 直读 PAVA, 依赖驱动/示波器测量系统已有配置;
         预扫描阶段显式上升沿触发 (setup_trigger edge='rise') 无法表达, 采集阶段
         arm_wait edge='rise' 覆盖。
      3. 预扫描 USB 满载 EMI 重试 (等 *IDN? 恢复后重读 MAX) 无法表达。
      4. 触发阈值递减重试 (70%→55%→40%, _retry_point 3 次) 无法表达 — 统一
         trig_level = vmax_pre × 0.70 单次布防; 触发超时时 triggered=0 仍记录。
      5. 实际衰减比读取 (get_attenuation) 无法表达 — 用配置 attn 计算 ADC 上限
         (10×ATTN), 记录 attn 取配置值 (现场固定探头时与实测一致)。
    """
    steps = []
    steps.extend(_point_setup_steps(use_pd))
    # ---- 档位预扫描: 初始档 (配置 scale) + 时基 ----
    steps.append(_action('scope', 'setup_channel',
                         {'channel': channel, 'scale': scale, 'offset': 0,
                          'coupling': coupling}))
    steps.append(_action('scope', 'set_timebase', {'channel': channel, 'tdiv': timebase}))
    steps.append(_delay(0.5))
    # ---- 逃离截止: 1-2-5 序列逐档放大 (ADC 上限 10×ATTN, 同旧循环 steps 过滤) ----
    escape_vals = [scale] + [s for s in _DISP_STEPS
                             if s > scale * 1.05 and s <= 10.0 * attn]
    steps.append(_sweep('vdiv', escape_vals, [
        _action('scope', 'setup_channel', {'channel': channel, 'scale': '{{vdiv}}',
                                           'offset': 0, 'coupling': coupling}),
        _delay(0.5),
        _action('scope', 'check_clipping', {'channel': channel}, bind={'clipped': 'clipped'}),
    ], break_when={'var': 'clipped', 'value': False}))
    # ---- AUTO 读 vmax 定触发阈值 (旧循环预扫描 get_measurement → vmax_pre) ----
    steps.append(_action('scope', 'measure_multi', {
        'channels': [{'channel': channel, 'param': 'vmax'}],
    }, bind={'vmax_pre': 'ch%d_vmax' % channel}))
    steps.append(_compute('trig_level', 'vmax_pre*0.70'))
    # ---- SINGLE 布防: setup_trigger(level) + SINGLE + wait_triggered (8s) ----
    steps.append(_action('scope', 'arm_wait', {'channel': channel, 'edge': 'rise',
                                               'level': '{{trig_level}}',
                                               'timeout': 8.0},
                         bind={'triggered': 'triggered'}))
    # ---- 冻结波形读 vmax (SINGLE 已冻结, 旧循环 _attempt 内 get_measurement) ----
    steps.append(_action('scope', 'measure_multi', {
        'channels': [{'channel': channel, 'param': 'vmax'}],
    }, bind={'vmax': 'ch%d_vmax' % channel}))
    # ---- 截图 + 恢复 AUTO (旧循环: 截后 set_trigger_mode('AUTO')) ----
    if screenshot:
        steps.append(_action('scope', 'freeze_capture', {'channel': channel, 'hold_s': 0.0},
                             bind={'screenshot': 'screenshot'}))
    return steps


# ============================================================
# 原边 / 副边 Vds 配方
# ============================================================
def _build_vds_recipe(config, kind):
    """Vds 通用构建器 (kind: 'primary' | 'secondary').

    config 键 (对齐 bp_test._run_vds_route 解析后的 config):
      use_pd, pd_v_list, load_points [(label, cur)], ac_v (默认 264), ac_f (默认 50),
      screenshot (默认 True), scope {ch_map: {vds}, scale (原边 200/副边 20),
      attn (原边 100/副边 10), timebase, coupling}。

    点矩阵: PD 模式 = pd_v_list × load_points (AC 固定单点, 同旧循环 ac_v/ac_f 不随
    点变); 适配器模式 = load_points, pdv 列空串 ''。每点流程见 _vds_point_steps。
    """
    use_pd = bool(config.get('use_pd', False))
    pd_v_list = _norm_pd_list(config, use_pd)
    load_points = _norm_load_points(config)
    ac_v = float(config.get('ac_v', _DEF_AC_V))
    ac_f = float(config.get('ac_f', _DEF_AC_F))
    screenshot = bool(config.get('screenshot', True))
    scope_cfg = config.get('scope') or {}
    ch_map = scope_cfg.get('ch_map') or {}
    channel = int(ch_map.get('vds', 1) or 1)
    def_scale = _DEF_SCALE_PRIMARY if kind == 'primary' else _DEF_SCALE_SECONDARY
    def_attn = _DEF_ATTN_PRIMARY if kind == 'primary' else _DEF_ATTN_SECONDARY
    scale = float(scope_cfg.get('scale', def_scale) or def_scale)
    attn = float(scope_cfg.get('attn', def_attn) or def_attn)
    timebase = float(scope_cfg.get('timebase', _DEF_TIMEBASE) or _DEF_TIMEBASE)
    coupling = str(scope_cfg.get('coupling', _DEF_COUPLING) or _DEF_COUPLING)
    test_type = 'primary_vds' if kind == 'primary' else 'secondary_vds'

    rows = []
    for pdv in pd_v_list:
        for _label, cur in load_points:
            rows.append([ac_v, ac_f, (pdv if use_pd else ''), cur])

    point_steps = _vds_point_steps(channel, coupling, scale, attn, timebase,
                                   screenshot, use_pd)
    point_steps.append(_record(test_type, _vds_record_fields(kind, use_pd, attn)))

    return [_sweep(['vf', 'f', 'pdv', 'cur'], rows, point_steps)] + _cleanup_steps()


def build_primary_vds_recipe(config):
    """构建原边 Vds 配方 (镜像 test_engine._run_vds_test, kind='primary')。"""
    return _build_vds_recipe(config, 'primary')


def build_secondary_vds_recipe(config):
    """构建副边 Vds 配方 (镜像 test_engine._run_vds_test, kind='secondary')。"""
    return _build_vds_recipe(config, 'secondary')


# ============================================================
# ZVS 配方
# ============================================================
def build_zvs_recipe(config):
    """构建 ZVS 波形测试配方 (镜像 test_engine._zvs_test_loop)。

    config 键 (对齐 bp_test.api_run_zvs 解析后的 config):
      use_pd, pd_v_list, load_points [(label, cur)], ac_groups [(v, f, note)]
      (默认 [(115,60,'ZVS禁用'), (230,50,'ZVS启用')]), screenshot (默认 True),
      scope {ch_map: {pvds/svds/svgs}} (默认 1/2/3)。

    点矩阵: ac_groups × pd_v_list × load_points (PD 模式), ac_groups × load_points
    (适配器模式)。每点流程: 设点 → autoset → 三通道测 MAX (add→wait→read, 物理通道
    经 ch_map 映射到逻辑通道 ch1/2/3 记录键) → 截图。

    与旧循环差异 (配方语言无法表达, 实机验证时对比):
      1. _scope_clear_all (清测量/残留波形) 无法表达, 以 autoset 近似。
      2. autoset(timeout=6.0) 无超时参数, 走驱动默认。
      3. _apply_scope_cfg (前端示波器参数下发) 无法表达, 依赖示波器面板状态。
      4. add_measurement(ch, 'vmax') ×3 无法表达, 以 measure_multi 先请求后读取
         近似 (测量项建立→等 1.5s→读值); 读数失败单项为 None 不中断。
      5. 截图时序: 旧循环 AUTO 滚动态直接 scope_get_screenshot, 配方同用
         'screenshot' 动作 (文件名/目录固定 freecombo 前缀, 记录键不变)。
      6. 记录 'note' (AC 组备注) 与 'type' (负载点标签) 为字符串, sweep 值仅限
         数字/空串无法随行传入 → None; 通道标签 ch1/2/3_label 为常量。
    """
    use_pd = bool(config.get('use_pd', False))
    pd_v_list = _norm_pd_list(config, use_pd)
    load_points = _norm_load_points(config)
    ac_groups = _norm_ac_groups(config, _DEF_ZVS_AC_GROUPS)
    screenshot = bool(config.get('screenshot', True))
    ch_map = (config.get('scope') or {}).get('ch_map') or {}
    ch_pvds = int(ch_map.get('pvds', 1) or 1)
    ch_svds = int(ch_map.get('svds', 2) or 2)
    ch_svgs = int(ch_map.get('svgs', 3) or 3)

    rows = []
    for ac_v, ac_f in ac_groups:
        for pdv in pd_v_list:
            for _label, cur in load_points:
                rows.append([ac_v, ac_f, (pdv if use_pd else ''), cur])

    point_steps = []
    point_steps.extend(_point_setup_steps(use_pd))
    # 清测量 + autoset (旧循环 _scope_clear_all → autoset(timeout=6.0), 差异见上)
    point_steps.append(_action('scope', 'autoset', {}))
    point_steps.append(_delay(0.3))
    # 三通道 vmax: 先请求 (等效 add_measurement) → 等波形稳定 1.5s → 读值
    _zvs_chs = [{'channel': ch, 'param': 'vmax'} for ch in (ch_pvds, ch_svds, ch_svgs)]
    point_steps.append(_action('scope', 'measure_multi', {'channels': _zvs_chs}))
    point_steps.append(_delay(1.5))
    point_steps.append(_action('scope', 'measure_multi', {'channels': _zvs_chs},
                               bind={'ch1_vmax': 'ch%d_vmax' % ch_pvds,
                                     'ch2_vmax': 'ch%d_vmax' % ch_svds,
                                     'ch3_vmax': 'ch%d_vmax' % ch_svgs}))
    if screenshot:
        point_steps.append(_action('scope', 'screenshot', {'channel': ch_pvds},
                                   bind={'screenshot': 'screenshot'}))
    # 记录 (fields 对照旧循环 append 键: n/mode/ac_v/ac_f/note/pd_v/type/load_current/
    # ch1_label/ch1_vmax/ch2_label/ch2_vmax/ch3_label/ch3_vmax/screenshot/timestamp)
    point_steps.append(_record('zvs', {
        'mode': 'PD' if use_pd else '适配器',
        'ac_v': '{{vf}}', 'ac_f': '{{f}}',
        'note': None, 'pd_v': '{{pdv}}',
        'type': None, 'load_current': '{{cur}}',
        'ch1_label': _ZVS_CH_LABELS[1], 'ch1_vmax': '{{ch1_vmax}}',
        'ch2_label': _ZVS_CH_LABELS[2], 'ch2_vmax': '{{ch2_vmax}}',
        'ch3_label': _ZVS_CH_LABELS[3], 'ch3_vmax': '{{ch3_vmax}}',
        'screenshot': '{{screenshot}}',
    }))

    return [_sweep(['vf', 'f', 'pdv', 'cur'], rows, point_steps)] + _cleanup_steps()


# ============================================================
# CS 配方
# ============================================================
def build_cs_recipe(config):
    """每个输入和协议电压只测额定电流，并显示 CS 通道的最大值。"""
    config = parse_test_case_config('cs', config)
    use_pd = config['use_pd']
    scope_cfg = config['scope']
    channel = scope_cfg['ch_map']['cs']
    rows = [[ac_v, ac_f, pdv if use_pd else '', config['rated_current']]
            for ac_v, ac_f, _note in config['ac_groups'] for pdv in config['pd_v_list']]

    point_steps = []
    point_steps.extend(_point_setup_steps(use_pd))
    point_steps.append(_action('scope', 'setup_channel',
                               {'channel': channel, 'scale': scope_cfg['scale'], 'offset': scope_cfg.get('offset', 0),
                                'coupling': scope_cfg['coupling'], 'bandwidth': scope_cfg['bandwidth']}))
    point_steps.append(_action('scope', 'set_timebase', {'channel': channel, 'tdiv': scope_cfg['timebase']}))
    point_steps.append(_action('scope', 'setup_max_display', {'channel': channel}))
    point_steps.append(_action('scope', 'setup_trigger', {
        'channel': channel, 'edge': scope_cfg.get('trigger_edge', 'RISE'), 'level': 0}))
    point_steps.append(_action('scope', 'set_trigger_mode', {'mode': scope_cfg['trigger']}))
    point_steps.append(_delay(1.5))
    point_steps.append(_action('scope', 'measure', {'channel': channel, 'param': 'vmax'}, bind={'vmax': 'vmax'}))
    if config['screenshot']:
        point_steps.append(_action('scope', 'screenshot', {'channel': channel},
                                   bind={'screenshot': 'screenshot'}))
    # 记录 (fields 对照旧循环 append 键: n/mode/ac_v/ac_f/pd_v/type/load_current/
    # scale/vmax/screenshot/timestamp)
    point_steps.append(_record('cs', {
        'mode': 'PD' if use_pd else '适配器',
        'ac_v': '{{vf}}', 'ac_f': '{{f}}', 'pd_v': '{{pdv}}',
        'type': '满载', 'load_current': '{{cur}}',
        'scale': scope_cfg['scale'], 'vmax': '{{vmax}}', 'screenshot': '{{screenshot}}',
    }))

    return [_sweep(['vf', 'f', 'pdv', 'cur'], rows, point_steps)] + _cleanup_steps()
