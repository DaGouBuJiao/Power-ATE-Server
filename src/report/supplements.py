"""Measured record tables shared by HTML and retained DOCX template adapters."""
import json
import math
import re
from collections.abc import Mapping


def _thermal_channel(key):
    match = re.fullmatch(r'(?:temp\.)?ch([1-9]\d*)|([1-9]\d*)', str(key), re.IGNORECASE)
    return 'CH%s' % (match.group(1) or match.group(2)) if match else str(key)


def _thermal_name(names, channel, index=None):
    name = None
    if isinstance(names, (list, tuple)) and index is not None and index < len(names):
        name = names[index]
    elif isinstance(names, Mapping):
        name = names.get(channel)
        if name is None:
            name = next((value for key, value in names.items()
                         if _thermal_channel(key) == channel), None)
    return str(name).strip() if name is not None and str(name).strip() else channel


def _thermal_points(record):
    if not isinstance(record, Mapping):
        return {}
    names = record.get('names', record.get('channel_names'))
    values = record.get('temps')
    if not isinstance(values, (Mapping, list, tuple)):
        values = record.get('channels')
    points = {}
    if isinstance(values, (list, tuple)):
        count = max(len(values), len(names) if isinstance(names, (list, tuple)) else 0)
        for index in range(count):
            channel = 'CH%d' % (index + 1)
            points[channel] = (_thermal_name(names, channel, index), values[index] if index < len(values) else None)
    else:
        if not isinstance(values, Mapping):
            values = {key: value for key, value in record.items()
                      if re.fullmatch(r'(?:temp\.)?ch[1-9]\d*', str(key), re.IGNORECASE)}
        for key, value in values.items():
            channel = _thermal_channel(key)
            match = re.fullmatch(r'CH([1-9]\d*)', channel)
            index = int(match.group(1)) - 1 if match else None
            points[channel] = (_thermal_name(names, channel, index), value)
        if not values and isinstance(names, (list, tuple)):
            for index in range(len(names)):
                channel = 'CH%d' % (index + 1)
                points[channel] = (_thermal_name(names, channel, index), None)
    return points


def thermal_summary(records):
    """Summarize channels in one pass with memory proportional to channel count.

    First/last refer to finite readings in input order, not invented zero values.
    Physical channel IDs are stable even when labels change on every sample;
    only their first/last labels are retained. Equal names on different channels
    are never merged. Missing includes absent or invalid readings over the
    supplied sample stream. Inputs and their arrays remain untouched.
    """
    summaries = {}
    samples = 0
    for record in records or ():
        samples += 1
        for channel, (name, raw) in _thermal_points(record).items():
            summary = summaries.setdefault(channel, {
                'channel': channel, 'name': name, 'last_name': name, 'first': None, 'last': None,
                'maximum': None, 'valid_samples': 0,
            })
            summary['last_name'] = name
            if raw is None or isinstance(raw, bool):
                continue
            try:
                value = float(raw)
            except (ValueError, TypeError, OverflowError):
                continue
            if not math.isfinite(value):
                continue
            if summary['valid_samples'] == 0:
                summary['first'] = value
                summary['maximum'] = value
            summary['last'] = value
            summary['maximum'] = max(summary['maximum'], value)
            summary['valid_samples'] += 1
    return [dict(summary, missing_samples=samples - summary['valid_samples'])
            for summary in summaries.values()]


def _text(value):
    if value is None:
        return ''
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return str(value)


def supplemental_tables(records, *, include_waveforms=False):
    tables = []
    cp = records.get('cpscan') or []
    if cp:
        tables.append(('恒功率扫描实测数据',
            ['#', 'AC档', '设定电流(A)', '输出电压(V)', '输出电流(A)', '功率(W)', '掉电'],
            [[r.get('n'), '%sV/%sHz' % (r.get('ac_v', ''), r.get('ac_f', '')),
              r.get('cur'), r.get('vout'), r.get('iout'), r.get('power'),
              '是' if r.get('dropout') is True else '否' if r.get('dropout') is False else '']
             for r in cp]))
        tables.append(('恒功率扫描记录时间', ['#', '时间'],
                       [[r.get('n'), r.get('timestamp', '')] for r in cp]))
    fc = records.get('freecombo') or []
    if fc:
        fc_headers = ['#', '步骤', '标签', '仪器/动作', '有效', '读数', '时间']
        fc_identity_keys = ('case_type', 'case_id', 'canonical_n')
        fc_has_identity = any(any(key in r for key in fc_identity_keys) for r in fc)
        if fc_has_identity:
            fc_headers.extend(['用例类型', '用例ID', '原始编号'])
        fc_rows = []
        for r in fc:
            row = [r.get('n'), r.get('case_index', r.get('step_idx')), r.get('case_label', r.get('label')),
                   '%s/%s' % (r.get('instrument', ''), r.get('action', '')),
                   '是' if r.get('valid') is True else '否' if r.get('valid') is False else '',
                   _text(r.get('readings')), r.get('timestamp', '')]
            if fc_has_identity:
                row.extend(r.get(key) for key in fc_identity_keys)
            fc_rows.append(row)
        tables.append(('自由组合实测数据', fc_headers, fc_rows))
        tables.append(('自由组合动作参数', ['#', '参数'],
                       [[r.get('n'), _text(r.get('params'))] for r in fc]))
    if include_waveforms:
        schemas = {
            'short': ('短路保护实测记录', [('n', '#'), ('ac_v', 'AC(V)'), ('v_base', '基准电压(V)'),
                      ('v_drop', '短路电压(V)'), ('protected', '保护'), ('recovery_time', '恢复(s)')]),
            'primary_vds': ('原边Vds实测记录', [('n', '#'), ('ac_v', 'AC(V)'), ('load_current', '负载(A)'),
                            ('vmax', 'Vds(V)'), ('triggered', '触发'), ('valid', '有效')]),
            'secondary_vds': ('副边Vds实测记录', [('n', '#'), ('ac_v', 'AC(V)'), ('load_current', '负载(A)'),
                              ('vmax', 'Vds(V)'), ('triggered', '触发'), ('valid', '有效')]),
            'zvs': ('ZVS实测记录', [('n', '#'), ('ac_v', 'AC(V)'), ('load_current', '负载(A)'),
                    ('ch1_vmax', '原边Vds(V)'), ('ch2_vmax', '副边Vds(V)'), ('ch3_vmax', '副边Vgs(V)')]),
        }
        for kind, (title, columns) in schemas.items():
            points = records.get(kind) or []
            if points:
                tables.append((title, [label for _, label in columns],
                               [[r.get(key) for key, _ in columns] for r in points]))
                tables.append((title + '附件', ['#', '截图文件', '时间'],
                    [[r.get('n'), r.get('screenshot', ''), r.get('timestamp', '')] for r in points]))
    return tables
