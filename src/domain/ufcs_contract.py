"""Select a supported UFCS contract independently of the test load current."""
import math


def _finite(value):
    if isinstance(value, bool):
        raise ValueError('UFCS能力必须为有限数值')
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError('UFCS能力必须为有限数值') from error
    if not math.isfinite(result):
        raise ValueError('UFCS能力必须为有限数值')
    return result


def select_ufcs_contract(rows, voltage, load_current, total_power=None):
    """Return (PDO position, mV, mA); never modify the electronic-load target.

    Request a contract covering the load where possible. An intentional overload
    uses the largest supported contract instead of inventing a larger capability.
    """
    voltage = _finite(voltage)
    requested = _finite(load_current)
    if voltage <= 0 or requested < 0:
        raise ValueError('UFCS电压必须大于0，负载电流不能小于0')
    if not isinstance(rows, (tuple, list)) or not rows:
        raise ValueError('UFCS能力列表为空或格式无效')
    power = None
    if total_power is not None:
        power = _finite(total_power)
        if power < 0:
            raise ValueError('UFCS公布总功率不能小于0')
        power = power or None  # Legacy zero denotes no separate power limit.
    voltage_mv = int(round(voltage * 1000))
    actual_voltage = voltage_mv / 1000
    candidates = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            low = _finite(row.get('voltage_min', row.get('voltage')))
            high = _finite(row.get('voltage_max', row.get('voltage')))
            capacity = _finite(row.get('current'))
            position = _finite(row.get('pos'))
        except ValueError:
            continue
        if (low <= 0 or high < low or capacity <= 0 or not position.is_integer()
                or not 1 <= position <= 255 or not low <= voltage <= high
                or not low <= actual_voltage <= high):
            continue
        limit = min(capacity, power / actual_voltage) if power else capacity
        maximum_ma = int(math.floor(limit * 1000 + 1e-9))
        if maximum_ma > 0:
            candidates.append((int(position), maximum_ma))
    if not candidates:
        raise ValueError('UFCS PDO不支持%sV，未发送电压请求' % voltage)
    requested_ma = int(math.ceil(requested * 1000 - 1e-9))
    covering = [row for row in candidates if row[1] >= requested_ma] if requested > 0 else []
    position, maximum_ma = (min(covering) if covering else
                            min(candidates, key=lambda row: (-row[1], row[0])))
    contract_ma = min(requested_ma, maximum_ma) if requested_ma > 0 else maximum_ma
    return position, voltage_mv, contract_ma
