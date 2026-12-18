"""Pure KM003C response decoding; no serial/MQTT/native imports."""
import re

def find_pps_pdo(pdos, voltage_v):
    for p in pdos:
        if p["type"] == "PPS" and p["vmin"] <= voltage_v <= p["vmax"]:
            return p
    return None

def find_fixed_pdo(pdos, voltage_v):
    # 同一电压可能存在多个 PDO (如 20V/5A 与 20V/7A), 优先选最大电流者,
    # 使协商结果确定, 避免在 5A/7A 间抖动 (稳定性优化)
    cand = [p for p in pdos if p["type"] in ("Fixed", "EPR") and abs(p["vmin"] - voltage_v) < 0.5]
    if not cand:
        return None
    return max(cand, key=lambda p: p.get("imax", 0))

def parse_pdos(lines):
    pdos, mp = [], 0
    for line in lines:
        if len(line) > 200:
            continue
        m = re.match(r"max power\s+(\d+)W", line, re.I)
        if m:
            mp = int(m.group(1)); continue
        m = re.match(r"Fixed:\s+((?:\d+(?:\.\d+)?|\.\d+))V\s+((?:\d+(?:\.\d+)?|\.\d+))A", line)
        if m:
            v = float(m.group(1))
            pdos.append({"type": "Fixed" if v <= 20.5 else "EPR",
                         "vmin": v, "vmax": v, "imax": float(m.group(2))}); continue
        m = re.match(r"PPS:\s+((?:\d+(?:\.\d+)?|\.\d+))-((?:\d+(?:\.\d+)?|\.\d+))V\s+((?:\d+(?:\.\d+)?|\.\d+))A", line)
        if m:
            pdos.append({"type": "PPS", "vmin": float(m.group(1)),
                         "vmax": float(m.group(2)), "imax": float(m.group(3))}); continue
        m = re.match(r"EPR:\s+((?:\d+(?:\.\d+)?|\.\d+))V\s+((?:\d+(?:\.\d+)?|\.\d+))A", line, re.I)
        if m:
            v = float(m.group(1))
            pdos.append({"type": "EPR", "vmin": v, "vmax": v,
                         "imax": float(m.group(2))}); continue
        m = re.match(r"AVS:\s+((?:\d+(?:\.\d+)?|\.\d+))-((?:\d+(?:\.\d+)?|\.\d+))V\s+((?:\d+(?:\.\d+)?|\.\d+))([AW])", line, re.I)
        if m:
            vmin, vmax = float(m.group(1)), float(m.group(2))
            val, unit = float(m.group(3)), m.group(4).upper()
            imax = val / vmax if unit == "W" and vmax > 0 else val
            pdos.append({"type": "AVS", "vmin": vmin, "vmax": vmax, "imax": imax})
    spr_fixed = [p for p in pdos if p["type"] == "Fixed"]
    pps = [p for p in pdos if p["type"] == "PPS"]
    avs = [p for p in pdos if p["type"] == "AVS"]
    epr = [p for p in pdos if p["type"] == "EPR"]
    ordered = spr_fixed + pps + avs + epr
    for i, p in enumerate(ordered, 1):
        p["pos"] = i
    return ordered, mp

def parse_ready_mv(lines):
    for l in lines:
        m = re.search(r'ready:(\d+)mV,(\d+)mA', l, re.IGNORECASE)
        if m:
            return int(m.group(1)), int(m.group(2))
    return 0, 0


def parse_status(lines):
    """Return measured mV/mA, including genuine zeros, or None without a reply."""
    voltage = current = None
    for line in lines:
        if len(line) > 200:
            continue
        if re.search(r'\b(?:error|failed|failure)\b', line, re.I):
            return None
        ready = re.search(r'\bready:\s*(\d+)\s*mV,\s*(\d+)\s*mA\b', line, re.I)
        if ready:
            voltage, current = int(ready.group(1)), int(ready.group(2))
            continue
        measured_v = re.search(r'(?<![\d.\-])(\d+)\s*mV\b', line, re.I)
        measured_a = re.search(r'(?<![\d.\-])(\d+)\s*mA\b', line, re.I)
        if measured_v:
            voltage = int(measured_v.group(1))
        if measured_a:
            current = int(measured_a.group(1))
    return (voltage, current) if voltage is not None and current is not None else None

def parse_ufcs_pdo_line(line):
    # 修复166续76 (backlog #25): UFCS PDO 解析行长上限 — 上游 send_cmd 只有时间上限,
    # 固件垃圾可能在读窗口内撑出超长单行; 8 分支正则虽行首锚定, 超长行仍白白消耗 CPU
    # 并放大日志。超限一律按解析失败处理: 返回 None 与既有失败语义一致 (调用方跳过该行继续)。
    if len(line) > 200:
        return None
    m = re.match(r'Num(\d+):\s*((?:\d+(?:\.\d+)?|\.\d+))\s*-\s*((?:\d+(?:\.\d+)?|\.\d+))V\s*((?:\d+(?:\.\d+)?|\.\d+))A', line)
    if m:
        return {'pos': int(m.group(1)), 'voltage_min': float(m.group(2)),
                'voltage_max': float(m.group(3)), 'current': float(m.group(4)),
                'power': round(float(m.group(3)) * float(m.group(4)), 2)}
    m = re.match(r'.*?#(\d+):\s*((?:\d+(?:\.\d+)?|\.\d+))\s*V\s+((?:\d+(?:\.\d+)?|\.\d+))\s*A\s*\(((?:\d+(?:\.\d+)?|\.\d+))\s*W\)', line)
    if m:
        return {'pos': int(m.group(1)), 'voltage': float(m.group(2)),
                'current': float(m.group(3)), 'power': float(m.group(4))}
    m = re.match(r'.*?#(\d+):\s*((?:\d+(?:\.\d+)?|\.\d+))\s*V\s+((?:\d+(?:\.\d+)?|\.\d+))\s*A', line)
    if m:
        v, c = float(m.group(2)), float(m.group(3))
        return {'pos': int(m.group(1)), 'voltage': v, 'current': c, 'power': v * c}
    m = re.match(r'.*?#(\d+):\s*(\d+)\s*mV\s+(\d+)\s*mA', line, re.I)
    if m:
        v = int(m.group(2)) / 1000.0
        c = int(m.group(3)) / 1000.0
        return {'pos': int(m.group(1)), 'voltage': v, 'current': c, 'power': v * c}
    m = re.match(r'^\s*((?:\d+(?:\.\d+)?|\.\d+))\s*V\s+((?:\d+(?:\.\d+)?|\.\d+))\s*A\s*\(((?:\d+(?:\.\d+)?|\.\d+))\s*W\)', line)
    if m:
        return {'pos': 0, 'voltage': float(m.group(1)),
                'current': float(m.group(2)), 'power': float(m.group(3))}
    m = re.match(r'^\s*((?:\d+(?:\.\d+)?|\.\d+))\s*V\s+((?:\d+(?:\.\d+)?|\.\d+))\s*A', line)
    if m:
        v, c = float(m.group(1)), float(m.group(2))
        return {'pos': 0, 'voltage': v, 'current': c, 'power': v * c}
    m = re.match(r'^\s*(\d+)\s*mV\s+(\d+)\s*mA', line, re.I)
    if m:
        v = int(m.group(1)) / 1000.0
        c = int(m.group(2)) / 1000.0
        return {'pos': 0, 'voltage': v, 'current': c, 'power': v * c}
    m = re.match(r'^\s*((?:\d+(?:\.\d+)?|\.\d+))\s*V\s*/\s*((?:\d+(?:\.\d+)?|\.\d+))\s*A', line)
    if m:
        v, c = float(m.group(1)), float(m.group(2))
        return {'pos': 0, 'voltage': v, 'current': c, 'power': v * c}
    return None

