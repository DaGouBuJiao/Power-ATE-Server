"""Pure SCPI value and definite-length binary-block decoding."""
import re

UNIT_PREFIXES = (('M', 1000000.0), ('k', 1000.0), ('m', 0.001), ('u', 1e-06), ('µ', 1e-06), ('μ', 1e-06), ('n', 1e-09), ('p', 1e-12))


def matches_identity(text, manufacturer, models):
    fields = str(text).strip().split(',')
    return (len(fields) >= 2 and fields[0].strip().upper().startswith(manufacturer.upper())
        and fields[1].strip().upper() in {model.upper() for model in models})

def parse_binblock(data):
    """解析 IEEE 488.2 任意块: 跳过响应头回显, 从首个 b'#' 读 <N><长度>。

    返回 (payload: bytes, declared_len: int); 残缺/格式错 → None。
    payload 可能短于 declared_len (传输被 timeout 截断) — 调用方自查。
    """
    if not data:
        return None
    i = data.find(b'#')
    if i < 0 or i + 2 >= len(data):
        return None
    try:
        n_digits = int(data[i + 1:i + 2])
    except (ValueError, TypeError):
        return None
    if n_digits < 1 or n_digits > 9:
        return None
    hdr_end = i + 2 + n_digits
    if hdr_end > len(data):
        return None
    try:
        length = int(data[i + 2:hdr_end])
    except ValueError:
        return None
    if length < 4:
        return None
    return data[hdr_end:hdr_end + length], length

def parse_measurement(raw):
    """解析 SCPI 数值响应: 剥单位后缀并换算前缀到基本单位。

    '12.34mV'->0.01234, '1.234V'->1.234, '1.5kHz'->1500.0, '50.5%'->50.5。
    旧实现仅 rstrip('VHzS%vhzs ') 剥尾字母, 'mV'/'uV' 等会残留前缀字符
    导致 float() 抛 ValueError 静默返回 None —— 纹波恰是 mV 级,
    auto_scale/check_clipping 核心测量链路失效。解析失败返回 None。
    """
    if not raw:
        return None
    s = str(raw).strip()
    m = re.search(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', s)
    if not m:
        return None
    try:
        val = float(m.group(0))
    except ValueError:
        return None
    tail = s[m.end():].strip()
    mult = 1.0
    if tail:
        for prefix, factor in UNIT_PREFIXES:
            if tail.startswith(prefix):
                mult = factor
                break
    return val * mult

