# -*- coding: utf-8 -*-
"""
AI 波形分析会话 — 工具参数安全校验 (修复166)

纯函数, 与仪器无关, 可单测。职责:
  1. 工具名/动作白名单: 会话只允许执行已知工具, 参数逐字段校验类型与范围;
  2. 会话包络: AI 生成的电流/电压不得超出会话开始时声明的上限
     (防 DUT 过热/超压), 超限直接拒绝并把原因返回给 agent 重新规划。
关键参数一律具体数值, 不使用 {{模板}} (模板在运行期解析会绕过静态校验)。
"""

import json

from src.core import attachments

# 允许 AI 调用的工具 (执行层入口, 与 waveform_session 的工具实现一一对应)
ALLOWED_TOOLS = frozenset({
    'scope_setup',          # 配置示波器通道/时基/触发 (不执行事件)
    'capture_steady',       # 稳态抓取: 武装→延时→冻结→截图→测量
    'capture_event',        # 事件驱动抓取: 武装→事件(pd/ac/load)→wait_until→冻结→截图→测量
    'read_state',           # 读当前仪器状态 (AC/负载/PD/功率计/万用表)
    'measure_working_point',  # 辅助测试: 设 AC/负载工作点→稳定→读电压/电流/功率
    'measure_sweep',        # 辅助测试: 按 AC电压×负载电流 网格逐点测 (负载扫描)
    'session_report',       # 汇总本次会话全部捕获生成调测小结 (只读)
    'scenario',             # 场景存取: save/list/load 复用本会话配置 (只读文件)
    'make_report',          # 输出: 汇总会话捕获/视觉/结论生成测试报告文件 (沙箱 outputs)
    'save_file',            # 输出: 把处理结果保存为文件 (沙箱 outputs, 扩展名白名单)
    'ask_user',             # 挂起会话向用户要信息 (接线/判据/确认)
})

# 触发边沿/模式枚举
EDGES = frozenset({'rise', 'fall'})
TRIGGER_MODES = frozenset({'SINGLE', 'NORM', 'AUTO'})
COUPLINGS = frozenset({'DC', 'AC', 'GND'})
BANDWIDTHS = frozenset({'20M', 'FULL'})

# 事件类型 (capture_event 的制造事件动作, 与 _FC_INSTRUMENTS 对齐)
EVENT_TYPES = frozenset({
    'pd_set_voltage',   # 参数: v (V)
    'ac_on',            # AC 上电 (先 set_vf 再 output_on)
    'ac_off',           # AC 断电
    'load_set_current', # 负载设流 (可作瞬态源: 设流后负载立即跳变)
    'load_dynamic',     # 负载动态模式: low_a/high_a/freq/duty
    'load_dynamic_stop',  # 停止动态模式
    'load_output_on',   # 负载输入使能 (接线/读数前打开, 配合 load_set_current)
    'load_output_off',  # 负载输入关断
})

# 示波器通道范围
CH_MIN, CH_MAX = 1, 4

# 参数范围硬边界 (与 bp_test._fc_validate_steps / validator.py 对齐的单值边界)
_HARD_BOUNDS = {
    'scale_min': 0.0005,    # V/div (示波器最小档 500µV/div)
    'scale_max': 20.0,      # V/div
    'tdiv_min': 1e-9,       # s/div
    'tdiv_max': 50.0,       # s/div
    'freq_min': 0.1,        # Hz (动态模式)
    'freq_max': 1000.0,     # Hz
    'duty_min': 1.0,        # %
    'duty_max': 99.0,       # %
    'level_min': -500.0,    # V (触发电平)
    'level_max': 500.0,
    'timeout_max': 120.0,   # s (wait_until/捕获)
    'settle_max': 30.0,     # s (事件后留窗口)
    'delay_max': 60.0,      # s (样品间延时)
    'tile_max': 4,          # vision 切分网格上限
}


def _f(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def _num(value, name, lo, hi, errs):
    v = _f(value)
    if v is None:
        errs.append('%s 必须为数字' % name)
        return None
    if v < lo or v > hi:
        errs.append('%s %.4g 超出范围 [%.4g, %.4g]' % (name, v, lo, hi))
        return None
    return v


class Envelope:
    """会话包络: AI 动作不得超过的边界。默认值保守, 会话开始时可覆盖。"""

    def __init__(self, max_load_a=5.0, max_pd_v=28.0, max_ac_v=300.0,
                 max_load_step_a=10.0, max_last_a=0.0):
        self.max_load_a = max_load_a       # 稳态负载电流上限
        self.max_pd_v = max_pd_v           # PD 诱骗电压上限
        self.max_ac_v = max_ac_v           # AC 输出电压上限
        self.max_load_step_a = max_load_step_a  # 动态跳变上限电流
        self.last_a = max_last_a           # 最近一次负载电流 (校验跳变幅度)

    def to_dict(self):
        return {
            'max_load_a': self.max_load_a, 'max_pd_v': self.max_pd_v,
            'max_ac_v': self.max_ac_v, 'max_load_step_a': self.max_load_step_a,
        }


def validate_tool(tool, params, envelope):
    """校验一个工具调用。返回 (ok, err_msg, checked_params)。

    checked_params: 数值字段已做边界检查并四舍五入的参数字典。
    """
    hb = _HARD_BOUNDS
    p = dict(params or {})
    errs = []
    if tool not in ALLOWED_TOOLS:
        return False, '未知工具: %s (可选: %s)' % (tool, '、'.join(sorted(ALLOWED_TOOLS))), p

    # ---- 通用数值边界 ----
    if 'level' in p:
        v = _num(p['level'], '触发电平', hb['level_min'], hb['level_max'], errs)
        if v is not None:
            p['level'] = v
    if 'tile' in p:
        v = _num(p['tile'], '切分网格', 0, hb['tile_max'], errs)
        if v is not None:
            p['tile'] = int(v)
    if 'timeout' in p:
        v = _num(p['timeout'], '超时', 0.5, hb['timeout_max'], errs)
        if v is not None:
            p['timeout'] = v
    if 'hold_s' in p:
        v = _num(p['hold_s'], '冻结等待', 0.1, 10.0, errs)
        if v is not None:
            p['hold_s'] = v

    if tool == 'scope_setup':
        ch = p.get('channels')
        if not isinstance(ch, list) or not (1 <= len(ch) <= 4):
            errs.append('channels 需为 1~4 通道的数组')
        for item in ch or []:
            if not isinstance(item, dict):
                errs.append('通道项必须为对象')
                continue
            c = item.get('ch')
            if not isinstance(c, int) or c < CH_MIN or c > CH_MAX:
                errs.append('通道号需在 %d~%d' % (CH_MIN, CH_MAX))
            if item.get('coupling') and item.get('coupling').upper() not in COUPLINGS:
                errs.append('耦合方式非法: %s' % item.get('coupling'))
            if item.get('bandwidth') and str(item.get('bandwidth')).upper() not in BANDWIDTHS:
                errs.append('带宽限制非法: %s' % item.get('bandwidth'))
            if 'scale' in item and item['scale'] is not None:
                _num(item['scale'], '档位', hb['scale_min'], hb['scale_max'], errs)
            if 'offset' in item and item['offset'] is not None:
                _num(item['offset'], '偏移', -100.0, 100.0, errs)
        if 'timebase' in p:
            _num(p['timebase'], '时基', hb['tdiv_min'], hb['tdiv_max'], errs)
        trg = p.get('trigger')
        if trg is not None:
            if not isinstance(trg, dict):
                errs.append('trigger 必须为对象')
            else:
                if trg.get('mode') and str(trg['mode']).upper() not in TRIGGER_MODES:
                    errs.append('触发模式非法: %s' % trg.get('mode'))
                if trg.get('edge') and str(trg['edge']).lower() not in EDGES:
                    errs.append('触发边沿只能为 rise/fall')

    elif tool == 'capture_steady':
        if p.get('timebase') is not None:
            _num(p['timebase'], '捕获时基', hb['tdiv_min'], hb['tdiv_max'], errs)
        if 'delay_before' in p:
            _num(p['delay_before'], '捕获前延时', 0.0, hb['delay_max'], errs)
        # trigger 参数 (可选, 缺省用当前设置)

    elif tool == 'capture_event':
        evt = p.get('event')
        if evt not in EVENT_TYPES:
            errs.append('事件类型非法: %s (可选: %s)' % (evt, '、'.join(sorted(EVENT_TYPES))))
        if p.get('timebase') is not None:
            _num(p['timebase'], '捕获时基', hb['tdiv_min'], hb['tdiv_max'], errs)
        if 'settle' in p:
            _num(p['settle'], '事件后留窗口', 0.0, hb['settle_max'], errs)
        if 'timeout' not in p:
            p['timeout'] = 15.0
        # ---- 包络检查 (事件参数直接威胁 DUT 工作点) ----
        if evt == 'pd_set_voltage':
            v = _num(p.get('v'), 'PD 电压', 0.0, hb['level_max'], errs)
            if v is not None:
                if v > envelope.max_pd_v:
                    errs.append('PD 电压 %.1fV 超出会话包络 %dV' % (v, envelope.max_pd_v))
                p['v'] = v
        elif evt == 'ac_on':
            v = _num(p.get('v', 230.0), 'AC 电压', 0.0, 300.0, errs)
            if v is not None:
                if v > envelope.max_ac_v:
                    errs.append('AC 电压 %.1fV 超出会话包络 %dV' % (v, envelope.max_ac_v))
                f = _num(p.get('f', 50.0), 'AC 频率', 45.0, 65.0, errs)
                if f is not None:
                    p['f'] = f
                p['v'] = v
        elif evt == 'load_set_current':
            v = _num(p.get('current'), '负载电流', 0.0, 30.0, errs)
            if v is not None:
                if v > envelope.max_load_a:
                    errs.append('负载电流 %.1fA 超出会话包络 %dA' % (v, envelope.max_load_a))
                p['current'] = v
        elif evt == 'load_dynamic':
            lo = _num(p.get('low_a'), '动态低电流', 0.0, 30.0, errs)
            hi = _num(p.get('high_a'), '动态高电流', 0.0, 30.0, errs)
            fr = _num(p.get('freq', 100.0), '动态频率', hb['freq_min'], hb['freq_max'], errs)
            du = _num(p.get('duty', 50.0), '占空比', hb['duty_min'], hb['duty_max'], errs)
            if lo is not None and hi is not None:
                if max(lo, hi) > envelope.max_load_step_a:
                    errs.append('动态峰值电流 %.2fA 超出会话包络 %dA' %
                                (max(lo, hi), envelope.max_load_step_a))
                if abs(hi - lo) > envelope.max_load_a:
                    errs.append('动态跳变量 %.2fA 超出会话包络 %dA' %
                                (abs(hi - lo), envelope.max_load_a))
                p['low_a'], p['high_a'] = lo, hi
            if fr is not None:
                p['freq'] = fr
            if du is not None:
                p['duty'] = du

    elif tool == 'read_state':
        pass  # 只读, 无参数

    elif tool == 'measure_working_point':
        # 辅助测试工作点: AC 设压+上电 (可省), 负载设流 (可省), settle 稳定等待
        if p.get('ac_v') is not None:
            v = _num(p['ac_v'], 'AC 电压', 0.0, 300.0, errs)
            if v is not None:
                if v > envelope.max_ac_v:
                    errs.append('AC 电压 %.1fV 超出会话包络 %dV' % (v, envelope.max_ac_v))
                p['ac_v'] = v
            f = _num(p.get('f', 50.0), 'AC 频率', 45.0, 65.0, errs)
            if f is not None:
                p['f'] = f
        if p.get('load_a') is not None:
            v = _num(p['load_a'], '负载电流', 0.0, 30.0, errs)
            if v is not None:
                if v > envelope.max_load_a:
                    errs.append('负载电流 %.1fA 超出会话包络 %dA' % (v, envelope.max_load_a))
                p['load_a'] = v
        if 'settle' in p:
            _num(p['settle'], '稳定等待', 0.0, hb['settle_max'], errs)
        # load_output: 负载输入使能开关 (布尔)
        if p.get('load_output') is not None:
            if p['load_output'] not in (True, False):
                errs.append('load_output 需为布尔值')
            else:
                p['load_output'] = bool(p['load_output'])

    elif tool == 'measure_sweep':
        # 工作点扫描: AC 电压点 × 负载电流点 网格逐点测 (辅助测试/效率摸底)
        ac_list = p.get('ac_v_list')
        load_list = p.get('load_a_list')
        if not (isinstance(ac_list, list) and len(ac_list) >= 1):
            errs.append('ac_v_list 需为至少 1 个电压点的数组')
        if not (isinstance(load_list, list) and len(load_list) >= 1):
            errs.append('load_a_list 需为至少 1 个电流点的数组')
        total = len(ac_list or []) * len(load_list or [])
        if total > 30:
            errs.append('扫描总点数 %d 超过上限 30 (AC点×负载点)' % total)
        for v in ac_list or []:
            nv = _num(v, 'AC 电压', 0.0, 300.0, errs)
            if nv is not None and nv > envelope.max_ac_v:
                errs.append('AC 电压 %.1fV 超出会话包络 %dV' % (nv, envelope.max_ac_v))
        for a in load_list or []:
            na = _num(a, '负载电流', 0.0, 30.0, errs)
            if na is not None and na > envelope.max_load_a:
                errs.append('负载电流 %.1fA 超出会话包络 %dA' % (na, envelope.max_load_a))
        f = _num(p.get('f', 50.0), 'AC 频率', 45.0, 65.0, errs)
        if f is not None:
            p['f'] = f
        if 'settle' in p:
            _num(p['settle'], '点间稳定等待', 0.0, hb['settle_max'], errs)

    elif tool == 'session_report':
        # 只读汇总, 无参数
        pass

    elif tool == 'make_report':
        fmt = str(p.get('format', 'html')).lower()
        if fmt not in ('html', 'md', 'csv', 'docx'):
            errs.append('报告格式非法: %s (可选: html/md/csv/docx)' % fmt)
        else:
            p['format'] = fmt
        title = p.get('title')
        if title is not None and (not isinstance(title, str) or len(title) > 80):
            errs.append('title 需为 ≤80 字字符串')

    elif tool == 'save_file':
        name = p.get('name')
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            errs.append('save_file name 需为 1~80 字字符串')
            return False, '; '.join(errs), p
        ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
        if ext not in attachments.OUTPUT_EXTS:
            errs.append('产出格式不支持: .%s (可选: %s)' % (ext or '(无扩展名)',
                                                          '、'.join(sorted(attachments.OUTPUT_EXTS))))
        content = p.get('content')
        if content is None or not isinstance(content, str):
            errs.append('content 需为字符串')
        elif len(content.encode('utf-8')) > attachments.OUTPUT_MAX_BYTES:
            errs.append('产出内容过大 (>%d 字节)' % attachments.OUTPUT_MAX_BYTES)

    elif tool == 'scenario':
        op = p.get('op')
        if op not in ('save', 'list', 'load'):
            errs.append('scenario op 需为 save/list/load')
        name = p.get('name')
        if op == 'save' and (not isinstance(name, str) or not name.strip() or len(name) > 80):
            errs.append('保存时 name 需为 1~80 字字符串')
        if op == 'load' and (not isinstance(name, str) or not name.strip() or len(name) > 80):
            errs.append('载入时 name 需为 1~80 字字符串')
        desc = p.get('desc', '')
        if desc is not None and (not isinstance(desc, str) or len(desc) > 300):
            errs.append('desc 需为 ≤300 字字符串')

    elif tool == 'ask_user':
        q = p.get('question')
        if not isinstance(q, str) or not q.strip() or len(q) > 500:
            errs.append('ask_user question 需为 1~500 字字符串')

    if errs:
        return False, '; '.join(errs), p
    return True, None, p


# 模板库可能发出的仪器动作 (是 _FC_INSTRUMENTS 的严格子集; 步骤由模板构造,
# 此终检兜底模板 bug, 防 LLM 参数绕过 validate_tool 后混入未知动作)
_EMITTED_ACTIONS = frozenset({
    ('load', 'set_current'), ('load', 'set_slew'), ('load', 'dynamic'),
    ('load', 'stop_dynamic'), ('load', 'output_on'), ('load', 'output_off'),
    ('ac', 'set_vf'), ('ac', 'output_on'), ('ac', 'output_off'),
    ('pd', 'set_voltage'),
    ('scope', 'setup_channel'), ('scope', 'set_timebase'), ('scope', 'setup_trigger'),
    ('scope', 'set_trigger_mode'), ('scope', 'set_persistence'), ('scope', 'set_attenuation'),
    ('scope', 'measure_multi'), ('scope', 'screenshot'), ('scope', 'freeze_capture'),
})


def validate_capture_steps(steps):
    """对模板构建出的完整步骤序列做执行前终检 (与 _fc_validate_steps 同语义的子集)。

    步骤由模板库生成、参数已过 validate_tool, 此函数兜底防模板 bug 引入
    {{模板}} 或未知动作。返回 (ok, err_msg)。
    """
    for s in steps or []:
        stype = s.get('type', 'action')
        if stype not in ('action', 'delay', 'wait_until', 'record', 'compute'):
            return False, '步骤类型非法: %s' % stype
        if stype == 'action':
            if (s.get('instrument'), s.get('action')) not in _EMITTED_ACTIONS:
                return False, '未知动作: %s.%s' % (s.get('instrument'), s.get('action'))
        elif stype == 'record':
            if s.get('test_type') != 'waveform':
                return False, '记录类型必须为 waveform'
        text = json.dumps(s, ensure_ascii=False)
        if '{{' in text:
            return False, '步骤含模板变量 (会话禁止模板): %s' % text[:120]
    return True, None