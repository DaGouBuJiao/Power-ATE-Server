# -*- coding: utf-8 -*-
"""
参数校验工具: 仪器地址、阈值范围、电压电流等参数校验

所有校验函数返回 (ok: bool, msg: str), ok=True 表示通过。
"""
import math

from src.core.exceptions import ParameterError


# ==================== 数值范围校验 ====================
def validate_range(value, min_val, max_val, name='value'):
    """
    校验数值在 [min, max] 范围内
    Returns: (ok, msg)
    """
    if value is None:
        return False, '%s 为空' % name
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        return False, '%s 不是有效数值: %s' % (name, value)
    if not math.isfinite(v):
        return False, '%s 必须为有限数值' % name
    if v < min_val or v > max_val:
        return False, '%s=%.3f 超出范围 [%.3f, %.3f]' % (name, v, min_val, max_val)
    return True, ''


def validate_positive(value, name='value', allow_zero=False):
    """校验数值为正数"""
    if value is None:
        return False, '%s 为空' % name
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        return False, '%s 不是有效数值: %s' % (name, value)
    if not math.isfinite(v):
        return False, '%s 必须为有限数值' % name
    if allow_zero:
        if v < 0:
            return False, '%s=%.3f 不能为负' % (name, v)
    else:
        if v <= 0:
            return False, '%s=%.3f 必须为正' % (name, v)
    return True, ''


# ==================== 电压电流校验 ====================
def validate_ac_voltage(v):
    """校验交流电压 (0~300V)"""
    return validate_range(v, 0, 300, 'AC电压')


def validate_ac_frequency(f):
    """校验交流频率 (45~65Hz)"""
    return validate_range(f, 45, 65, 'AC频率')


def validate_dc_voltage(v):
    """校验直流电压 (0~400V)"""
    return validate_range(v, 0, 400, 'DC电压')


def validate_dc_current(i):
    """校验直流电流 (0~20A)"""
    return validate_range(i, 0, 20, 'DC电流')


def validate_pd_voltage(v):
    """校验 PD 诱骗电压 (5~48V, PD3.1 EPR 最高 48V)"""
    return validate_range(v, 5, 48, 'PD电压')


def validate_load_current(i):
    """校验负载电流 (0~30A)"""
    return validate_range(i, 0, 30, '负载电流')


def validate_load_mode_value(mode, value):
    """校验负载各模式设定值范围
    CC: 0~30A, CV: 0~60V, CR: 0.01~1000Ω, CW/CP: 0~500W
    """
    ranges = {
        'CC': (0, 30, 'A'),
        'CV': (0, 60, 'V'),
        'CR': (0.01, 1000, 'Ω'),
        'CW': (0, 500, 'W'),
        'CP': (0, 500, 'W'),
    }
    if mode not in ranges:
        return False, '不支持的负载模式: %s' % mode
    lo, hi, unit = ranges[mode]
    return validate_range(value, lo, hi, '%s设定值(%s)' % (mode, unit))


def validate_dynamic_current(v):
    """校验动态负载电流 (0~30A)"""
    return validate_range(v, 0, 30, '动态负载电流')


def validate_dynamic_freq(f):
    """校验动态负载频率 (0.1~1000Hz)"""
    return validate_range(f, 0.1, 1000, '动态负载频率')


def validate_duty_cycle(d):
    """校验占空比 (0~100%)"""
    return validate_range(d, 0, 100, '占空比')


_QC_VOLTAGES = {5, 9, 12, 20}


def _exact_int(value):
    """Protocol selectors must not silently truncate fractional values."""
    number = float(value)
    if isinstance(value, bool) or not math.isfinite(number) or not number.is_integer():
        raise ValueError('expected finite integer')
    return int(number)


def validate_qc_voltage(v):
    """校验 QC2.0 电压必须是合法值之一 (5/9/12/20V)"""
    if v is None:
        return False, 'QC电压为空'
    try:
        vi = _exact_int(v)
    except (TypeError, ValueError, OverflowError):
        return False, 'QC电压不是有效整数: %s' % v
    if vi not in _QC_VOLTAGES:
        return False, 'QC电压=%dV 不是合法值，仅支持 5/9/12/20V' % vi
    return True, ''


def validate_qc3_voltage_mv(mv):
    """校验 QC3.0 电压 (3600~20000mV, 步进 200mV)"""
    ok, msg = validate_range(mv, 3600, 20000, 'QC3.0电压(mV)')
    if not ok:
        return False, msg
    try:
        mv_int = _exact_int(mv)
    except (TypeError, ValueError, OverflowError):
        return False, 'QC3.0 电压必须是整数 mV'
    if mv_int % 200 != 0:
        return False, 'QC3.0 电压必须是 200mV 的整数倍，当前 %dmV' % mv_int
    return True, ''


def validate_ufcs_pos(pos):
    """校验 UFCS pos 为非负整数"""
    if pos is None:
        return False, 'UFCS pos 为空'
    try:
        p = _exact_int(pos)
    except (TypeError, ValueError, OverflowError):
        return False, 'UFCS pos 不是有效整数: %s' % pos
    if p < 1:
        return False, 'UFCS pos=%d 必须 >= 1' % p
    return True, ''


def validate_ufcs_volt_mv(mv):
    """校验 UFCS 电压正数范围 (1~48000mV)"""
    return validate_range(mv, 1, 48000, 'UFCS电压(mV)')


def validate_ufcs_cur_ma(ma):
    """校验 UFCS 电流正数范围 (1~10000mA)"""
    return validate_range(ma, 1, 10000, 'UFCS电流(mA)')


_FCP_AFC_VOLTAGES = {5, 9, 12}


def validate_fcp_afc_voltage(v):
    """校验 FCP/AFC 电压必须是合法值之一 (5/9/12V)"""
    if v is None:
        return False, 'FCP/AFC电压为空'
    try:
        vi = _exact_int(v)
    except (TypeError, ValueError, OverflowError):
        return False, 'FCP/AFC电压不是有效整数: %s' % v
    if vi not in _FCP_AFC_VOLTAGES:
        return False, 'FCP/AFC电压=%dV 不是合法值，仅支持 5/9/12V' % vi
    return True, ''


def validate_scp_volt_mv(mv):
    """校验 SCP 电压正数范围 (1~20000mV)"""
    return validate_range(mv, 1, 20000, 'SCP电压(mV)')


def validate_scp_cur_ma(ma):
    """校验 SCP 电流正数范围 (1~10000mA)"""
    return validate_range(ma, 1, 10000, 'SCP电流(mA)')


def validate_efficiency(eff):
    """校验效率值 (0~100%)"""
    return validate_range(eff, 0, 100, '效率')


# ==================== 字符串校验 ====================
def validate_com_port(port):
    """校验 COM 口格式 (COM1~COM256)"""
    if not port or not isinstance(port, str):
        return False, 'COM 口为空'
    if not port.upper().startswith('COM'):
        return False, 'COM 口格式错误: %s' % port
    try:
        n = int(port[3:])
        if n < 1 or n > 256:
            return False, 'COM 口号超出范围: %s' % port
    except ValueError:
        return False, 'COM 口格式错误: %s' % port
    return True, ''


def validate_ip_address(ip):
    """校验 IP 地址格式"""
    if not ip or not isinstance(ip, str):
        return False, 'IP 地址为空'
    parts = ip.split('.')
    if len(parts) != 4:
        return False, 'IP 地址格式错误: %s' % ip
    for p in parts:
        try:
            n = int(p)
            if n < 0 or n > 255:
                return False, 'IP 地址段超出范围: %s' % ip
        except ValueError:
            return False, 'IP 地址格式错误: %s' % ip
    return True, ''


# ==================== 列表校验 ====================
def validate_non_empty_list(lst, name='list'):
    """校验列表非空"""
    if not lst or not isinstance(lst, list):
        return False, '%s 为空' % name
    return True, ''


def validate_vf_groups(vf_groups):
    """
    校验电压频率扫描组格式
    Args:
        vf_groups: [[组号, V, Hz], ...]
    Returns: (ok, msg)
    """
    ok, msg = validate_non_empty_list(vf_groups, 'vf_groups')
    if not ok:
        return False, msg
    for i, group in enumerate(vf_groups):
        if not isinstance(group, (list, tuple)) or len(group) < 3:
            return False, 'vf_groups[%d] 格式错误: %s' % (i, group)
        ok_v, msg_v = validate_ac_voltage(group[1])
        if not ok_v:
            return False, 'vf_groups[%d] %s' % (i, msg_v)
        ok_f, msg_f = validate_ac_frequency(group[2])
        if not ok_f:
            return False, 'vf_groups[%d] %s' % (i, msg_f)
    return True, ''


# ==================== 断言工具 (抛异常) ====================
def assert_range(value, min_val, max_val, name='value'):
    """断言数值在范围内, 否则抛 ParameterError"""
    ok, msg = validate_range(value, min_val, max_val, name)
    if not ok:
        raise ParameterError(param=name, value=value,
                             valid_range='[%s, %s]' % (min_val, max_val), detail=msg)
