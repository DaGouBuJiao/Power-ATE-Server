# -*- coding: utf-8 -*-
"""七级能效判定 (参照 Excel: 研发参考表 B)

对效率测试记录 (st.test_records) 做三套能效标准判定并生成 HTML 报告:
  * GB 20943-2025   — 1级/2级/3级 三档
  * DOE Level VII   — 符合/不符合
  * ErP VII (EU 2025/2052) — 符合/不符合 (含 10% 低载效率)
判定依据以 AC115V/AC230V 为 ★, AC90V/AC264V 为参考; 综合结论只看 ★ 两行。

输入效率记录结构 (来自 src/core/test_engine.py 效率循环 emit):
  {n, ac_v, ac_f, pd_v(可空), cur, pin, vout, iout, pout, eff(0~100), pf?(可空), ...}

聚合口径 (与参照表一致):
  * 按 (AC电压, AC频率) x 输出电压档 分组; 输出档 = pd_v(PD) 或 实测Vout四舍五入(适配器)
  * 每档负载点 0/10/25/50/75/100%: 以组内最大设定电流为满载, 按百分比目标电流找记录,
    多点命中时取记录号最大(最近一次运行)者
  * 平均效率 = 25%/50%/75%/100% 四点的效率算术平均
  * 额定功率 P = 输出电压档 x 满载电流, 用于阈值分段
  * 最低电压档的空载作为整组空载判定 (PD多电压版口径); 其余档空载视为不用测
  * PF 仅当该档额定功率 >=75W 时判定 (>=0.93), 未测 PF 视为通过
"""
import datetime
import html
import math
import os

now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

LOAD_PCTS = [0.0, 0.10, 0.25, 0.50, 0.75, 1.00]
LOAD_LABELS = ['空载(0%)', '10%', '25%', '50%', '75%', '100%']

# 标准 AC 输入组: (电压V, 频率Hz, 星级, 显示名)
AC_SLOTS = [
    (90, 60, 'ref', 'AC90V 60Hz'),
    (115, 60, 'star', 'AC115V 60Hz ★'),
    (230, 50, 'star', 'AC230V 50Hz ★'),
    (264, 50, 'ref', 'AC264V 50Hz'),
]
SLOT_NAME = {(v, f): name for v, f, _s, name in AC_SLOTS}
SLOT_STAR = {(v, f): s for v, f, s, _n in AC_SLOTS}


def _ln(x):
    return math.log(x) if x and x > 0 else 0.0


# -------------------------- 阈值配置表 (修复166续42 #98: 数值外置, 单一事实源) --------------------------
# 分段格式: [上界P, 形式, [系数...]]  形式: 'lin'=a*p+b / 'lnlin'=a*ln(p)+b*p+c / 'const'=常数
# 上界 None=无上限; 按序取首个命中段 (与原 if p<=X 阶梯语义一致, 含等号边界)。
# 常数均取自参照表公式 (研发参考表 B, GB20943-2025/DOE VII/EU 2025/2052)。
# 可选覆盖: configs/efficiency_thresholds.json (深合并, 损坏/未知键拒绝并记日志, 不静默改判定)。
_DEFAULT_THRESHOLDS = {
    'gb_avg': {
        '1': {'low':  [[1, 'lin', [0.52, 0.097]], [49, 'lnlin', [0.076, -0.00104, 0.66]],
                       [250, 'const', [0.905]], [None, 'const', [0.91]]],
              'high': [[1, 'lin', [0.51, 0.17]], [49, 'lnlin', [0.074, -0.00106, 0.673]],
                       [250, 'const', [0.91]], [None, 'const', [0.915]]]},
        '2': {'low':  [[1, 'lin', [0.52, 0.097]], [49, 'lnlin', [0.078, -0.0011, 0.64]],
                       [250, 'const', [0.89]], [None, 'const', [0.895]]],
              'high': [[1, 'lin', [0.51, 0.17]], [49, 'lnlin', [0.076, -0.0011, 0.653]],
                       [250, 'const', [0.895]], [None, 'const', [0.9]]]},
        'basic': {'low':  [[1, 'lin', [0.517, 0.087]], [49, 'lnlin', [0.0834, -0.0014, 0.609]],
                           [250, 'const', [0.87]], [None, 'const', [0.875]]],
                  'high': [[1, 'lin', [0.5, 0.16]], [49, 'lnlin', [0.074, -0.0012, 0.64]],
                           [250, 'const', [0.875]], [None, 'const', [0.88]]]},
    },
    'gb_noload': {'1': [[49, 0.05], [None, 0.075]],
                  '2': [[49, 0.075], [None, 0.15]],
                  'basic': [[49, 0.10], [250, 0.21], [None, 0.5]]},
    'doe_eff': {'low':  [[1, 'lin', [0.517, 0.091]], [49, 'lnlin', [0.0834, -0.0011, 0.609]],
                         [None, 'const', [0.88]]],
                'high': [[1, 'lin', [0.5, 0.169]], [49, 'lnlin', [0.071, -0.00115, 0.67]],
                         [None, 'const', [0.89]]]},
    'doe_noload': [[49, 0.075], [None, 0.15]],
    'erp_lowload': {'low':  [[49, 'lnlin', [0.0834, -0.0011, 0.509]], [None, 'const', [0.78]]],
                    'high': [[49, 'lnlin', [0.071, -0.00115, 0.57]], [None, 'const', [0.79]]]},
    # 判定行为常量 (非分段公式)
    'low_volt_max': 6,          # <=6V 按低电压档(5V类)阈值
    'slot_tol_v': 3, 'slot_tol_f': 1,   # AC 槽位匹配容差 ±3V/±1Hz
    'cur_tol_frac': 0.02, 'cur_tol_min_a': 0.02,  # 负载点电流容差 max(0.02A, 2%)
    'pf_gate_w': 75, 'pf_min': 0.93,    # 额定功率>=75W 判 PF>=0.93
    'erp_lowload_exempt_w': 10,         # ErP 低载效率 <=10W 免测
}

_PF_KINDS = {'lin': 2, 'lnlin': 3, 'const': 1}


def _validate_piecewise(segs, path):
    """分段表结构校验: [上界(数|None), 形式(白名单), 系数(长度匹配)]。失败抛 ValueError。"""
    if not isinstance(segs, list) or not segs:
        raise ValueError('分段表须为非空列表: %s' % path)
    for seg in segs:
        if (not isinstance(seg, list) or len(seg) != 3
                or not (seg[0] is None or isinstance(seg[0], (int, float)))
                or not isinstance(seg[1], str) or seg[1] not in _PF_KINDS
                or not isinstance(seg[2], list)
                or len(seg[2]) != _PF_KINDS[seg[1]]
                or not all(isinstance(c, (int, float)) for c in seg[2])):
            raise ValueError('分段项结构非法: %s %r' % (path, seg))


def _validate_thresholds(t):
    for tier in t['gb_avg'].values():
        for side in tier.values():
            _validate_piecewise(side, 'gb_avg')
    for tier in t['gb_noload'].values():
        if not isinstance(tier, list) or not tier or not all(
                isinstance(s, list) and len(s) == 2
                and (s[0] is None or isinstance(s[0], (int, float)))
                and isinstance(s[1], (int, float)) for s in tier):
            raise ValueError('gb_noload 分段表非法')
    for side in t['doe_eff'].values():
        _validate_piecewise(side, 'doe_eff')
    if not isinstance(t['doe_noload'], list) or not t['doe_noload'] or not all(
            isinstance(s, list) and len(s) == 2
            and (s[0] is None or isinstance(s[0], (int, float)))
            and isinstance(s[1], (int, float)) for s in t['doe_noload']):
        raise ValueError('doe_noload 分段表非法')
    for side in t['erp_lowload'].values():
        _validate_piecewise(side, 'erp_lowload')
    for k in ('low_volt_max', 'slot_tol_v', 'slot_tol_f', 'cur_tol_frac', 'cur_tol_min_a',
              'pf_gate_w', 'pf_min', 'erp_lowload_exempt_w'):
        if not isinstance(t[k], (int, float)):
            raise ValueError('行为常量须为数值: %s' % k)


def _deep_merge(base, over, path=''):
    """把 over 合并进 base (dict 递归; 未知键报错拒绝整份覆盖)。"""
    for k, v in over.items():
        if k not in base:
            raise ValueError('未知阈值键: %s%s' % (path, k))
        if isinstance(base[k], dict):
            if not isinstance(v, dict):
                raise ValueError('阈值类型不匹配: %s%s' % (path, k))
            _deep_merge(base[k], v, path + k + '.')
        else:
            base[k] = v


# 可选阈值覆盖文件路径 (模块级常量, 测试可 monkeypatch)
from src.config_loader import configs_dir

THRESHOLD_OVERRIDE_PATH = os.path.join(configs_dir(), 'efficiency_thresholds.json')


def _load_thresholds():
    import copy
    t = copy.deepcopy(_DEFAULT_THRESHOLDS)
    path = THRESHOLD_OVERRIDE_PATH
    if not os.path.isfile(path):
        return t
    try:
        import json as _json
        with open(path, 'r', encoding='utf-8') as f:
            over = _json.load(f) or {}
        if not isinstance(over, dict):
            raise ValueError('覆盖文件顶层须为对象')
        merged = copy.deepcopy(_DEFAULT_THRESHOLDS)
        _deep_merge(merged, over)
        _validate_thresholds(merged)
    except Exception as e:
        # 损坏不静默: 回退全默认并显式记日志 (参照修复146 教训)
        from src.utils.logger import log as _elog
        _elog('[judge] 阈值覆盖文件无效, 已回退默认值: %s (%s)' % (path, e))
        return t
    return merged


THRESHOLDS = _load_thresholds()


def _pw(p, segs):
    """分段求值: 按序取首个命中段 (上界含等号; None=无上限)。"""
    for hi, kind, coef in segs:
        if hi is None or p <= hi:
            if kind == 'lin':
                return coef[0] * p + coef[1]
            if kind == 'lnlin':
                return coef[0] * _ln(p) + coef[1] * p + coef[2]
            return coef[0]
    return segs[-1][2][0]


def _noload_pw(p, segs):
    for hi, val in segs:
        if hi is None or p <= hi:
            return val
    return segs[-1][1]


def _low_volt(volt):
    """低电压档(5V类): 标称电压<=6V 按 5V 阈值, 否则按 9V-20V 基本电压阈值"""
    return volt is not None and volt <= THRESHOLDS['low_volt_max']


# -------------------------- 阈值函数 (查 _DEFAULT_THRESHOLDS 分段表, 金值锚定见 tests/unit/fixtures) --------------------------

def _gb_avg_thr(volt, p, tier):
    """GB 20943-2025 最小平均效率限值 (0~1)。 tier: 'basic'/'1'/'2'"""
    return _pw(p, THRESHOLDS['gb_avg'][tier]['low' if _low_volt(volt) else 'high'])


def _gb_noload_thr(p, tier):
    """GB 20943-2025 空载最大有功功率限值 (W)。 tier: 'basic'/'1'/'2'"""
    return _noload_pw(p, THRESHOLDS['gb_noload'][tier])


def _doe_eff_thr(volt, p):
    """DOE VII / ErP VII 平均效率限值 (0~1), 两套同公式"""
    return _pw(p, THRESHOLDS['doe_eff']['low' if _low_volt(volt) else 'high'])


def _doe_noload_thr(p):
    """DOE VII / ErP VII 空载限值 (W)"""
    return _noload_pw(p, THRESHOLDS['doe_noload'])


def _erp_lowload_thr(volt, p):
    """ErP VII 10% 低载效率限值 (0~1)。 额定功率 <=10W 免测"""
    return _pw(p, THRESHOLDS['erp_lowload']['low' if _low_volt(volt) else 'high'])


# -------------------------- 聚合 --------------------------

def _match_slot(av, af):
    for (sv, sf, _s, _n) in AC_SLOTS:
        if abs(av - sv) <= THRESHOLDS['slot_tol_v'] and abs(af - sf) <= THRESHOLDS['slot_tol_f']:
            return (sv, sf)
    return None


def aggregate(records):
    """效率记录 -> 按 (AC组, 输出档) 分组的负载点数据集。

    返回: {'groups': [...], 'voltages': [全部输出档], 'total': 记录数}
    group 字段: ac_v, ac_f, slot, star, volt, full_cur, rated_p,
                no_load_pin, avg_eff, eff10, pf100, points{0..1.0: 记录或None}
    """
    buckets = {}
    for r in records or []:
        av = r.get('ac_v')
        if av is None:
            continue
        af = r.get('ac_f') or 0
        key = (int(round(float(av))), int(round(float(af))), r.get('pd_v'))
        buckets.setdefault(key, []).append(r)

    groups = []
    for (av, af, pdv), recs in buckets.items():
        full_cur = max([r.get('cur') or 0 for r in recs], default=0)
        if full_cur <= 0:
            continue
        if pdv is not None:
            volt = pdv
        else:
            full_recs = [r for r in recs if r.get('cur') and abs(r.get('cur') - full_cur) < 1e-9]
            vout = (full_recs[-1].get('vout') if full_recs else None) or 0
            volt = round(vout) if vout and vout > 0 else None
        if not volt:
            continue

        def _match(pct):
            target = full_cur * pct
            tol = max(THRESHOLDS['cur_tol_min_a'], full_cur * THRESHOLDS['cur_tol_frac'])
            cands = [r for r in recs
                     if (r.get('cur') is not None and abs(r.get('cur') - target) <= tol)
                     and (r.get('vout') is not None or pct == 0.0)]
            if not cands:
                return None
            return max(cands, key=lambda r: r.get('n') or 0)

        points = {pct: _match(pct) for pct in LOAD_PCTS}

        def _eff_frac(pct):
            v = points.get(pct)
            e = v.get('eff') if v else None
            return (e / 100.0) if e is not None else None

        effs = [e for pct in (0.25, 0.50, 0.75, 1.00) if (e := _eff_frac(pct)) is not None]
        avg_eff = (sum(effs) / len(effs)) if len(effs) == 4 else None

        p100 = points.get(1.00)
        pf100 = p100.get('pf') if (p100 and p100.get('pf') is not None) else None
        p0 = points.get(0.0)
        no_load_pin = p0.get('pin') if (p0 and p0.get('pin') is not None) else None

        slot = _match_slot(av, af)
        groups.append({
            'ac_v': av, 'ac_f': af,
            'slot': slot, 'star': SLOT_STAR.get(slot) if slot else None,
            'pd_v': pdv,
            'volt': volt,
            'full_cur': full_cur,
            'rated_p': float(volt) * full_cur,
            'points': points,
            'no_load_pin': no_load_pin,
            'avg_eff': avg_eff,
            'eff10': _eff_frac(0.10),
            'pf100': pf100,
        })

    def _sort_key(g):
        slot = g['slot']
        idx = [s[:2] for s in AC_SLOTS].index(slot) if slot in [s[:2] for s in AC_SLOTS] else 99
        return (idx, g['ac_v'], g['ac_f'], g['volt'] or 0)
    groups.sort(key=_sort_key)
    return {'groups': groups,
            'voltages': sorted({g['volt'] for g in groups if g['volt'] is not None}),
            'total': len(records or [])}


# -------------------------- 单档判定 --------------------------

def _state(cond, missing):
    return '待输入' if missing else ('通过' if cond else '不通过')


def _judge_group(g, is_lowest):
    """对一个 (AC组, 电压档) 做 GB/DOE/ErP 判定, 返回详情 dict (含限值, 供报告展示)

    修复142: 剔除空载功耗判定 — no_load_pin 仍由 aggregate 采集, 但不再参与任何
    等级/通过结论; 报告相关行统一显示「待另测」(空载功耗需另用仪器方法测量)。
    is_lowest 参数保留签名兼容, 空载口径已不再使用。
    """
    volt = g['volt']
    p = g['rated_p']
    avg = g['avg_eff']
    pf = g['pf100']
    e10 = g['eff10']
    NL = '待另测'  # 空载统一状态: 不参与判定, 仅展示

    # ---------- GB ----------
    thr_b = _gb_avg_thr(volt, p, 'basic')
    avg_b = _state(avg is not None and avg >= thr_b, avg is None)
    if p >= THRESHOLDS['pf_gate_w']:
        pf_block = (THRESHOLDS['pf_min'],
                    _state(pf is not None and pf >= THRESHOLDS['pf_min'], pf is None))
    else:
        pf_block = (None, '不适用')
    pending = any(x == '待输入' for x in (avg_b, pf_block[1]))
    if pending:
        basic = '待输入'
    else:
        basic = ('通过' if all(x in ('通过', '不用测', '不适用') for x in (avg_b, pf_block[1]))
                 else '不通过')

    thr1 = _gb_avg_thr(volt, p, '1')
    ok1 = avg is not None and avg >= thr1
    if p >= THRESHOLDS['pf_gate_w'] and pf is not None:
        ok1 = ok1 and pf >= THRESHOLDS['pf_min']
    t1 = _state(ok1, avg is None)

    thr2 = _gb_avg_thr(volt, p, '2')
    ok2 = avg is not None and avg >= thr2
    t2 = _state(ok2, avg is None)

    t3 = basic
    if t1 == '通过':
        grade = '1级'
    elif t2 == '通过':
        grade = '2级'
    elif t3 == '通过':
        grade = '3级'
    elif '待输入' in (t1, t2, t3):
        grade = '待输入'
    else:
        grade = '不通过'

    gb = {'thr_b': thr_b, 'avg_b': avg_b,
          'thr_nl_b': None, 'nl_b': NL,
          'thr_pf': pf_block[0], 'pf': pf_block[1],
          'basic': basic, 't1': t1, 't2': t2, 't3': t3, 'grade': grade}

    # ---------- DOE ----------
    thr_d = _doe_eff_thr(volt, p)
    avg_d = _state(avg is not None and avg >= thr_d, avg is None)
    doe = '通过' if avg_d == '通过' else avg_d  # 空载不再影响, state∈{通过,待输入,不通过}

    # ---------- ErP ----------
    avg_e = _state(avg is not None and avg >= thr_d, avg is None)  # 效率阈值同 DOE
    if p <= THRESHOLDS['erp_lowload_exempt_w']:
        thr10, low10 = None, '免测'
    else:
        thr10 = _erp_lowload_thr(volt, p)
        low10 = _state(e10 is not None and e10 >= thr10, e10 is None)
    if '待输入' in (avg_e, low10):
        erp = '待输入'
    else:
        erp = ('通过' if avg_e in ('通过', '不用测', '免测')
               and low10 in ('通过', '不用测', '免测') else '不通过')

    return {
        **g,
        'gb': gb,
        'doe': {'thr': thr_d, 'avg': avg_d, 'thr_nl': None, 'nl': NL, 'state': doe},
        'erp': {'thr': thr_d, 'avg': avg_e, 'thr_nl': None, 'nl': NL,
                'thr10': thr10, 'low10': low10, 'state': erp},
    }


# -------------------------- 汇总判定 --------------------------

def compute_judgement(records):
    """主入口: records -> 判定结构 dict (供 HTML 报告与单测断言)"""
    agg = aggregate(records)
    groups = agg['groups']

    by_slot = {}
    for g in groups:
        key = g['slot'] if g['slot'] else ('other', g['ac_v'], g['ac_f'])
        by_slot.setdefault(key, []).append(g)

    slots = {}
    for key, gs in by_slot.items():
        std_key = key if key in SLOT_NAME else None
        name = SLOT_NAME.get(key) or ('其他AC组 %dV/%dHz' % (key[1], key[2]))
        star = SLOT_STAR.get(key)
        all_volts = sorted({g['volt'] for g in gs if g['volt'] is not None})
        lowest_volt = all_volts[0] if all_volts else None

        detail = []
        for g in gs:
            detail.append(_judge_group(g, is_lowest=(g['volt'] == lowest_volt)))

        # 参照表语义: 槽级 1/2/3级裁判 = 各电压档全部通过 (短板原则, 任一档不过即整组不过)
        gb_t1 = _merge_state([d['gb']['t1'] for d in detail])
        gb_t2 = _merge_state([d['gb']['t2'] for d in detail])
        gb_t3 = _merge_state([d['gb']['basic'] for d in detail])
        if gb_t1 == '通过':
            grade = '1级'
        elif gb_t2 == '通过':
            grade = '2级'
        elif gb_t3 == '通过':
            grade = '3级'
        elif any(v == '待输入' for v in (gb_t1, gb_t2, gb_t3)):
            grade = '待输入'
        else:
            grade = '不通过'

        slots[key] = {
            'name': name, 'star': star, 'std_key': std_key, 'lowest_volt': lowest_volt,
            'detail': detail,
            'gb_t1': gb_t1, 'gb_t2': gb_t2, 'gb_t3': gb_t3,
            'gb_grade': grade,
            'doe_state': _merge_state([d['doe']['state'] for d in detail]),
            'erp_state': _merge_state([d['erp']['state'] for d in detail]),
            'gb_basic_all': all(d['gb']['basic'] == '通过' for d in detail),
        }

    verdict = _final_verdict(slots)
    return {'agg': agg, 'slots': slots, 'verdict': verdict}


def _judge_key_for(av, af, pdv, vout):
    """记录 -> (槽key, 输出档V), 与 aggregate 口径一致"""
    slot = _match_slot(av, af)
    skey = slot if slot else ('other', int(round(float(av))), int(round(float(af) or 0)))
    volt = pdv if pdv is not None else (round(vout) if (vout or 0) > 0 else None)
    return skey, volt


def build_table_rows(records):
    """效率记录 -> 表格行数据 (每条记录一行, 附带所在档位的判定结论)。

    与 build_report_html 共用 compute_judgement, 保证判定口径精确一致。
    返回 {'rows': [...], 'verdict': {...}, 'has_thd_pf': bool}。
    每行字段: n, ac_v, ac_f, volt(输出档V), pd_v, cur(设定电流A), pin, vout, iout, pout,
              eff(0~100), pf, gb(档位GB等级), gb_pass(该档区段判定), doe, erp, noload(恒为'待另测')
    """
    res = compute_judgement(records)
    slots = res['slots']
    verd = res['verdict']

    judge_map = {}
    for skey, s in slots.items():
        for d in s['detail']:
            judge_map[(skey, d['volt'])] = d

    rows = []
    has_thd_pf = False
    for r in records or []:
        av = r.get('ac_v')
        if av is None:
            continue
        af = r.get('ac_f') or 0
        pdv = r.get('pd_v')
        skey, volt = _judge_key_for(av, af, pdv, r.get('vout'))
        det = judge_map.get((skey, volt))
        if det is None and pdv is None and volt is not None:
            # 适配器 vout 与满载档四舍五入可能不符, 回退到该槽唯一档
            cands = slots.get(skey, {}).get('detail') or []
            if len(cands) == 1:
                det = cands[0]
                volt = det['volt']
        if (r.get('pf') is not None and r.get('pf') != ''):
            has_thd_pf = True
        rows.append({
            'n': r.get('n'),
            'ac_v': av, 'ac_f': af,
            'volt': det['volt'] if det else volt,
            'pd_v': pdv,
            'cur': r.get('cur'),
            'pin': r.get('pin'),
            'vout': r.get('vout'),
            'iout': r.get('iout'),
            'pout': r.get('pout'),
            'eff': r.get('eff'),
            'pf': r.get('pf'),
            'gb': det['gb']['grade'] if det else '待输入',
            'gb_pass': det['gb']['basic'] if det else '待输入',
            'doe': det['doe']['state'] if det else '待输入',
            'erp': det['erp']['state'] if det else '待输入',
            'noload': '待另测',
        })
    rows.sort(key=lambda x: (x['ac_v'] or 0, x['ac_f'] or 0, x['volt'] or 0, x['n'] or 0))
    return {'rows': rows, 'verdict': verd, 'has_thd_pf': has_thd_pf}


def _merge_state(states):
    if any(s == '待输入' for s in states):
        return '待输入'
    return '通过' if all(s in ('通过', '不用测', '免测') for s in states) else '不通过'


def _final_verdict(slots):
    star = [s for k, s in slots.items() if k in SLOT_STAR and SLOT_STAR[k] == 'star']

    # GB 最终: 仅看两个★槽, 按参照表 J19/J26 判定:
    # 待输入先判 → 任一不通过则不符合 → 其余取最差档 (任一3级→3级, 任一2级→2级, 否则1级)
    if len(star) < 2:
        gb_final = '待输入'
    else:
        grades = [s['gb_grade'] for s in star]
        if any(g == '待输入' for g in grades):
            gb_final = '待输入'
        elif any(g == '不通过' for g in grades):
            gb_final = '不符合 GB 20943-2025 要求'
        elif any(g == '3级' for g in grades):
            gb_final = '符合 GB 20943-2025 3级能效要求'
        elif any(g == '2级' for g in grades):
            gb_final = '符合 GB 20943-2025 2级能效要求'
        else:
            gb_final = '符合 GB 20943-2025 1级能效要求'

    # DOE/ErP 最终: 按参照表书面口径「判定依据 AC115V/AC230V ★」判,
    # 参考组(90/264)状态仍逐行展示, 但不算入最终结论
    def _std_final(judge_name):
        if len(star) < 2:
            return '待输入'
        sts = [s[judge_name + '_state'] for s in star]
        if any(s == '待输入' for s in sts):
            return '待输入'
        return '通过' if all(s == '通过' for s in sts) else '不通过'

    doe_final = _std_final('doe')
    erp_final = _std_final('erp')

    # 综合结论: ★两行为准, 每标准每★行区段判定通过 => 符合
    gb_star_ok = len(star) == 2 and all(s['gb_basic_all'] for s in star)
    doe_star_ok = len(star) == 2 and all(s['doe_state'] == '通过' for s in star)
    erp_star_ok = len(star) == 2 and all(s['erp_state'] == '通过' for s in star)
    all_pass = gb_star_ok and doe_star_ok and erp_star_ok

    return {
        'gb': gb_final,
        'doe': '符合 DOE VII 能效要求' if doe_final == '通过' else (
            '不符合 DOE VII 要求' if doe_final == '不通过' else '待输入'),
        'erp': '符合 ErP VII 能效要求' if erp_final == '通过' else (
            '不符合 ErP VII 要求' if erp_final == '不通过' else '待输入'),
        'gb_pass': gb_final.startswith('符合'),
        'doe_pass': doe_star_ok,
        'erp_pass': erp_star_ok,
        'all_pass': all_pass,
    }


# -------------------------- HTML 报告 --------------------------

def _row_state(s, judge_name):
    """标准槽在综合判定表中的整行状态"""
    if judge_name == 'gb':
        states = [d['gb']['basic'] for d in s['detail']]
        ok = all(x in ('通过', '不用测', '不适用') for x in states)
        ref = (s['star'] == 'ref')
        return '待输入' if any(x == '待输入' for x in states) else (
            (('参考符合' if ok else '参考不符合')) if ref else ('符合' if ok else '不符合'))
    states = [d[judge_name]['state'] for d in s['detail']]
    if not states:
        return '待输入'
    if any(x == '待输入' for x in states):
        return '待输入'
    ok = all(x in ('通过', '不用测', '免测') for x in states)
    if s['star'] == 'ref':
        return '参考符合' if ok else '参考不符合'
    return '符合' if ok else '不符合'


def build_report_html(records):
    res = compute_judgement(records)
    agg = res['agg']
    slots = res['slots']
    verd = res['verdict']
    E = html.escape

    def pct(v, d=2):
        return ('%.*f%%' % (d, v * 100)) if v is not None else '—'

    def num(v, d=3):
        return ('%.*f' % (d, v)) if isinstance(v, (int, float)) else '—'

    def cell(st):
        cls = 'ok' if st in ('通过', '符合', '参考符合', '1级', '2级') else (
            'warn' if st == '3级' else ('bad' if ('不' in st and st != '不用测') or st == '不适用' else 'pending'))
        return '<td class="%s">%s</td>' % (cls, E(st))

    # ---- 电源类型 ----
    is_pd = any(d.get('pd_v') is not None for g in slots.values() for d in g['detail'])
    pwr_type = 'USB PD (多电压可调)' if is_pd else '适配器 (单固定电压)'
    if is_pd:
        pd_volts = sorted({d['volt'] for g in slots.values() for d in g['detail']
                           if d.get('pd_v') is not None})
        pwr_type += ' — PD档位: %s' % (' / '.join('%dV' % v for v in pd_volts))

    # ---- 综合判定表 ----
    std_keys = sorted([k for k in slots if k in SLOT_NAME],
                      key=lambda k: [s[:2] for s in AC_SLOTS].index(k))
    comp_rows = []
    for k in std_keys:
        s = slots[k]
        comp_rows.append('<tr><td>%s</td>%s%s%s</tr>' % (
            E(s['name']), cell(_row_state(s, 'gb')), cell(_row_state(s, 'doe')),
            cell(_row_state(s, 'erp'))))

    concl_cls = 'ok-banner' if verd['all_pass'] else 'bad-banner'
    concl_txt = '✓ 符合所有能效标准要求' if verd['all_pass'] else '✗ 不符合'
    if verd['gb'] == '待输入' and verd['doe'] == '待输入' and verd['erp'] == '待输入':
        concl_txt = '数据不完整, 无法判定'
        concl_cls = 'pending-banner'

    # ---- 各标准 AC 槽详表 ----
    slot_blocks = []
    for k in std_keys:
        s = slots[k]
        det = s['detail']
        vols = [d['volt'] for d in det]

        # 负载数据表: 行=负载点, 列=每电压档 6 指标
        head = '<tr><th rowspan="2">负载</th>'
        for v in vols:
            head += '<th colspan="6" class="volt-th">%dV</th>' % v
        head += '</tr><tr>'
        for _ in vols:
            head += '<th>Iout(A)</th><th>Vout(V)</th><th>Pout(W)</th><th>Pin(W)</th><th>Eff(%)</th><th>PF</th>'
        head += '</tr>'

        def _load_row(label, pct):
            tds = ['<td>%s</td>' % E(label)]
            for d in det:
                rec = d['points'].get(pct)
                if rec is None:
                    tds += ['<td colspan="6" class="na">—</td>']
                else:
                    tds.append('<td>%s</td>' % num(rec.get('iout')))
                    tds.append('<td>%s</td>' % num(rec.get('vout')))
                    tds.append('<td>%s</td>' % num(rec.get('pout')))
                    tds.append('<td>%s</td>' % num(rec.get('pin')))
                    tds.append('<td>%s</td>' % num(rec.get('eff'), 2))
                    tds.append('<td>%s</td>' % num(rec.get('pf'), 3))
            return '<tr>%s</tr>' % ''.join(tds)

        # 平均效率/空载 行
        avg_row = ['<tr><td class="mini">平均效率<br>(25~100%)</td>']
        for d in det:
            avg_row.append('<td colspan="6" class="mini">%s</td>' % pct(d['avg_eff'], 2))
        avg_row.append('</tr>')
        nl_row = ['<tr><td class="mini">空载 Pin(W)</td>']
        for d in det:
            nl_row.append('<td colspan="6" class="mini">%s</td>' % num(d['no_load_pin'], 4))
        nl_row.append('</tr>')

        data_rows = ''.join(_load_row(LOAD_LABELS[i], pct) for i, pct in enumerate(LOAD_PCTS))
        data_table = ('<table class="data">' + head + data_rows + ''.join(avg_row) + ''.join(nl_row) + '</table>')

        # 判定表: 行=判定项, 列=每电压档
        j_head = '<tr><th style="min-width:130px">判定项</th>'
        for v in vols:
            j_head += '<th class="volt-th">%dV</th>' % v
        j_head += '</tr>'

        def _jrows(label, getter):
            rows = ['<tr><td>%s</td>' % E(label)]
            for d in det:
                rows.append(getter(d))
            rows.append('</tr>')
            return ''.join(rows)

        def _two(a, b, fmt='v'):
            return '<td>%s<span class="lim">(限值%s)</span></td>' % (
                E(a), E(fmt % b) if isinstance(b, (int, float)) else E(b))

        body = []
        # GB: 平均效率 / 空载 / PF / 区段判定(3级基准) / 1级 / 2级 / 3级 / 等级
        body.append(_jrows('GB 最小平均效率',
                           lambda d: _two(pct(d['avg_eff'], 2), pct(d['gb']['thr_b'], 3)) + cell(d['gb']['avg_b'])))
        body.append(_jrows('GB 空载(不参与判定, 待另测)',
                           lambda d: cell('待另测')))
        body.append(_jrows('GB 功率因数(≥%gW)' % THRESHOLDS['pf_gate_w'],
                           lambda d: _two(num(d['pf100'], 3), '≥%g' % THRESHOLDS['pf_min']) + cell(d['gb']['pf'])))
        body.append(_jrows('GB 区段判定(3级基准)',
                           lambda d: cell(d['gb']['basic'])))
        body.append(_jrows('GB 1级判定', lambda d: cell(d['gb']['t1'])))
        body.append(_jrows('GB 2级判定', lambda d: cell(d['gb']['t2'])))
        body.append(_jrows('GB 3级判定', lambda d: cell(d['gb']['t3'])))
        body.append(_jrows('GB 等级', lambda d: cell(d['gb']['grade'])))

        # 整组(AC组)综合判定: 各档全过才算通过 (短板原则), 参照表 G/H/I 聚合语义
        n_volt = len(vols)

        def _span(label, st):
            return '<tr class="group-row"><td>%s</td><td colspan="%d" class="%s">%s</td></tr>' % (
                E(label), n_volt,
                'ok' if st == '通过' else ('bad' if st == '不通过' else 'pending'), E(st))
        body.append(_span('GB 整组1级判定', s['gb_t1']))
        body.append(_span('GB 整组2级判定', s['gb_t2']))
        body.append(_span('GB 整组3级判定', s['gb_t3']))
        grade_st = s['gb_grade']
        body.append('<tr class="grade-row"><td><b>GB 整组等级</b></td><td colspan="%d" class="%s"><b>%s</b></td></tr>'
                    % (n_volt, 'ok' if grade_st in ('1级', '2级') else ('warn' if grade_st == '3级'
                       else ('bad' if grade_st == '不通过' else 'pending')), E(grade_st)))
        body.append(_span('DOE VII 整组判定', s['doe_state']))
        body.append(_span('ErP VII 整组判定', s['erp_state']))

        # DOE
        body.append(_jrows('DOE VII 平均效率',
                           lambda d: _two(pct(d['avg_eff'], 2), pct(d['doe']['thr'], 3)) + cell(d['doe']['avg'])))
        body.append(_jrows('DOE VII 空载(不参与判定, 待另测)',
                           lambda d: cell('待另测')))
        body.append(_jrows('DOE VII 区段判定', lambda d: cell(d['doe']['state'])))
        # ErP
        body.append(_jrows('ErP VII 平均效率',
                           lambda d: _two(pct(d['avg_eff'], 2), pct(d['erp']['thr'], 3)) + cell(d['erp']['avg'])))
        body.append(_jrows('ErP VII 空载(不参与判定, 待另测)',
                           lambda d: cell('待另测')))
        body.append(_jrows('ErP VII 低载效率10%',
                           lambda d: _two(pct(d['eff10'], 2), pct(d['erp']['thr10'], 3)) + cell(d['erp']['low10'])))
        body.append(_jrows('ErP VII 区段判定', lambda d: cell(d['erp']['state'])))

        judge_table = ('<table class="judge">' + j_head + ''.join(body) + '</table>')

        slot_blocks.append(
            '<div class="slot">'
            '<h3>%s %s</h3>'
            '<div class="sub-title">负载数据 (额定功率: 每档 %s, 满载电流 %s)</div>'
            '%s'
            '<div class="sub-title">能效判定</div>'
            '%s'
            '</div>' % (E(s['name']), ('（★判定依据）' if s['star'] == 'star' else '（参考）'),
                        E(' / '.join('%dV:%.0fW' % (d['volt'], d['rated_p']) for d in det)),
                        E(' / '.join('%.2fA' % d['full_cur'] for d in det)),
                        data_table, judge_table))

    css = '''
    body{font-family:"Microsoft YaHei",Arial,sans-serif;color:#222;background:#fff;margin:24px;}
    h1{font-size:22px;} h2{font-size:18px;border-left:5px solid #1f6feb;padding-left:8px;margin-top:28px;}
    h3{font-size:15px;color:#1f6feb;margin:18px 0 6px;}
    .sub-title{color:#666;font-size:12px;margin:6px 0;}
    table{border-collapse:collapse;margin:8px 0 16px;font-size:13px;}
    th,td{border:1px solid #bbb;padding:4px 8px;text-align:center;}
    th{background:#eef3fb;}
    .volt-th{background:#dde8f7;}
    td.na{color:#999;}
    .mini{background:#f7f9fc;font-weight:bold;}
    .lim{color:#888;font-size:11px;margin-left:4px;}
    .ok{background:#e6f7ea;color:#1a7f37;font-weight:bold;}
    .warn{background:#fff4e0;color:#b3560b;font-weight:bold;}
    .bad{background:#fdecec;color:#c02020;font-weight:bold;}
    .pending{background:#eef1f4;color:#666;}
    .ok-banner{background:#e6f7ea;border:2px solid #1a7f37;color:#1a7f37;font-size:18px;font-weight:bold;padding:12px;margin:12px 0;}
    .bad-banner{background:#fdecec;border:2px solid #c02020;color:#c02020;font-size:18px;font-weight:bold;padding:12px;margin:12px 0;}
    .pending-banner{background:#eef1f4;border:2px solid #888;color:#666;font-size:18px;font-weight:bold;padding:12px;margin:12px 0;}
    .note{color:#666;font-size:12px;line-height:1.7;}
    .std-final{font-size:14px;margin:4px 0;}
    .data-table-wrap{overflow-x:auto;}
    .group-row td:first-child{background:#f2f5f9;}
    .grade-row td{background:#eef3fb;font-size:14px;}
    '''

    final_lines = ''.join(
        '<div class="std-final"><b>%s</b></div>' % E(v) for v in
        (verd['gb'], verd['doe'], verd['erp']))

    html_doc = '''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>七级能效判定报告</title><style>%s</style></head><body>
<h1>七级能效判定报告</h1>
<div class="sub-title">生成时间: %s &nbsp;|&nbsp; 电源类型: %s &nbsp;|&nbsp; 效率记录 %d 条 &nbsp;|&nbsp; 输出档: %s</div>

<div class="%s">%s</div>
%s

<h2>综合判定 (判定依据: AC115V/AC230V ★, AC90V/AC264V 参考)</h2>
<table><tr><th>AC输入组</th><th>GB 20943-2025</th><th>DOE VII</th><th>ErP VII</th></tr>
%s</table>
<div class="note">★ 行按区段判定给"符合/不符合"; 参考行(AC90V/AC264V)给"参考符合/参考不符合", 仅作参考不参与最终结论。
最终等级见 GB 判定表。综合结论 = GB(★) 且 DOE(★) 且 ErP(★) 全部符合。</div>

%s

<h2>判定限值说明</h2>
<div class="note">
GB 20943-2025: 1级/2级/3级按档位功率 P(W) 分段公式计算最小平均效率;
额定功率 P≥%gW 的档位需 PF≥%g (未测 PF 视为通过)。<br>
DOE Level VII 与 ErP VII (EU 2025/2052): 平均效率公式见各表;
ErP 另外要求 10%% 低载效率 (额定功率≤%gW 免测)。<br>
空载功耗不参与本次判定, 显示"待另测" (需另用专用仪器方法测量); 数据缺失的项显示"待输入"。
</div>
</body></html>''' % (
        css, E(now), E(pwr_type), agg['total'],
        E(' / '.join('%dV' % v for v in agg['voltages'])),
        concl_cls, E(concl_txt), final_lines,
        ''.join(comp_rows),
        ''.join(slot_blocks),
        THRESHOLDS['pf_gate_w'], THRESHOLDS['pf_min'], THRESHOLDS['erp_lowload_exempt_w'])
    return html_doc
