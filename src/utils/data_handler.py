# -*- coding: utf-8 -*-
"""
数据处理工具: 单位转换、波形解析、统计计算

无业务逻辑, 全项目可复用。
"""
import math
import struct


# ==================== 单位转换 ====================
def v_to_mv(v):
    """V -> mV"""
    return v * 1000.0


def mv_to_v(mv):
    """mV -> V"""
    return mv / 1000.0


def a_to_ma(a):
    """A -> mA"""
    return a * 1000.0


def ma_to_a(ma):
    """mA -> A"""
    return ma / 1000.0


def w_to_mw(w):
    """W -> mW"""
    return w * 1000.0


def mw_to_w(mw):
    """mW -> W"""
    return mw / 1000.0


def dbm_to_w(dbm):
    """dBm -> W"""
    return 10 ** ((dbm - 30) / 10)


def w_to_dbm(w):
    """W -> dBm"""
    if w <= 0:
        return float('-inf')
    return 10 * math.log10(w) + 30


# ==================== 效率计算 ====================
def calc_efficiency(pin, pout):
    """
    计算效率 (%)
    Args:
        pin: 输入功率 (W)
        pout: 输出功率 (W)
    Returns:
        效率百分比, pin<=0 时返回 0
    """
    if not pin or pin <= 0:
        return 0.0
    return (pout / pin) * 100.0


def calc_pout(vout, iout):
    """计算输出功率 P=VI"""
    if vout is None or iout is None:
        return 0.0
    return vout * iout


# ==================== 统计计算 ====================
def mean(values):
    """算术平均值, 空列表返回 0"""
    if not values:
        return 0.0
    return sum(values) / len(values)


def stddev(values):
    """标准差 (样本标准差, n-1), 少于2个值返回 0"""
    n = len(values)
    if n < 2:
        return 0.0
    m = mean(values)
    variance = sum((x - m) ** 2 for x in values) / (n - 1)
    return math.sqrt(variance)


def min_max(values):
    """返回 (min, max), 空列表返回 (0, 0)"""
    if not values:
        return 0.0, 0.0
    return min(values), max(values)


def median(values):
    """中位数"""
    if not values:
        return 0.0
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2 == 0:
        return (s[mid - 1] + s[mid]) / 2
    return s[mid]


def p2p(values):
    """峰峰值 max-min"""
    if not values:
        return 0.0
    return max(values) - min(values)


def rms(values):
    """均方根值"""
    if not values:
        return 0.0
    return math.sqrt(sum(x * x for x in values) / len(values))


# ==================== 波形解析 ====================
def parse_waveform_v1(data_bytes, scale=1.0, offset=0.0):
    """
    解析波形二进制数据 (假设每个采样点 1 字节无符号)
    Args:
        data_bytes: 字节串
        scale: 量程比例
        offset: 偏移
    Returns:
        采样值列表
    """
    return [(b - 128) * scale + offset for b in data_bytes]


def parse_waveform_v2(data_bytes, scale=1.0, offset=0.0):
    """
    解析波形二进制数据 (假设每个采样点 2 字节有符号小端)
    """
    n = len(data_bytes) // 2
    values = struct.unpack('<%dh' % n, data_bytes[:n * 2])
    return [v * scale + offset for v in values]
