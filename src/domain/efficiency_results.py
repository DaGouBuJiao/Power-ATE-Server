"""Pure statistics from the full efficiency snapshot, independent of UI pages."""
import math
import re
import statistics

_DECIMAL = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')
_JS_WHITESPACE = ('\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004'
                  '\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029'
                  '\u202f\u205f\u3000\ufeff')


def efficiency_number(value):
    """Read finite decimal legacy values without rewriting the raw snapshot."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip(_JS_WHITESPACE)
        if not _DECIMAL.fullmatch(value):
            return None
    elif not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def is_pd_cc_off_no_load(record):
    """Recognize explicit CC-off records, never infer them from 0 A alone.

    New flags describe the requested measurement kind; successful release still
    requires no_load_connection.state. Older records require that actual proof.
    """
    if not isinstance(record, dict):
        return False
    protocol = record.get('protocol') or record.get('fast_charge_protocol')
    if isinstance(protocol, str) and protocol.lower() not in ('', 'pd'):
        return False
    if record.get('shared_no_load') is True:
        return True
    if record.get('no_load') is True and record.get('no_load_mode') == 'km003c_cc_off':
        return True
    proof = record.get('no_load_connection')
    return (record.get('measurement_kind') == 'no_load'
            and record.get('measurement_source') == 'ac_input_only'
            and isinstance(proof, dict) and proof.get('state') == 'cc_released_verified')


def _explicit_protocol(record):
    values = [record[key] for key in ('protocol', 'fast_charge_protocol') if key in record]
    if not values or any(not isinstance(value, str) or not value.strip() for value in values):
        return None
    values = [value.strip().lower() for value in values]
    return values[0] if all(value == values[0] for value in values) else None


def is_adapter_no_load(record):
    """Recognize explicitly identified adapter no-load records, including failures."""
    return (isinstance(record, dict) and record.get('measurement_kind') == 'no_load'
            and record.get('no_load_mode') == 'adapter_output_open'
            and _explicit_protocol(record) == 'adapter')


def is_protocol_no_load(record):
    return (isinstance(record, dict) and record.get('measurement_kind') == 'no_load'
            and record.get('no_load_mode') == 'protocol_output_open'
            and _explicit_protocol(record) in ('qc', 'ufcs'))


def is_efficiency_no_load(record):
    return is_pd_cc_off_no_load(record) or is_adapter_no_load(record) or is_protocol_no_load(record)


def is_zero_load_setpoint(record):
    if not isinstance(record, dict):
        return False
    values = [efficiency_number(record[k]) for k in ('cur', 'I_set', 'i_set') if k in record]
    return bool(values) and all(value is not None and value == 0 for value in values)


def valid_efficiency(record):
    if (not isinstance(record, dict) or record.get('valid') is False
            or record.get('measurement_status') == 'failed' or is_efficiency_no_load(record)
            or is_zero_load_setpoint(record)):
        return False
    value = efficiency_number(record.get('eff')) if isinstance(record, dict) else None
    return value is not None and 0 <= value <= 100


def _percentile(values, fraction):
    position = (len(values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def _group(record, has_pd):
    if has_pd and record.get('pd_v') is not None:
        protocol = record.get('protocol') or record.get('fast_charge_protocol')
        label = protocol.upper() if protocol in ('pd', 'qc', 'ufcs') else '输出'
        try:
            return '%s %gV' % (label, float(record['pd_v']))
        except (ValueError, TypeError):
            return '%s %sV' % (label, record['pd_v'])
    try:
        return '%gV_%gHz' % (float(record.get('ac_v', 0)), float(record.get('ac_f', 50)))
    except (ValueError, TypeError):
        return '%sV_%sHz' % (record.get('ac_v', ''), record.get('ac_f', ''))


def efficiency_summary(records):
    result = {'ok': True, 'total': len(records)}
    if not records:
        return result
    values = sorted(efficiency_number(row['eff']) for row in records if valid_efficiency(row))
    result['eff_count'] = len(values)
    if not values:
        return result
    result.update(eff_min=round(values[0], 4), eff_max=round(values[-1], 4),
                  eff_avg=round(statistics.mean(values), 4), eff_std=round(statistics.pstdev(values), 4),
                  eff_median=round(_percentile(values, .5), 4),
                  eff_p25=round(_percentile(values, .25), 4), eff_p75=round(_percentile(values, .75), 4))
    groups = {}
    has_pd = any(isinstance(row, dict) and row.get('pd_v') is not None for row in records)
    for row in records:
        if not isinstance(row, dict) or is_efficiency_no_load(row) or is_zero_load_setpoint(row):
            continue
        group = groups.setdefault(_group(row, has_pd), {'count': 0, 'values': []})
        group['count'] += 1
        if valid_efficiency(row):
            group['values'].append(efficiency_number(row['eff']))
    result['groups'] = {key: {'count': group['count'], 'eff_min': round(min(group['values']), 4),
                             'eff_max': round(max(group['values']), 4),
                             'eff_avg': round(statistics.mean(group['values']), 4)}
                        for key, group in groups.items() if group['values']}
    return result
