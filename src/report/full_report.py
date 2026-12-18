"""Self-contained measured report with separate, escaped DSH interpretation.

Consumes one supplied snapshot. No instrument or model calls; no invented
product specifications or automatic compliance conclusions.
"""
import base64
from datetime import datetime, timedelta, timezone
import html
import io
import json
import math
import re
from collections.abc import Mapping
from pathlib import Path

from src.domain.test_types import TEST_TYPES, normalize_test_type
from src.domain.efficiency_results import valid_efficiency, is_efficiency_no_load, is_zero_load_setpoint
from src.report.efficiency_records import (efficiency_display_record, no_load_label,
                                          no_load_observation, no_load_table)
from src.report.supplements import _thermal_points, thermal_summary
from src.report.record_order import ordered_test_records
from src.report.harmonics import (HARMONICS_DETAIL_HEADERS, HARMONICS_DETAIL_TITLE,
                                  HARMONICS_METRICS, HARMONICS_SETTINGS, spectrum_rows)

_LABELS = {item.id: item.label for item in TEST_TYPES}
_LABELS.update(ocp='过流测试', aging='老化温度', waveform='波形分析')
_ALIASES = {'vds_primary': 'primary_vds', 'vds_secondary': 'secondary_vds'}
_ORDER = tuple(item.id for item in TEST_TYPES)
_IMAGE_LIMIT = 32 * 1024 * 1024
MAX_PRINT_COLS = 7
CHINA_TIME = timezone(timedelta(hours=8))
TEMPLATE_ID = 'reference-v2'


def _esc(value):
    return html.escape('' if value is None else str(value), quote=True)


def _finite(value):
    if value is None or isinstance(value, bool) or value == '':
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _fnum(value, nd=None):
    """Finite measurement text; preserve zero, never manufacture a zero."""
    number = _finite(value)
    if number is None:
        return ''
    if nd is not None:
        return f'{number:.{nd}f}'
    if isinstance(value, int):
        return str(value)
    return f'{number:.6f}'.rstrip('0').rstrip('.') if abs(number) < 1e8 else f'{number:.8g}'


def _clean_json(value):
    if isinstance(value, Mapping):
        return {str(key): _clean_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean_json(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _json(value):
    return json.dumps(_clean_json(value), ensure_ascii=False, allow_nan=False,
                      separators=(',', ':'), default=str)


def _boolean(value):
    return '是' if value is True else '否' if value is False else ''


def china_timestamp(value=None):
    """Convert an instant, not its label; legacy naive values use the producer's local zone."""
    if value is None:
        instant = datetime.now(CHINA_TIME)
    elif isinstance(value, datetime):
        instant = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        instant = datetime.fromtimestamp(value, timezone.utc)
    elif isinstance(value, str):
        try:
            instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return value + '（时间格式或时区未提供）'
    else:
        return '未提供'
    if instant.tzinfo is None:
        instant = instant.astimezone()
    return instant.astimezone(CHINA_TIME).strftime('%Y-%m-%d %H:%M:%S UTC+08:00')


def _failure_reason(record):
    reasons = [record.get('error_reason'), record.get('failure_reason')]
    if record.get('valid') is False:
        reasons.append(record.get('quality_reason'))
    return '；'.join(dict.fromkeys(str(value) for value in reasons if value))


def _cell(value):
    return '<td>%s</td>' % _esc(value)


def _table(headers, rows, *, kind='', suffix='', record_numbers=None):
    head = ''.join('<th scope="col">%s</th>' % _esc(label) for label in headers)
    body = []
    for index, row in enumerate(rows):
        identity = '' if record_numbers is None else ' data-source-record-n="%s"' % _esc(record_numbers[index])
        cells = []
        for column, value in enumerate(row):
            if column == 0 and record_numbers is not None:
                cells.append('<td title="原记录号：%s">%s</td>' % (_esc(record_numbers[index]), _esc(value)))
            else:
                cells.append(_cell(value))
        body.append('<tr%s>%s</tr>' % (identity, ''.join(cells)))
    return ('<div class="table-scroll"><table class="rt" data-kind="%s">'
            '<caption>%s</caption><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
            % (_esc(kind), _esc(suffix), head, ''.join(body)))


def _wrap_table(headers, rows, fixed=1, var_per=None, max_cols=MAX_PRINT_COLS, *, kind='', record_numbers=None):
    """Repeat identity in narrow tables so printed columns remain legible."""
    if len(headers) <= max_cols:
        return _table(headers, rows, kind=kind, record_numbers=record_numbers)
    per = var_per or max(1, max_cols - fixed)
    groups = [list(range(fixed)) + list(range(start, min(start + per, len(headers))))
              for start in range(fixed, len(headers), per)]
    return ''.join(_table([headers[index] for index in group],
                         [[row[index] for index in group] for row in rows], kind=kind,
                         suffix='', record_numbers=record_numbers)
                   for part, group in enumerate(groups))


def _image(path):
    """Embed raster bytes only, never remote resources or executable SVG."""
    if not isinstance(path, str) or not path:
        return '', '未提供截图'
    try:
        source = Path(path)
        if not source.is_file():
            return '', '截图文件不存在'
        if source.stat().st_size > _IMAGE_LIMIT:
            return '', '截图大于 32 MB，未嵌入；原文件仍保留'
        with source.open('rb') as stream:
            data = stream.read(_IMAGE_LIMIT + 1)
        if len(data) > _IMAGE_LIMIT:
            return '', '截图大于 32 MB，未嵌入；原文件仍保留'
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            mime = 'image/png'
        elif data.startswith(b'\xff\xd8\xff'):
            mime = 'image/jpeg'
        elif data.startswith((b'GIF87a', b'GIF89a')):
            mime = 'image/gif'
        elif data.startswith(b'RIFF') and data[8:12] == b'WEBP':
            mime = 'image/webp'
        elif data.startswith(b'BM'):
            from PIL import Image
            with Image.open(io.BytesIO(data)) as image:
                buffer = io.BytesIO()
                image.convert('RGB').save(buffer, format='PNG')
                data = buffer.getvalue()
            mime = 'image/png'
        else:
            return '', '截图格式无法嵌入'
        return 'data:%s;base64,%s' % (mime, base64.b64encode(data).decode('ascii')), ''
    except (OSError, ValueError):
        return '', '截图文件无法读取'


_SCHEMAS = {
    'efficiency': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
                   ('pd_v', '协议电压(V)'), ('cur', '设定电流(A)'), ('pin', '输入功率(W)'),
                   ('vout', '输出电压(V)'), ('iout', '输出电流(A)'), ('pout', '输出功率(W)'),
                   ('eff', '效率(%)'), ('thd', 'THD(%)'), ('pf', '功率因数'),
                   ('measurement_method', '采样方式'), ('samples', '有效采样数'),
                   ('measurement_duration_s', '采样时长(s)'), ('integration_s', '积分时长(s)'),
                   ('integration_windows', '积分窗口数'), ('converged', '收敛'),
                   ('quality_reason', '采样质量说明')],
    'harmonics': [('n', '#'), *HARMONICS_SETTINGS, *HARMONICS_METRICS],
    'short_power': [('n', '#'), ('protocol', '协议'), ('rated_voltage', '额定电压(V)'),
                    ('rated_current', '额定电流(A)'), ('rated_power_w', '额定功率(W)'),
                    ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
                    ('pre_short_load', '工况'), ('vds_peak_v', '原边Vds峰值(V)'),
                    ('pin_avg_w', '平均输入功率(W)'), ('integration_s', '硬件积分时长(s)'),
                    ('protection_threshold_v', 'SHORT钳位阈值(V)'), ('protected', 'SHORT低压钳位'),
                    ('recovered', '额定输出恢复'), ('passed', '通过'),
                    ('quality_reason', '质量与判定说明'), ('duration', '耗时(s)')],
    'brown': [('n', '#'), ('protocol', '协议'), ('rated_voltage', '额定电压(V)'),
              ('rated_current', '额定电流(A)'), ('rated_power_w', '额定功率(W)'),
              ('brown_in_v', 'Brown-in实测(V)'), ('brown_out_v', 'Brown-out实测(V)'),
              ('brown_in_limit', 'Brown-in上限(V)'), ('brown_out_limit', 'Brown-out上限(V)'),
              ('brown_in_pass', 'Brown-in通过'), ('brown_out_pass', 'Brown-out通过'),
              ('bus_voltage_v', 'PFC母线模型(V)'), ('capacitance_uf', '模型电容(μF)'),
              ('load_ratio', '负载比例'), ('passed', '通过'),
              ('quality_reason', '质量与判定说明'), ('duration', '耗时(s)')],
    'ripple': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
               ('pd_v', '协议电压(V)'), ('cur', '设定电流(A)'), ('vout', '输出电压(V)'),
               ('vpp', '纹波Vpp(mV)'), ('v_load', '负载电压(V)'), ('i_load', '负载电流(A)')],
    'dynamic': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
                ('pd_v', '协议电压(V)'), ('cur_low', '低电流(A)'), ('cur_high', '高电流(A)'),
                ('freq_hz', '跳变频率(Hz)'), ('vout', '输出电压(V)'), ('vpp', 'Vpp(V)'),
                ('vmax', '最高电压(V)'), ('vmin', '最低电压(V)'), ('duration', '测点耗时(s)')],
    'ocp': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
            ('pd_v', '协议电压(V)'), ('start_current', '起始电流(A)'), ('step_current', '步进(A)'),
            ('max_current', '上限电流(A)'), ('ocp_current', '过流点电流(A)'),
            ('ocp_voltage', '过流点电压(V)'), ('trip_time', '跳变时间(s)'), ('v_baseline', '基准电压(V)')],
    'cpscan': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
               ('cur', '设定电流(A)'), ('vout', '输出电压(V)'), ('iout', '输出电流(A)'),
               ('power', '输出功率(W)'), ('dropout', '掉电')],
    'short': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
              ('pd_v', '协议电压(V)'), ('type', '工况'), ('pre_current', '预设电流(A)'),
              ('v_base', '基准电压(V)'), ('v_drop', '短路电压(V)'), ('protected', '保护生效'),
              ('recovery_time', '恢复时间(s)')],
    'vds_primary': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
                    ('type', '工况'), ('load_current', '负载电流(A)'), ('vmax', 'Vds最高电压(V)'),
                    ('vmax_pre', '预扫描电压(V)'), ('triggered', '已触发')],
    'vds_secondary': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
                      ('type', '工况'), ('load_current', '负载电流(A)'), ('vmax', 'Vds最高电压(V)'),
                      ('vmax_pre', '预扫描电压(V)'), ('triggered', '已触发')],
    'zvs': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'), ('pd_v', '协议电压(V)'),
            ('type', '工况'), ('load_current', '负载电流(A)'), ('ch1_vmax', '原边Vds最高电压(V)'),
            ('ch2_vmax', '副边Vds最高电压(V)'), ('ch3_vmax', '副边Vgs最高电压(V)'), ('note', '备注')],
    'cs': [('n', '#'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'), ('pd_v', '协议电压(V)'),
           ('type', '工况'), ('load_current', '负载电流(A)'), ('scale', '垂直档位(V/div)'),
           ('vmax', 'CS最高电压(V)')],
    'waveform': [('n', '#'), ('channel', '通道'), ('type', '分析类型'), ('note', '备注')],
}
_TEXT_FIELDS = {'protocol', 'type', 'measurement_method', 'quality_reason', 'note', 'channel', 'pre_short_load'}
_HARMONICS_MEASURED = {key for key, _ in HARMONICS_METRICS}
_BOOL_FIELDS = {'converged', 'dropout', 'protected', 'triggered', 'recovered', 'passed', 'brown_in_pass', 'brown_out_pass'}


def _measurement_tables(kind, records, *, display_sequence=False):
    columns = [column for column in _SCHEMAS[kind]
               if column[0] == 'n' or any(column[0] in row for row in records)]
    columns += [('valid', '记录有效性'), ('error_reason', '失败原因'), ('timestamp', '时间')]
    has_no_load = kind == 'efficiency' and any(is_efficiency_no_load(record) for record in records)
    if has_no_load:
        columns += [('no_load_label', '测量工况'), ('vbus_before', 'VBUS积分前(V)'), ('vbus_after', 'VBUS积分后(V)')]
    rows = []
    for index, record in enumerate(records, 1):
        if has_no_load:
            record = efficiency_display_record(record)
        row = []
        for key, _ in columns:
            value = record.get(key)
            if key == 'n':
                text = str(index) if display_sequence else '' if value is None else str(value)
            elif kind == 'ocp' and key == 'ocp_current':
                text = '' if value is None else '%s（%s）' % (value, '已确认' if record.get('confirmed') is True else '候选，未确认')
            elif key == 'valid':
                text = '有效' if value is True else '无效' if value is False else '未标记'
            elif kind == 'harmonics' and record.get('valid') is not True and key in _HARMONICS_MEASURED:
                text = ''
            elif key in _BOOL_FIELDS:
                text = _boolean(value)
            elif key == 'error_reason':
                text = _failure_reason(record)
            elif key == 'no_load_label':
                text = no_load_label(record)
            elif key in ('vbus_before', 'vbus_after'):
                value = no_load_observation(record, key.removeprefix('vbus_')) if is_efficiency_no_load(record) else None
                text = format(value, '.9g') if value is not None else ''
            elif key in ('pin', 'vout', 'iout', 'pout') and is_efficiency_no_load(record):
                value = _finite(value)
                text = format(value, '.9g') if value is not None else ''
            elif key in _TEXT_FIELDS or key == 'timestamp':
                text = {'steady': '稳态平均', 'integration': '功率积分'}.get(value, value) if key == 'measurement_method' else value
            elif kind == 'ripple' and key == 'vpp':
                number = _finite(value)
                text = _fnum(number * 1000, 1) if number is not None else ''
            elif key == 'eff':
                text = _fnum(value, 4).rstrip('0').rstrip('.')
            elif kind == 'brown' and key in ('brown_in_v', 'brown_out_v'):
                text = _fnum(value, 1)
            else:
                text = _fnum(value)
            row.append(text)
        rows.append(row)
    labels = ['序号' if key == 'n' and display_sequence else label for key, label in columns]
    identities = [record.get('n') for record in records] if display_sequence else None
    return _wrap_table(labels, rows, kind=kind, record_numbers=identities)


def _freecombo_tables(records, *, display_sequence=False):
    number_label = '序号' if display_sequence else '#'
    headers = [number_label, '步骤', '标签', '仪器/动作', '有效', '读数', '时间']
    identities = ('case_type', 'case_id', 'canonical_n')
    has_identity = any(any(key in record for key in identities) for record in records)
    if has_identity:
        headers += ['用例类型', '用例ID', '原始编号']
    rows = []
    for index, record in enumerate(records, 1):
        row = [index if display_sequence else record.get('n'), record.get('case_index', record.get('step_idx')),
               record.get('case_label', record.get('label')),
               '%s/%s' % (record.get('instrument', ''), record.get('action', '')),
               _boolean(record.get('valid')), _json(record.get('readings')) if record.get('readings') is not None else '',
               record.get('timestamp', '')]
        if has_identity:
            row += [record.get(key) for key in identities]
        rows.append(row)
    identities = [record.get('n') for record in records] if display_sequence else None
    return (_table(headers, rows, kind='freecombo', record_numbers=identities)
            + _table([number_label, '动作参数', '失败原因'],
                     [[index if display_sequence else row.get('n'), _json(row.get('params')) if row.get('params') is not None else '',
                       _failure_reason(row)] for index, row in enumerate(records, 1)],
                     kind='freecombo-params', record_numbers=identities))


def _aging_tables(records, *, display_sequence=False):
    summaries = thermal_summary(records)
    heads = ['通道', '测点名称', '起始(°C)', '最终(°C)', '最高(°C)', '有效样本', '缺失样本']
    summary_rows = [[row['channel'], row['name'] if row['name'] == row['last_name']
                     else row['name'] + ' → ' + row['last_name'],
                     _fnum(row['first'], 1), _fnum(row['last'], 1), _fnum(row['maximum'], 1),
                     row['valid_samples'], row['missing_samples']] for row in summaries]
    body = _table(heads, summary_rows, kind='aging-summary')
    body += '<p class="muted">起始、最终和最高均取有效温度样本；缺失样本不补零。全部采样记录如下。</p>'
    channels = [row['channel'] for row in summaries]
    columns = [('n', '序号' if display_sequence else '#'), ('ts', '时间'), ('elapsed', '累计时间(s)'), ('stage', '阶段'),
               ('point', '工况'), ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'),
               ('vout', '输出电压(V)'), ('iout', '输出电流(A)')]
    rows = []
    for index, record in enumerate(records, 1):
        points = _thermal_points(record)
        values = []
        for key, _ in columns:
            value = record.get('ts', record.get('timestamp')) if key == 'ts' else record.get(key)
            if key == 'n' and display_sequence:
                value = index
            values.append(_fnum(value) if key in ('elapsed', 'ac_v', 'ac_f', 'vout', 'iout') else value)
        values += [_fnum(points.get(channel, ('', None))[1], 1) for channel in channels]
        rows.append(values)
    identities = [record.get('n') for record in records] if display_sequence else None
    return body + _wrap_table([label for _, label in columns] + [channel + '(°C)' for channel in channels],
                              rows, fixed=2, kind='aging', record_numbers=identities)


def _screenshots(kind, records):
    figures = []
    seen = set()
    for index, record in enumerate(records):
        path = record.get('screenshot')
        if not isinstance(path, str) or not path or path in seen:
            continue
        seen.add(path)
        source, error = _image(path)
        caption = '%s · 记录 #%s' % (_LABELS[kind], record.get('n', index + 1))
        image = '<img loading="lazy" src="%s" alt="%s">' % (source, _esc(caption)) if source else '<p class="missing-shot">%s</p>' % _esc(error)
        figures.append('<figure>%s<figcaption>%s</figcaption></figure>' % (image, _esc(caption)))
    return '<div class="shots">%s</div>' % ''.join(figures) if figures else ''


def _ac_key(record):
    return _finite(record.get('ac_v')), _finite(record.get('ac_f'))


def _ac_label(key):
    voltage, frequency = key
    return '%s V / %s Hz' % (_fnum(voltage) or '未记录', _fnum(frequency) or '未记录')


def _voltage_key(record):
    return _finite(record.get('pd_v'))


def _voltage_label(voltage):
    return _fnum(voltage) + ' V' if voltage is not None else '适配器'


def _group_records(records, key):
    groups = {}
    for record in records:
        groups.setdefault(key(record), []).append(record)
    return groups


def _condition_text(kind, records):
    fields = {'ripple': [('scope_channel', '示波器通道'), ('scope_coupling', '耦合'),
                         ('scope_bandwidth', '带宽'), ('scope_timebase', '时基(s/div)')],
              'dynamic': [('freq_hz', '跳变频率(Hz)'), ('duty_pct', '占空比(%)'),
                          ('cur_low', '低电流(A)'), ('cur_high', '高电流(A)')],
              'ocp': [],
              'aging': [('stage', '阶段'), ('point', '工况')],
              'efficiency': []}.get(kind, [])
    conditions = []
    for field, label in fields:
        values = list(dict.fromkeys(_fnum(row[field]) if _finite(row[field]) is not None
                                   else {'load': '负载老化', 'cool': '冷却', 'warmup': '预热'}.get(str(row[field]), str(row[field]))
                                   for row in records if row.get(field) is not None))
        if values:
            conditions.append(label + '：' + ' / '.join(values))
    return '<p class="condition"><b>测试条件：</b>%s。</p>' % _esc('；'.join(conditions)) if conditions else ''


def _load_reference(records):
    if any(_finite(row.get(key)) is not None for row in records
           for key in ('load_pct', 'load_percentage', 'percentage')):
        return None, '按记录中保存的负载百分比归组；不从当前页面配置补历史额定值'
    ratings = {_finite(row.get('rated_current', row.get('full_load_current')))
               for row in records}
    ratings.discard(None)
    if len(ratings) == 1 and next(iter(ratings)) > 0:
        return next(iter(ratings)), '按记录中保存的额定满载电流归一化'
    currents = sorted({_finite(row.get('cur')) for row in records
                       if _finite(row.get('cur')) is not None and _finite(row.get('cur')) > 0})
    if len(currents) >= 5:
        maximum = currents[-1]
        expected = (.1, .25, .5, .75, 1)
        if all(any(abs(current / maximum - fraction) <= .006 for current in currents)
               for fraction in expected):
            return maximum, '按最高已测设定电流识别完整五点序列；额定电流未保存，不作为法规判定'
    return None, '额定负载信息不足，未能识别完整四点平均及10%负载点'


def _load_fraction(record, reference):
    for key in ('load_pct', 'load_percentage', 'percentage'):
        fraction = _finite(record.get(key))
        if fraction is not None:
            return fraction / 100 if fraction > 1 else fraction
    current = _finite(record.get('cur'))
    return current / reference if current is not None and reference else None


def _efficiency_summary_rows(groups):
    rows, notes = [], []
    for voltage, records in groups.items():
        reference, note = _load_reference(records)
        notes.append(_voltage_label(voltage) + '：' + note)
        fractions = (.25, .5, .75, 1, .1)
        means = []
        for fraction in fractions:
            values = [_finite(row.get('eff')) for row in records
                      if valid_efficiency(row) and _load_fraction(row, reference) is not None
                      and abs(_load_fraction(row, reference) - fraction) <= .006]
            means.append(sum(values) / len(values) if values else None)
        average = sum(means[:4]) / 4 if all(value is not None for value in means[:4]) else None
        rows.append([_voltage_label(voltage)] + [_fnum(value, 2) if value is not None else '—' for value in means[:4]]
                    + [_fnum(average, 2) if average is not None else '—',
                       _fnum(means[4], 2) if means[4] is not None else '—'])
    return rows, notes


def _sorted_voltages(records):
    return sorted(_group_records(records, _voltage_key).items(),
                  key=lambda item: (item[0] is None, item[0] or 0))


def _efficiency_tables(records, ac):
    """The reference's single table, with measured current and merged means."""
    groups = _sorted_voltages(records)
    total = len(records)
    parts = ['<p class="table-caption">Vin=%sV/%sHz</p>' %
             (_esc(_fnum(ac[0]) or '—'), _esc(_fnum(ac[1]) or '—')),
             '<div class="table-scroll"><table class="rt efficiency-table" data-kind="efficiency-grouped">'
             '<colgroup><col style="width:15%"><col style="width:12%"><col style="width:13%">'
             '<col style="width:12%"><col style="width:14%"><col style="width:14%"><col style="width:20%"></colgroup>'
             '<thead><tr><th>Vac<br>(V/Hz)</th><th>Vset (V)</th><th>Vbus (V)</th><th>Iout (A)</th>'
             '<th>Pin (W)</th><th>Eff</th><th>Ave Eff–4<br>Point&amp;<br>10% load</th></tr></thead><tbody>']
    for voltage_index, (voltage, group) in enumerate(groups):
        group = sorted(group, key=lambda row: -(_finite(row.get('cur')) or 0))
        summary, _ = _efficiency_summary_rows({voltage: group})
        reference, _ = _load_reference(group)
        mean_rows = [i for i, row in enumerate(group) if _load_fraction(row, reference) is not None
                     and any(abs(_load_fraction(row, reference) - fraction) <= .006 for fraction in (.25, .5, .75, 1))]
        ten_rows = [i for i, row in enumerate(group) if _load_fraction(row, reference) is not None
                    and abs(_load_fraction(row, reference) - .1) <= .006]
        spans = {}
        for indices, value in ((mean_rows, summary[0][-2]), (ten_rows, summary[0][-1])):
            if indices and indices == list(range(indices[0], indices[-1] + 1)):
                spans[indices[0]] = (len(indices), value + '%' if value != '—' else '—')
        covered = {i for start, (span, _) in spans.items() for i in range(start + 1, start + span)}
        for index, row in enumerate(group):
            parts.append('<tr data-record-n="%s">' % _esc(row.get('n')))
            if voltage_index == 0 and index == 0:
                parts.append('<td class="ac-input" rowspan="%d">%sV/%sHz</td>' % (total, _esc(_fnum(ac[0]) or '—'), _esc(_fnum(ac[1]) or '—')))
            if index == 0:
                parts.append('<td rowspan="%d">%s</td>' % (len(group), _esc(_voltage_label(voltage).replace(' ', ''))))
            for key, decimals in (('vout', 3), ('iout', 3), ('pin', 3)):
                parts.append(_cell(_fnum(row.get(key), decimals) or '—'))
            parts.append(_cell((_fnum(row.get('eff'), 2) + '%') if valid_efficiency(row) and _finite(row.get('eff')) is not None else '—'))
            if index in spans:
                span, value = spans[index]
                parts.append('<td rowspan="%d" data-kind="efficiency-average">%s</td>' % (span, _esc(value)))
            elif index not in covered:
                parts.append(_cell('—'))
            parts.append('</tr>')
    parts.append('</tbody></table></div>')
    return ''.join(parts)


def _matrix(kind, records):
    ac_groups = sorted(_group_records(records, _ac_key).items(), key=lambda item: (item[0][0] is None, item[0][0] or 0))
    voltages = [item[0] for item in _sorted_voltages(records)]
    metric = {'ripple': ('vpp', 'mV', 1000), 'dynamic': ('vpp', 'V', 1),
              'ocp': ('ocp_current', 'A', 1)}[kind]
    name = {'ripple': 'Ripple Voltage', 'dynamic': 'Dynamic Load', 'ocp': 'Output Current'}[kind]
    head = '<tr><th></th><th colspan="%d">%s</th></tr><tr><th>Input Voltage</th>%s</tr>' % (
        len(voltages), name, ''.join('<th>%s</th>' % _esc(_voltage_label(v).replace(' ', '')) for v in voltages))
    body = []
    for ac, group in ac_groups:
        grouped = {v: sorted([r for r in group if _voltage_key(r) == v], key=lambda r: _finite(r.get('cur')) or 0) for v in voltages}
        cases = max((len(items) for items in grouped.values()), default=1)
        for case in range(cases):
            load_values = sorted({_finite(items[case].get('cur')) for items in grouped.values() if case < len(items) and _finite(items[case].get('cur')) is not None})
            input_label = '%sV/%sHz' % (_fnum(ac[0]) or '—', _fnum(ac[1]) or '—')
            if cases > 1 and load_values:
                input_label += '\n%sA' % '/'.join(_fnum(value) for value in load_values)
            cells = [_cell(input_label)]
            for voltage in voltages:
                matching = grouped[voltage]
                if case >= len(matching):
                    cells.append(_cell('—'))
                    continue
                record = matching[case]
                value = _finite(record.get(metric[0]))
                failed = record.get('valid') is False or record.get('confirmed') is False or bool(_failure_reason(record))
                if failed:
                    text = '未确认' if kind == 'ocp' else '测量无效'
                else:
                    text = _fnum(value * metric[2], 1 if kind == 'ripple' else 2) + metric[1] if value is not None else '—'
                cells.append(_cell(text))
            body.append('<tr>%s</tr>' % ''.join(cells))
    return ('<div class="table-scroll"><table class="rt matrix-table" data-kind="%s-matrix"><thead>%s</thead><tbody>%s</tbody></table></div>'
            % (kind, head, ''.join(body)))


def _svg_chart(series, title, x_label, y_label, *, percent=False):
    """Reference-style offline graph. Only measured points receive value labels."""
    points = [point for item in series for point in item['points'] if point is not None]
    if not points:
        return '<p>—</p>'
    xmin, xmax = min(point[0] for point in points), max(point[0] for point in points)
    ymin, ymax = min(point[1] for point in points), max(point[1] for point in points)
    categories = sorted({point[0] for point in points}) if percent else []
    if xmin == xmax:
        xmax = xmin + 1
    if percent:
        ymin, ymax = math.floor(ymin - .4), math.ceil(ymax + .4)
        step = 1 if ymax - ymin <= 14 else math.ceil((ymax - ymin) / 10)
        ticks = list(range(int(ymin), int(ymax) + 1, step))
    else:
        padding = max((ymax - ymin) * .12, .1)
        ymin, ymax = ymin - padding, ymax + padding
        ticks = [ymin + index / 4 * (ymax - ymin) for index in range(5)]
    width, height, left, right, top, bottom = 680, 416, 72, 26, 58, 75
    graph_w, graph_h = width - left - right, height - top - bottom
    def xp(value):
        if categories:
            return left + (categories.index(value) + .5) / len(categories) * graph_w
        return left + (value - xmin) / (xmax - xmin) * graph_w
    def yp(value):
        return top + (ymax - value) / (ymax - ymin) * graph_h
    parts = ['<figure class="curve"><svg viewBox="0 0 680 416" role="img" aria-label="%s" xmlns="http://www.w3.org/2000/svg">'
             '<rect width="680" height="416" fill="white"/>'
             '<text class="chart-title" x="340" y="30" text-anchor="middle">%s</text>' % (_esc(title), _esc(title))]
    for value in ticks:
        y = yp(value)
        label = _fnum(value, 2) + '%' if percent else _fnum(value, 1)
        parts.append('<path d="M%d %.2f H%d" stroke="#d9d9d9" stroke-width="1"/>'
                     '<text x="%d" y="%.2f" text-anchor="end">%s</text>' % (left, y, width - right, left - 9, y + 4, _esc(label)))
    x_ticks = categories if categories else [xmin + index / 4 * (xmax - xmin) for index in range(5)]
    for value in x_ticks:
        parts.append('<text x="%.2f" y="%d" text-anchor="middle">%s</text>'
                     % (xp(value), height - bottom + 24, _esc(_fnum(value, 2).rstrip('0').rstrip('.'))))
    parts.append('<path d="M%d %d H%d" stroke="#777" stroke-width=".7"/>' % (left, height - bottom, width - right))
    colors = ('#ED7D31', '#FFC000', '#4472C4', '#70AD47', '#A5A5A5', '#5B9BD5', '#8064A2', '#C55A11')
    ac_colors = {90: '#4472C4', 115: '#ED7D31', 230: '#FFC000', 264: '#7A8C73'}
    legends, label_positions = [], []
    for index, item in enumerate(series):
        color = ac_colors.get(item.get('ac_v'), colors[index % len(colors)])
        segments, segment = [], []
        for point in item['points']:
            if point is None:
                if segment:
                    segments.append(segment)
                    segment = []
            else:
                segment.append(point)
        if segment:
            segments.append(segment)
        for values in segments:
            if len(values) > 2000:
                step_size = math.ceil(len(values) / 800)
                reduced = []
                for start_index in range(0, len(values), step_size):
                    block = values[start_index:start_index + step_size]
                    candidates = sorted({0, len(block) - 1, min(range(len(block)), key=lambda n: block[n][1]),
                                         max(range(len(block)), key=lambda n: block[n][1])})
                    reduced.extend(block[position] for position in candidates)
                values = reduced
            parts.append('<polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>'
                         % (color, ' '.join('%.2f,%.2f' % (xp(point[0]), yp(point[1])) for point in values)))
        if percent:
            for point in item['points']:
                if point is None:
                    continue
                x, y = xp(point[0]), yp(point[1])
                candidates = (-18, 18, -54, 54, -90, 90, -126, 126, -162, 162)
                position = None
                preferred = [y + offset for offset in candidates[index % 2:] + candidates[:index % 2]
                             if top + 26 <= y + offset <= top + graph_h - 7]
                slots = sorted(range(top + 26, top + graph_h - 6, 36), key=lambda baseline: abs(baseline - y))
                for candidate in preferred + slots:
                    if all(abs(x - used_x) > 95 or abs(candidate - used_y) >= 35 for used_x, used_y in label_positions):
                        position = candidate
                        break
                position = position if position is not None else slots[index % len(slots)]
                label_positions.append((x, position))
                if abs(position - y) > 38:
                    parts.append('<path d="M%.2f %.2f L%.2f %.2f" stroke="%s" stroke-width=".6" fill="none"/>' %
                                 (x, y, x, position - 10 if position > y else position + 3, color))
                parts.append('<text class="point-label" x="%.2f" y="%.2f" text-anchor="middle">%s%%</text>'
                             % (x, position, _fnum(point[1], 2)))
        legends.append('<span><i style="background:%s"></i>%s</span>' % (color, _esc(item['label'])))
    if not percent:
        parts.append('<text x="350" y="404" text-anchor="middle">%s</text>' % _esc(x_label))
        parts.append('<text x="8" y="18">%s</text>' % _esc(y_label))
    parts.append('</svg><div class="curve-legend">%s</div></figure>' % ''.join(legends))
    return ''.join(parts)


def _efficiency_curves(records):
    charts = []
    records = [record for record in records if not is_efficiency_no_load(record) and not is_zero_load_setpoint(record)]
    for voltage, group in _sorted_voltages(records):
        series = []
        for ac, values in sorted(_group_records(group, _ac_key).items(), key=lambda item: (item[0][0] is None, item[0][0] or 0)):
            sorted_values = sorted(values, key=lambda row: _finite(row.get('cur')) if _finite(row.get('cur')) is not None else -1)
            points = [(_finite(row.get('cur')), _finite(row.get('eff'))) if valid_efficiency(row) and _finite(row.get('cur')) is not None else None
                      for row in sorted_values]
            series.append({'label': _ac_label(ac).replace(' ', ''), 'ac_v': ac[0], 'points': points})
        comparisons = [[item for item in series if item.get('ac_v') in (115, 230)],
                       [item for item in series if item.get('ac_v') in (90, 264)],
                       [item for item in series if item.get('ac_v') not in (90, 115, 230, 264)]]
        for comparison in comparisons:
            if not comparison:
                continue
            chart = _svg_chart(comparison, _voltage_label(voltage).replace(' ', ''), '设定电流(A)', '效率(%)', percent=True)
            if chart.startswith('<figure'):
                charts.append(chart)
    return '<div class="efficiency-curves">%s</div>' % ''.join(charts)


def _temperature_curve(records):
    channels = thermal_summary(records)
    series = []
    for channel in channels:
        points, previous = [], None
        for row in records:
            elapsed = _finite(row.get('elapsed'))
            temperature = _finite(_thermal_points(row).get(channel['channel'], ('', None))[1])
            if previous is not None and elapsed is not None and elapsed < previous:
                points.append(None)
            points.append((elapsed, temperature) if elapsed is not None and temperature is not None else None)
            previous = elapsed
        series.append({'label': channel['channel'] + ' · ' + channel['name'], 'points': points})
    return _svg_chart(series, '温度随累计时间变化', '累计时间(s)', '温度(°C)')


def _shot_groups(kind, records):
    groups, seen = [], {}
    for row in records:
        screenshot = row.get('screenshot')
        if not isinstance(screenshot, str) or not screenshot:
            continue
        if screenshot in seen:
            seen[screenshot]['numbers'].append(row.get('n'))
            continue
        entry = {'record': row, 'numbers': [row.get('n')], 'path': screenshot}
        groups.append(entry)
        seen[screenshot] = entry
    panels = []
    voltage_key = (lambda record: _finite(record.get('rated_voltage'))) if kind == 'short_power' else _voltage_key
    by_voltage = _group_records(groups, lambda entry: voltage_key(entry['record']))
    for voltage, entries in sorted(by_voltage.items(), key=lambda item: (item[0] is None, item[0] or 0)):
      for start in range(0, len(entries), 4):
        figures = []
        for entry in entries[start:start + 4]:
            row = entry['record']
            source, error = _image(entry['path'])
            caption = '%sV 输入 %s' % (_fnum(row.get('ac_v')) or '—', _voltage_label(voltage).replace(' ', ''))
            if kind == 'short_power':
                caption += ' 输出 · %s' % (row.get('pre_short_load') or '短路')
                if _finite(row.get('vds_peak_v')) is not None:
                    caption += ' · Vds %s V' % _fnum(row['vds_peak_v'])
            if row.get('cur') is not None:
                caption += '/%sA' % _fnum(row.get('cur'))
            if kind == 'dynamic' and row.get('cur_low') is not None and row.get('cur_high') is not None:
                caption += ' · %s→%s A' % (_fnum(row['cur_low']), _fnum(row['cur_high']))
            image = '<img src="%s" alt="%s">' % (source, _esc(caption)) if source else '<p class="missing-shot">%s</p>' % _esc(error)
            figures.append('<figure>%s<figcaption>%s</figcaption></figure>' % (image, _esc(caption)))
        panels.append('<div class="shot-block"><p class="shot-load">Load=%s</p><div class="shots four-shots">%s</div></div>' %
                      (_esc(_voltage_label(voltage).replace(' ', '')), ''.join(figures)))
    return panels


def _record_appendix(kind, records):
    ordered = ordered_test_records(records, kind)
    table = (_freecombo_tables(ordered, display_sequence=True) if kind == 'freecombo'
             else _aging_tables(ordered, display_sequence=True) if kind == 'aging'
             else _measurement_tables('efficiency' if kind == 'energy_efficiency' else kind,
                                      ordered, display_sequence=True))
    return ('<details class="record-details no-print"><summary>完整记录明细 · 全部 %d 条</summary>%s'
            '<details class="raw-records"><summary>查看完整记录字段 · 全部 %d 条</summary><pre>%s</pre></details></details>'
            % (len(records), table, len(records), _esc(_json(records))))


_CSS = '/* Report style\n   Reference p17 measured table: 146.61 mm wide; left 31.87 mm; SimSun 11.05 pt.\n   Reference p15 graph frame: 127.71 mm wide. Footer SimSun 9 pt.\n   Structure hooks: .toc-title; .toc-level-1/2/3; .toc-page-number;\n   .company-header (.company-logo, .company-name, .company-name-en).\n   .sheet-content is deliberately narrower than the company header.\n*/\n:root {\n  --report-body-width: 146mm;\n  --report-curve-width: 127.7mm;\n  --report-serif: "SimSun", "Songti SC", "Noto Serif CJK SC", serif;\n  --report-chart-font: Calibri, Arial, sans-serif;\n}\n* { box-sizing: border-box; }\nhtml { scroll-behavior: smooth; }\nbody {\n  margin: 0;\n  background: #e6e6e6;\n  color: #000;\n  font: 12pt/1.45 var(--report-serif);\n}\na { color: inherit; }\na:hover { text-decoration: underline; }\n.toolbar {\n  position: sticky;\n  top: 0;\n  z-index: 10;\n  display: flex;\n  align-items: center;\n  gap: 12px;\n  padding: 10px max(18px, calc((100vw - 794px) / 2));\n  background: #222;\n  color: #fff;\n  font: 12px/1.5 system-ui, sans-serif;\n}\n.toolbar strong { flex: 1; }\n.toolbar button {\n  border: 1px solid #ddd;\n  background: #fff;\n  color: #111;\n  padding: 6px 12px;\n  cursor: pointer;\n}\n.document { width: 210mm; max-width: 100%; margin: 22px auto; }\n.report-page {\n  width: 210mm;\n  max-width: 100%;\n  min-height: 297mm;\n  display: flex;\n  flex-direction: column;\n  margin: 0 0 20px;\n  padding: 10mm 16mm 12mm;\n  background: #fff;\n  box-shadow: 0 1px 8px #0002;\n}\n.sheet-header {\n  min-height: 15mm;\n  display: flex;\n  justify-content: space-between;\n  align-items: center;\n  gap: 8mm;\n  border-bottom: 1px solid #000;\n  padding-bottom: 3mm;\n  margin-bottom: 3mm;\n}\n.sheet-header strong { font: bold 16pt var(--report-serif); }\n.sheet-header > span { max-width: 48%; text-align: right; font-size: 9pt; }\n.company-header .company-logo { width: 51mm; height: 12mm; object-fit: contain; object-position: left center; }\n.company-header .company-name { text-align: right; font: bold 18pt "KaiTi", "STKaiti", var(--report-serif); white-space: nowrap; }\n.company-header .company-name-en { display: block; margin-top: 1mm; font: 9pt/1.2 "Times New Roman", serif; }\n.sheet-content { flex: 1; width: var(--report-body-width); max-width: 100%; margin: 0 auto; }\n.sheet-footer { padding-top: 4mm; text-align: center; color: #000; font: 9pt/1.2 var(--report-serif); }\nsection[id] { scroll-margin-top: 58px; }\nh1 { margin: 8mm 0 9mm; font: bold 22pt/1.4 var(--report-serif); text-align: center; }\nh2 { margin: 2mm 0 5mm; font: bold 16pt/1.45 var(--report-serif); }\nh3 { margin: 5mm 0 4mm 9.6mm; font: bold 14pt/1.4 var(--report-serif); }\n.condition { font: 12pt/1.45 var(--report-serif); margin: 4mm 0 2mm 8mm; text-align: left; }\n.table-caption { font: 12pt/1.3 var(--report-serif); margin: 4mm 0 1mm 8mm; }\n.muted { color: #555; }\n.table-scroll { width: 100%; overflow: auto; margin: 1mm 0 5mm; }\ntable.rt {\n  width: 100%;\n  border-collapse: collapse;\n  table-layout: fixed;\n  text-align: center;\n  font: 11pt/1.2 var(--report-serif);\n  font-variant-numeric: tabular-nums;\n}\ntable.rt th, table.rt td {\n  border: .65px solid #000;\n  padding: .6mm 1mm;\n  vertical-align: middle;\n  overflow-wrap: anywhere;\n}\ntable.rt th { background: #fff; font-weight: 400; }\ntable.rt caption { padding-bottom: 2mm; text-align: left; font-size: 10pt; }\ntable.rt caption:empty { display: none; }\n.rt.efficiency-table th, .rt.efficiency-table td { padding: .4mm .7mm; }\n.rt.efficiency-table th { height: 15mm; }\n.rt.efficiency-table td { font-weight: 400; }\n.voltage-group { break-inside: avoid; }\n.info-table th { text-align: left; width: 24%; }\n.info-table td { text-align: left; }\n.toc-title { font: 22pt/1.4 var(--report-serif); text-align: center; margin: 8mm 0 12mm; }\n.toc { list-style: none; margin: 0; padding: 0; }\n.toc li { display: flex; align-items: baseline; gap: 2mm; margin: 3mm 0; }\n.toc .toc-level-1 { font: bold 16pt/1.45 var(--report-serif); margin-top: 5mm; }\n.toc .toc-level-2 { font: 12pt/1.45 var(--report-serif); padding-left: 17mm; margin: 1mm 0; }\n.toc .toc-level-3 { font: 12pt/1.45 var(--report-serif); padding-left: 22mm; margin: 1mm 0; }\n.toc a { text-decoration: none; }\n.toc .dots { flex: 1; min-width: 5mm; border-bottom: 1px dotted #000; }\n.toc .toc-page-number { font: inherit; text-align: right; min-width: 5mm; }\n.toc .status { font: 11pt var(--report-serif); color: #444; }\n.coverage { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid #000; border-right: 0; border-bottom: 0; margin: 5mm 0; }\n.coverage-item { display: flex; justify-content: space-between; gap: 2mm; border-right: 1px solid #000; border-bottom: 1px solid #000; padding: 2mm; font-size: 11pt; }\n.coverage-item b { font-weight: 400; }\n.coverage-item.empty { color: #555; }\n.overview { font-size: 12pt; text-align: justify; }\n.matrix-reading + .matrix-reading { border-top: 1px dotted #aaa; margin-top: 2mm; padding-top: 2mm; }\n.matrix-reading small { display: block; font: 10pt/1.3 var(--report-serif); margin-top: 1mm; }\n.shots { display: grid; grid-template-columns: 1fr 1fr; border-top: 1px solid #000; border-left: 1px solid #000; gap: 0; margin: 4mm 0; }\n.shots figure { margin: 0; padding: 1.5mm; border-right: 1px solid #000; border-bottom: 1px solid #000; }\n.shots img { display: block; width: 100%; height: 49mm; object-fit: contain; }\n.shots figcaption { padding-top: 1mm; font: 10pt/1.4 var(--report-serif); text-align: center; overflow-wrap: anywhere; }\n.missing-shot { min-height: 49mm; padding-top: 15mm; font-size: 11pt; text-align: center; }\n.efficiency-curves { display: block; margin: 3mm 0 0; min-width: 0; }\n.curve {\n  min-width: 0;\n  margin: 0 auto;\n  padding: 1.5mm;\n  border: .65px solid #000;\n  break-inside: avoid;\n}\n.efficiency-curves .curve { width: var(--report-curve-width); max-width: 100%; margin: 0 auto; }\n.efficiency-curves .curve + .curve { margin-top: -.65px; }\n.curve svg { display: block; width: 100%; height: auto; font: 20px var(--report-chart-font); }\n.curve .chart-title { font: 30px var(--report-chart-font); fill: #444; }\n.curve .point-label { font: 27px var(--report-chart-font); fill: #444; }\n.curve figcaption { font: 11pt/1.4 var(--report-serif); text-align: center; margin-top: 1mm; }\n.curve-legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 2mm 3mm; padding: 1.5mm 0 .5mm; font: 11pt/1.3 var(--report-chart-font); }\n.curve-legend span { display: flex; align-items: center; gap: 1mm; }\n.curve-legend i { display: inline-block; height: 2px; width: 18px; }\n.record-details { margin: 4mm 0; color: #555; font-size: 11pt; }\n.record-details > summary, .raw-records > summary { cursor: pointer; padding: 2mm 0; }\n.raw-records { margin: 2mm 0; }\n.raw-records pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 2mm; border: 1px solid #ddd; font: 9pt/1.4 ui-monospace, Consolas, monospace; }\n.section-head { display: flex; justify-content: space-between; align-items: baseline; gap: 3mm; }\n.pill { color: #555; font-size: 10pt; }\n.analysis-note { border-left: 1px solid #000; padding-left: 3mm; }\n.prose { white-space: pre-wrap; overflow-wrap: anywhere; font: 12pt/1.6 var(--report-serif); }\n.finding { margin: 5mm 0; padding-left: 3mm; border-left: 1px solid #777; }\n.finding h3 { margin: 0 0 2mm; }\n.footer { font-size: 9pt; margin-top: 5mm; }\n.mono { overflow-wrap: anywhere; font: 10pt/1.4 ui-monospace, Consolas, monospace; }\n@media (max-width: 700px) {\n  .document { margin: 10px auto; }\n  .report-page { padding: 16px 12px; min-height: 0; margin-bottom: 12px; }\n  .sheet-content { width: 100%; }\n  .sheet-header { min-height: 0; gap: 10px; }\n  .sheet-header strong { font-size: 12pt; }\n  .sheet-header > span { font-size: 8pt; }\n  .company-header .company-logo { width: 35%; height: auto; }\n  .company-header .company-name { white-space: normal; font-size: 12pt; }\n  .company-header .company-name-en { font-size: 7pt; }\n  h1 { font-size: 18pt; margin: 5mm 0; }\n  h3, .condition, .table-caption { margin-left: 0; }\n  table.rt { min-width: 552px; }\n  .coverage { grid-template-columns: 1fr; }\n  .toolbar { padding: 8px 12px; }\n  .toolbar strong { font-size: 10px; }\n  .toc .toc-level-1 { font-size: 14pt; }\n  .toc .toc-level-2, .toc .toc-level-3 { font-size: 11pt; padding-left: 5mm; }\n  .shots img { height: auto; min-height: 24mm; }\n  .sheet-footer { padding-top: 12px; }\n}\n@media print {\n  @page {\n    size: A4 portrait;\n    margin: 28mm 31.8mm 19mm;\n    @bottom-center { content: counter(page) " / " counter(pages); font: 9pt "SimSun", "Noto Serif CJK SC", serif; }\n  }\n  body { background: #fff; font-size: 12pt; print-color-adjust: exact; -webkit-print-color-adjust: exact; }\n  .no-print, .record-details { display: none !important; }\n  .document { width: auto; max-width: none; margin: 0; }\n  .report-page { display: block; width: auto; max-width: none; min-height: 0; padding: 0; margin: 0; box-shadow: none; break-after: page; }\n  .report-page:last-child { break-after: auto; }\n  .sheet-content { width: 100%; max-width: 146.4mm; margin: 0 auto; }\n  h2, h3, .condition, .table-caption { break-after: avoid; }\n  .table-scroll { overflow: visible; }\n  table.rt { min-width: 0; font-size: 11pt; }\n  thead { display: table-header-group; }\n  tr, figure, .finding { break-inside: avoid; }\n  .curve svg { width: 100%; }\n  .shots img { height: 49mm; }\n  .screen-only { display: none !important; }\n}\n\n.report-page{position:relative;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block}\n.sheet-header{height:15.5mm;min-height:15.5mm;margin-bottom:3mm;padding-bottom:2.5mm}\n.sheet-content{height:231mm;width:146.5mm;margin:0 auto;overflow:visible}\n.sheet-footer{position:absolute;left:0;right:0;bottom:25mm;padding:0}\n.toc-title{font-weight:400;margin:8mm 0 12mm}.toc .toc-level-1{margin:4mm 0 2mm}.toc .toc-level-2{margin:1mm 0}\nh2{margin:1mm 0 4mm;line-height:1.25}h3{margin:3mm 0 3mm 9.6mm;line-height:1.25}\n.condition{margin:2mm 0 3mm 8mm;font-weight:400;line-height:1.25}.condition b{font-weight:400}\n.table-caption{margin:1mm 0 .7mm 8mm;height:5mm}.table-scroll{margin:.7mm 0 3mm}\ntable.rt{font-size:11pt;line-height:1.05}table.rt th,table.rt td{padding:.4mm .7mm;white-space:pre-line;line-height:1.05}\n.rt.efficiency-table th{height:15mm}.rt.efficiency-table td{height:5.5mm}.rt.matrix-table th{height:5.5mm}.rt.matrix-table td{height:5.5mm}\n.efficiency-curves{margin:1mm 0 0}.curve .point-label{font-size:27px}.curve-legend{font-size:10pt;gap:1mm 2mm}\n.shots{margin:0;border-color:black}.shots figure{padding:1.5mm}.shots img{height:41mm}.shots figcaption{font-size:11pt;line-height:1.1;min-height:5mm;padding:1mm 0 0}\n.shot-load{font-size:12pt;line-height:1.2;margin:2.5mm 0 .8mm 8mm}.shot-block{margin:0 0 2mm;break-inside:avoid}\n.finding{border:0;padding:0;margin:3mm 0}.finding h3{margin-left:0}.prose{font-size:12pt;line-height:1.45;margin:2mm 0 3mm}.recommendation{padding-left:5mm;text-indent:-5mm}.recommendation:before{content:"• ";}\n@media(max-width:700px){.report-page{height:auto;min-height:0;padding:16px 12px}.sheet-content{height:auto;width:100%}.sheet-header{height:auto;min-height:0}.sheet-footer{position:static;margin-top:10mm}.shots img{height:auto}.toc .toc-level-1{font-size:14pt}.table-scroll{max-width:100%;overflow:auto}}\n@media print{@page{size:A4 portrait;margin:0;@bottom-center{content:none}}.document{width:210mm;margin:0}.report-page{width:210mm;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block;break-after:page;overflow:hidden}.sheet-header{display:flex!important}.sheet-content{height:231mm;width:146.5mm;max-width:146.5mm}.sheet-footer{display:block!important}.shots img{height:41mm}.curve{break-inside:avoid}.no-print,.record-details{display:none!important}table.rt{font-size:11pt}}\n'

def _brand_header():
    image = '<strong>ATE</strong>'
    return ('<header class="sheet-header company-header">%s<div class="company-name">电源测试报告'
            '<span class="company-name-en">Power ATE Server</span></div></header>' % image)


_CSS = """

:root {
  --report-body-width: 146mm;
  --report-curve-width: 127.7mm;
  --report-serif: "SimSun", "Songti SC", "Noto Serif CJK SC", serif;
  --report-chart-font: Calibri, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: #e6e6e6;
  color: #000;
  font: 12pt/1.45 var(--report-serif);
}
a { color: inherit; }
a:hover { text-decoration: underline; }
.toolbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px max(18px, calc((100vw - 794px) / 2));
  background: #222;
  color: #fff;
  font: 12px/1.5 system-ui, sans-serif;
}
.toolbar strong { flex: 1; }
.toolbar button {
  border: 1px solid #ddd;
  background: #fff;
  color: #111;
  padding: 6px 12px;
  cursor: pointer;
}
.document { width: 210mm; max-width: 100%; margin: 22px auto; }
.report-page {
  width: 210mm;
  max-width: 100%;
  min-height: 297mm;
  display: flex;
  flex-direction: column;
  margin: 0 0 20px;
  padding: 10mm 16mm 12mm;
  background: #fff;
  box-shadow: 0 1px 8px #0002;
}
.sheet-header {
  min-height: 15mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8mm;
  border-bottom: 1px solid #000;
  padding-bottom: 3mm;
  margin-bottom: 3mm;
}
.sheet-header strong { font: bold 16pt var(--report-serif); }
.sheet-header > span { max-width: 48%; text-align: right; font-size: 9pt; }
.company-header .company-logo { width: 51mm; height: 12mm; object-fit: contain; object-position: left center; }
.company-header .company-name { text-align: right; font: bold 18pt "KaiTi", "STKaiti", var(--report-serif); white-space: nowrap; }
.company-header .company-name-en { display: block; margin-top: 1mm; font: 9pt/1.2 "Times New Roman", serif; }
.sheet-content { flex: 1; width: var(--report-body-width); max-width: 100%; margin: 0 auto; }
.sheet-footer { padding-top: 4mm; text-align: center; color: #000; font: 9pt/1.2 var(--report-serif); }
section[id] { scroll-margin-top: 58px; }
h1 { margin: 8mm 0 9mm; font: bold 22pt/1.4 var(--report-serif); text-align: center; }
h2 { margin: 2mm 0 5mm; font: bold 16pt/1.45 var(--report-serif); }
h3 { margin: 5mm 0 4mm 9.6mm; font: bold 14pt/1.4 var(--report-serif); }
.condition { font: 12pt/1.45 var(--report-serif); margin: 4mm 0 2mm 8mm; text-align: left; }
.table-caption { font: 12pt/1.3 var(--report-serif); margin: 4mm 0 1mm 8mm; }
.muted { color: #555; }
.table-scroll { width: 100%; overflow: auto; margin: 1mm 0 5mm; }
table.rt {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  text-align: center;
  font: 11pt/1.2 var(--report-serif);
  font-variant-numeric: tabular-nums;
}
table.rt th, table.rt td {
  border: .65px solid #000;
  padding: .6mm 1mm;
  vertical-align: middle;
  overflow-wrap: anywhere;
}
table.rt th { background: #fff; font-weight: 400; }
table.rt caption { padding-bottom: 2mm; text-align: left; font-size: 10pt; }
table.rt caption:empty { display: none; }
.rt.efficiency-table th, .rt.efficiency-table td { padding: .4mm .7mm; }
.rt.efficiency-table th { height: 15mm; }
.rt.efficiency-table td { font-weight: 400; }
.voltage-group { break-inside: avoid; }
.info-table th { text-align: left; width: 24%; }
.info-table td { text-align: left; }
.toc-title { font: 22pt/1.4 var(--report-serif); text-align: center; margin: 8mm 0 12mm; }
.toc { list-style: none; margin: 0; padding: 0; }
.toc li { display: flex; align-items: baseline; gap: 2mm; margin: 3mm 0; }
.toc .toc-level-1 { font: bold 16pt/1.45 var(--report-serif); margin-top: 5mm; }
.toc .toc-level-2 { font: 12pt/1.45 var(--report-serif); padding-left: 17mm; margin: 1mm 0; }
.toc .toc-level-3 { font: 12pt/1.45 var(--report-serif); padding-left: 22mm; margin: 1mm 0; }
.toc a { text-decoration: none; }
.toc .dots { flex: 1; min-width: 5mm; border-bottom: 1px dotted #000; }
.toc .toc-page-number { font: inherit; text-align: right; min-width: 5mm; }
.toc .status { font: 11pt var(--report-serif); color: #444; }
.coverage { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid #000; border-right: 0; border-bottom: 0; margin: 5mm 0; }
.coverage-item { display: flex; justify-content: space-between; gap: 2mm; border-right: 1px solid #000; border-bottom: 1px solid #000; padding: 2mm; font-size: 11pt; }
.coverage-item b { font-weight: 400; }
.coverage-item.empty { color: #555; }
.overview { font-size: 12pt; text-align: justify; }
.matrix-reading + .matrix-reading { border-top: 1px dotted #aaa; margin-top: 2mm; padding-top: 2mm; }
.matrix-reading small { display: block; font: 10pt/1.3 var(--report-serif); margin-top: 1mm; }
.shots { display: grid; grid-template-columns: 1fr 1fr; border-top: 1px solid #000; border-left: 1px solid #000; gap: 0; margin: 4mm 0; }
.shots figure { margin: 0; padding: 1.5mm; border-right: 1px solid #000; border-bottom: 1px solid #000; }
.shots img { display: block; width: 100%; height: 49mm; object-fit: contain; }
.shots figcaption { padding-top: 1mm; font: 10pt/1.4 var(--report-serif); text-align: center; overflow-wrap: anywhere; }
.missing-shot { min-height: 49mm; padding-top: 15mm; font-size: 11pt; text-align: center; }
.efficiency-curves { display: block; margin: 3mm 0 0; min-width: 0; }
.curve {
  min-width: 0;
  margin: 0 auto;
  padding: 1.5mm;
  border: .65px solid #000;
  break-inside: avoid;
}
.efficiency-curves .curve { width: var(--report-curve-width); max-width: 100%; margin: 0 auto; }
.efficiency-curves .curve + .curve { margin-top: -.65px; }
.curve svg { display: block; width: 100%; height: auto; font: 20px var(--report-chart-font); }
.curve .chart-title { font: 30px var(--report-chart-font); fill: #444; }
.curve .point-label { font: 27px var(--report-chart-font); fill: #444; }
.curve figcaption { font: 11pt/1.4 var(--report-serif); text-align: center; margin-top: 1mm; }
.curve-legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 2mm 3mm; padding: 1.5mm 0 .5mm; font: 11pt/1.3 var(--report-chart-font); }
.curve-legend span { display: flex; align-items: center; gap: 1mm; }
.curve-legend i { display: inline-block; height: 2px; width: 18px; }
.record-details { margin: 4mm 0; color: #555; font-size: 11pt; }
.record-details > summary, .raw-records > summary { cursor: pointer; padding: 2mm 0; }
.raw-records { margin: 2mm 0; }
.raw-records pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 2mm; border: 1px solid #ddd; font: 9pt/1.4 ui-monospace, Consolas, monospace; }
.section-head { display: flex; justify-content: space-between; align-items: baseline; gap: 3mm; }
.pill { color: #555; font-size: 10pt; }
.analysis-note { border-left: 1px solid #000; padding-left: 3mm; }
.prose { white-space: pre-wrap; overflow-wrap: anywhere; font: 12pt/1.6 var(--report-serif); }
.finding { margin: 5mm 0; padding-left: 3mm; border-left: 1px solid #777; }
.finding h3 { margin: 0 0 2mm; }
.footer { font-size: 9pt; margin-top: 5mm; }
.mono { overflow-wrap: anywhere; font: 10pt/1.4 ui-monospace, Consolas, monospace; }
@media (max-width: 700px) {
  .document { margin: 10px auto; }
  .report-page { padding: 16px 12px; min-height: 0; margin-bottom: 12px; }
  .sheet-content { width: 100%; }
  .sheet-header { min-height: 0; gap: 10px; }
  .sheet-header strong { font-size: 12pt; }
  .sheet-header > span { font-size: 8pt; }
  .company-header .company-logo { width: 35%; height: auto; }
  .company-header .company-name { white-space: normal; font-size: 12pt; }
  .company-header .company-name-en { font-size: 7pt; }
  h1 { font-size: 18pt; margin: 5mm 0; }
  h3, .condition, .table-caption { margin-left: 0; }
  table.rt { min-width: 552px; }
  .coverage { grid-template-columns: 1fr; }
  .toolbar { padding: 8px 12px; }
  .toolbar strong { font-size: 10px; }
  .toc .toc-level-1 { font-size: 14pt; }
  .toc .toc-level-2, .toc .toc-level-3 { font-size: 11pt; padding-left: 5mm; }
  .shots img { height: auto; min-height: 24mm; }
  .sheet-footer { padding-top: 12px; }
}
@media print {
  @page {
    size: A4 portrait;
    margin: 28mm 31.8mm 19mm;
    @bottom-center { content: counter(page) " / " counter(pages); font: 9pt "SimSun", "Noto Serif CJK SC", serif; }
  }
  body { background: #fff; font-size: 12pt; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
  .no-print, .record-details { display: none !important; }
  .document { width: auto; max-width: none; margin: 0; }
  .report-page { display: block; width: auto; max-width: none; min-height: 0; padding: 0; margin: 0; box-shadow: none; break-after: page; }
  .report-page:last-child { break-after: auto; }
  .sheet-content { width: 100%; max-width: 146.4mm; margin: 0 auto; }
  h2, h3, .condition, .table-caption { break-after: avoid; }
  .table-scroll { overflow: visible; }
  table.rt { min-width: 0; font-size: 11pt; }
  thead { display: table-header-group; }
  tr, figure, .finding { break-inside: avoid; }
  .curve svg { width: 100%; }
  .shots img { height: 49mm; }
  .screen-only { display: none !important; }
}

.report-page{position:relative;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block}
.sheet-header{height:15.5mm;min-height:15.5mm;margin-bottom:3mm;padding-bottom:2.5mm}
.sheet-content{height:231mm;width:146.5mm;margin:0 auto;overflow:visible}
.sheet-footer{position:absolute;left:0;right:0;bottom:25mm;padding:0}
.toc-title{font-weight:400;margin:8mm 0 12mm}.toc .toc-level-1{margin:4mm 0 2mm}.toc .toc-level-2{margin:1mm 0}
h2{margin:1mm 0 4mm;line-height:1.25}h3{margin:3mm 0 3mm 9.6mm;line-height:1.25}
.condition{margin:2mm 0 3mm 8mm;font-weight:400;line-height:1.25}.condition b{font-weight:400}
.table-caption{margin:1mm 0 .7mm 8mm;height:5mm}.table-scroll{margin:.7mm 0 3mm}
table.rt{font-size:11pt;line-height:1.05}table.rt th,table.rt td{padding:.4mm .7mm;white-space:pre-line;line-height:1.05}
.rt.efficiency-table th{height:15mm}.rt.efficiency-table td{height:5.5mm}.rt.matrix-table th{height:5.5mm}.rt.matrix-table td{height:5.5mm}
.efficiency-curves{margin:1mm 0 0}.curve .point-label{font-size:27px}.curve-legend{font-size:10pt;gap:1mm 2mm}
.shots{margin:0;border-color:black}.shots figure{padding:1.5mm}.shots img{height:41mm}.shots figcaption{font-size:11pt;line-height:1.1;min-height:5mm;padding:1mm 0 0}
.shot-load{font-size:12pt;line-height:1.2;margin:2.5mm 0 .8mm 8mm}.shot-block{margin:0 0 2mm;break-inside:avoid}
.finding{border:0;padding:0;margin:3mm 0}.finding h3{margin-left:0}.prose{font-size:12pt;line-height:1.45;margin:2mm 0 3mm}.recommendation{padding-left:5mm;text-indent:-5mm}.recommendation:before{content:"• ";}
@media(max-width:700px){.report-page{height:auto;min-height:0;padding:16px 12px}.sheet-content{height:auto;width:100%}.sheet-header{height:auto;min-height:0}.sheet-footer{position:static;margin-top:10mm}.shots img{height:auto}.toc .toc-level-1{font-size:14pt}.table-scroll{max-width:100%;overflow:auto}}
@media print{@page{size:A4 portrait;margin:0;@bottom-center{content:none}}.document{width:210mm;margin:0}.report-page{width:210mm;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block;break-after:page;overflow:hidden}.sheet-header{display:flex!important}.sheet-content{height:231mm;width:146.5mm;max-width:146.5mm}.sheet-footer{display:block!important}.shots img{height:41mm}.curve{break-inside:avoid}.no-print,.record-details{display:none!important}table.rt{font-size:11pt}}

"""

def _brand_header():
    image = '<strong>ATE</strong>'
    return ('<header class="sheet-header company-header">%s<div class="company-name">电源测试报告'
            '<span class="company-name-en">Power ATE Server</span></div></header>' % image)


_CSS = """

:root {
  --report-body-width: 146mm;
  --report-curve-width: 127.7mm;
  --report-serif: "SimSun", "Songti SC", "Noto Serif CJK SC", serif;
  --report-chart-font: Calibri, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: #e6e6e6;
  color: #000;
  font: 12pt/1.45 var(--report-serif);
}
a { color: inherit; }
a:hover { text-decoration: underline; }
.toolbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px max(18px, calc((100vw - 794px) / 2));
  background: #222;
  color: #fff;
  font: 12px/1.5 system-ui, sans-serif;
}
.toolbar strong { flex: 1; }
.toolbar button {
  border: 1px solid #ddd;
  background: #fff;
  color: #111;
  padding: 6px 12px;
  cursor: pointer;
}
.document { width: 210mm; max-width: 100%; margin: 22px auto; }
.report-page {
  width: 210mm;
  max-width: 100%;
  min-height: 297mm;
  display: flex;
  flex-direction: column;
  margin: 0 0 20px;
  padding: 10mm 16mm 12mm;
  background: #fff;
  box-shadow: 0 1px 8px #0002;
}
.sheet-header {
  min-height: 15mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8mm;
  border-bottom: 1px solid #000;
  padding-bottom: 3mm;
  margin-bottom: 3mm;
}
.sheet-header strong { font: bold 16pt var(--report-serif); }
.sheet-header > span { max-width: 48%; text-align: right; font-size: 9pt; }
.company-header .company-logo { width: 51mm; height: 12mm; object-fit: contain; object-position: left center; }
.company-header .company-name { text-align: right; font: bold 18pt "KaiTi", "STKaiti", var(--report-serif); white-space: nowrap; }
.company-header .company-name-en { display: block; margin-top: 1mm; font: 9pt/1.2 "Times New Roman", serif; }
.sheet-content { flex: 1; width: var(--report-body-width); max-width: 100%; margin: 0 auto; }
.sheet-footer { padding-top: 4mm; text-align: center; color: #000; font: 9pt/1.2 var(--report-serif); }
section[id] { scroll-margin-top: 58px; }
h1 { margin: 8mm 0 9mm; font: bold 22pt/1.4 var(--report-serif); text-align: center; }
h2 { margin: 2mm 0 5mm; font: bold 16pt/1.45 var(--report-serif); }
h3 { margin: 5mm 0 4mm 9.6mm; font: bold 14pt/1.4 var(--report-serif); }
.condition { font: 12pt/1.45 var(--report-serif); margin: 4mm 0 2mm 8mm; text-align: left; }
.table-caption { font: 12pt/1.3 var(--report-serif); margin: 4mm 0 1mm 8mm; }
.muted { color: #555; }
.table-scroll { width: 100%; overflow: auto; margin: 1mm 0 5mm; }
table.rt {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  text-align: center;
  font: 11pt/1.2 var(--report-serif);
  font-variant-numeric: tabular-nums;
}
table.rt th, table.rt td {
  border: .65px solid #000;
  padding: .6mm 1mm;
  vertical-align: middle;
  overflow-wrap: anywhere;
}
table.rt th { background: #fff; font-weight: 400; }
table.rt caption { padding-bottom: 2mm; text-align: left; font-size: 10pt; }
table.rt caption:empty { display: none; }
.rt.efficiency-table th, .rt.efficiency-table td { padding: .4mm .7mm; }
.rt.efficiency-table th { height: 15mm; }
.rt.efficiency-table td { font-weight: 400; }
.voltage-group { break-inside: avoid; }
.info-table th { text-align: left; width: 24%; }
.info-table td { text-align: left; }
.toc-title { font: 22pt/1.4 var(--report-serif); text-align: center; margin: 8mm 0 12mm; }
.toc { list-style: none; margin: 0; padding: 0; }
.toc li { display: flex; align-items: baseline; gap: 2mm; margin: 3mm 0; }
.toc .toc-level-1 { font: bold 16pt/1.45 var(--report-serif); margin-top: 5mm; }
.toc .toc-level-2 { font: 12pt/1.45 var(--report-serif); padding-left: 17mm; margin: 1mm 0; }
.toc .toc-level-3 { font: 12pt/1.45 var(--report-serif); padding-left: 22mm; margin: 1mm 0; }
.toc a { text-decoration: none; }
.toc .dots { flex: 1; min-width: 5mm; border-bottom: 1px dotted #000; }
.toc .toc-page-number { font: inherit; text-align: right; min-width: 5mm; }
.toc .status { font: 11pt var(--report-serif); color: #444; }
.coverage { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid #000; border-right: 0; border-bottom: 0; margin: 5mm 0; }
.coverage-item { display: flex; justify-content: space-between; gap: 2mm; border-right: 1px solid #000; border-bottom: 1px solid #000; padding: 2mm; font-size: 11pt; }
.coverage-item b { font-weight: 400; }
.coverage-item.empty { color: #555; }
.overview { font-size: 12pt; text-align: justify; }
.matrix-reading + .matrix-reading { border-top: 1px dotted #aaa; margin-top: 2mm; padding-top: 2mm; }
.matrix-reading small { display: block; font: 10pt/1.3 var(--report-serif); margin-top: 1mm; }
.shots { display: grid; grid-template-columns: 1fr 1fr; border-top: 1px solid #000; border-left: 1px solid #000; gap: 0; margin: 4mm 0; }
.shots figure { margin: 0; padding: 1.5mm; border-right: 1px solid #000; border-bottom: 1px solid #000; }
.shots img { display: block; width: 100%; height: 49mm; object-fit: contain; }
.shots figcaption { padding-top: 1mm; font: 10pt/1.4 var(--report-serif); text-align: center; overflow-wrap: anywhere; }
.missing-shot { min-height: 49mm; padding-top: 15mm; font-size: 11pt; text-align: center; }
.efficiency-curves { display: block; margin: 3mm 0 0; min-width: 0; }
.curve {
  min-width: 0;
  margin: 0 auto;
  padding: 1.5mm;
  border: .65px solid #000;
  break-inside: avoid;
}
.efficiency-curves .curve { width: var(--report-curve-width); max-width: 100%; margin: 0 auto; }
.efficiency-curves .curve + .curve { margin-top: -.65px; }
.curve svg { display: block; width: 100%; height: auto; font: 20px var(--report-chart-font); }
.curve .chart-title { font: 30px var(--report-chart-font); fill: #444; }
.curve .point-label { font: 27px var(--report-chart-font); fill: #444; }
.curve figcaption { font: 11pt/1.4 var(--report-serif); text-align: center; margin-top: 1mm; }
.curve-legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 2mm 3mm; padding: 1.5mm 0 .5mm; font: 11pt/1.3 var(--report-chart-font); }
.curve-legend span { display: flex; align-items: center; gap: 1mm; }
.curve-legend i { display: inline-block; height: 2px; width: 18px; }
.record-details { margin: 4mm 0; color: #555; font-size: 11pt; }
.record-details > summary, .raw-records > summary { cursor: pointer; padding: 2mm 0; }
.raw-records { margin: 2mm 0; }
.raw-records pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 2mm; border: 1px solid #ddd; font: 9pt/1.4 ui-monospace, Consolas, monospace; }
.section-head { display: flex; justify-content: space-between; align-items: baseline; gap: 3mm; }
.pill { color: #555; font-size: 10pt; }
.analysis-note { border-left: 1px solid #000; padding-left: 3mm; }
.prose { white-space: pre-wrap; overflow-wrap: anywhere; font: 12pt/1.6 var(--report-serif); }
.finding { margin: 5mm 0; padding-left: 3mm; border-left: 1px solid #777; }
.finding h3 { margin: 0 0 2mm; }
.footer { font-size: 9pt; margin-top: 5mm; }
.mono { overflow-wrap: anywhere; font: 10pt/1.4 ui-monospace, Consolas, monospace; }
@media (max-width: 700px) {
  .document { margin: 10px auto; }
  .report-page { padding: 16px 12px; min-height: 0; margin-bottom: 12px; }
  .sheet-content { width: 100%; }
  .sheet-header { min-height: 0; gap: 10px; }
  .sheet-header strong { font-size: 12pt; }
  .sheet-header > span { font-size: 8pt; }
  .company-header .company-logo { width: 35%; height: auto; }
  .company-header .company-name { white-space: normal; font-size: 12pt; }
  .company-header .company-name-en { font-size: 7pt; }
  h1 { font-size: 18pt; margin: 5mm 0; }
  h3, .condition, .table-caption { margin-left: 0; }
  table.rt { min-width: 552px; }
  .coverage { grid-template-columns: 1fr; }
  .toolbar { padding: 8px 12px; }
  .toolbar strong { font-size: 10px; }
  .toc .toc-level-1 { font-size: 14pt; }
  .toc .toc-level-2, .toc .toc-level-3 { font-size: 11pt; padding-left: 5mm; }
  .shots img { height: auto; min-height: 24mm; }
  .sheet-footer { padding-top: 12px; }
}
@media print {
  @page {
    size: A4 portrait;
    margin: 28mm 31.8mm 19mm;
    @bottom-center { content: counter(page) " / " counter(pages); font: 9pt "SimSun", "Noto Serif CJK SC", serif; }
  }
  body { background: #fff; font-size: 12pt; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
  .no-print, .record-details { display: none !important; }
  .document { width: auto; max-width: none; margin: 0; }
  .report-page { display: block; width: auto; max-width: none; min-height: 0; padding: 0; margin: 0; box-shadow: none; break-after: page; }
  .report-page:last-child { break-after: auto; }
  .sheet-content { width: 100%; max-width: 146.4mm; margin: 0 auto; }
  h2, h3, .condition, .table-caption { break-after: avoid; }
  .table-scroll { overflow: visible; }
  table.rt { min-width: 0; font-size: 11pt; }
  thead { display: table-header-group; }
  tr, figure, .finding { break-inside: avoid; }
  .curve svg { width: 100%; }
  .shots img { height: 49mm; }
  .screen-only { display: none !important; }
}

.report-page{position:relative;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block}
.sheet-header{height:15.5mm;min-height:15.5mm;margin-bottom:3mm;padding-bottom:2.5mm}
.sheet-content{height:231mm;width:146.5mm;margin:0 auto;overflow:visible}
.sheet-footer{position:absolute;left:0;right:0;bottom:25mm;padding:0}
.toc-title{font-weight:400;margin:8mm 0 12mm}.toc .toc-level-1{margin:4mm 0 2mm}.toc .toc-level-2{margin:1mm 0}
h2{margin:1mm 0 4mm;line-height:1.25}h3{margin:3mm 0 3mm 9.6mm;line-height:1.25}
.condition{margin:2mm 0 3mm 8mm;font-weight:400;line-height:1.25}.condition b{font-weight:400}
.table-caption{margin:1mm 0 .7mm 8mm;height:5mm}.table-scroll{margin:.7mm 0 3mm}
table.rt{font-size:11pt;line-height:1.05}table.rt th,table.rt td{padding:.4mm .7mm;white-space:pre-line;line-height:1.05}
.rt.efficiency-table th{height:15mm}.rt.efficiency-table td{height:5.5mm}.rt.matrix-table th{height:5.5mm}.rt.matrix-table td{height:5.5mm}
.rt.efficiency-table .ac-input{white-space:nowrap}
.efficiency-curves{margin:1mm 0 0}.curve .point-label{font-size:27px}.curve-legend{font-size:10pt;gap:1mm 2mm}
.shots{margin:0;border-color:black}.shots figure{padding:1.5mm}.shots img{height:41mm}.shots figcaption{font-size:11pt;line-height:1.1;min-height:5mm;padding:1mm 0 0}
.shot-load{font-size:12pt;line-height:1.2;margin:2.5mm 0 .8mm 8mm}.shot-block{margin:0 0 2mm;break-inside:avoid}
.finding{border:0;padding:0;margin:3mm 0}.finding h3{margin-left:0}.prose{font-size:12pt;line-height:1.45;margin:2mm 0 3mm}.recommendation{padding-left:5mm;text-indent:-5mm}.recommendation:before{content:"• ";}
@media(max-width:700px){.report-page{height:auto;min-height:0;padding:16px 12px}.sheet-content{height:auto;width:100%}.sheet-header{height:auto;min-height:0}.sheet-footer{position:static;margin-top:10mm}.shots img{height:auto}.toc .toc-level-1{font-size:14pt}.table-scroll{max-width:100%;overflow:auto}}
@media print{@page{size:A4 portrait;margin:0;@bottom-center{content:none}}.document{width:210mm;margin:0}.report-page{width:210mm;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block;break-after:page;overflow:hidden}.sheet-header{display:flex!important}.sheet-content{height:231mm;width:146.5mm;max-width:146.5mm}.sheet-footer{display:block!important}.shots img{height:41mm}.curve{break-inside:avoid}.no-print,.record-details{display:none!important}table.rt{font-size:11pt}}

"""

def _brand_header():
    image = '<strong>ATE</strong>'
    return ('<header class="sheet-header company-header">%s<div class="company-name">电源测试报告'
            '<span class="company-name-en">Power ATE Server</span></div></header>' % image)


_CSS = """

:root {
  --report-body-width: 146mm;
  --report-curve-width: 127.7mm;
  --report-serif: "SimSun", "Songti SC", "Noto Serif CJK SC", serif;
  --report-chart-font: Calibri, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: #e6e6e6;
  color: #000;
  font: 12pt/1.45 var(--report-serif);
}
a { color: inherit; }
a:hover { text-decoration: underline; }
.toolbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px max(18px, calc((100vw - 794px) / 2));
  background: #222;
  color: #fff;
  font: 12px/1.5 system-ui, sans-serif;
}
.toolbar strong { flex: 1; }
.toolbar button {
  border: 1px solid #ddd;
  background: #fff;
  color: #111;
  padding: 6px 12px;
  cursor: pointer;
}
.document { width: 210mm; max-width: 100%; margin: 22px auto; }
.report-page {
  width: 210mm;
  max-width: 100%;
  min-height: 297mm;
  display: flex;
  flex-direction: column;
  margin: 0 0 20px;
  padding: 10mm 16mm 12mm;
  background: #fff;
  box-shadow: 0 1px 8px #0002;
}
.sheet-header {
  min-height: 15mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8mm;
  border-bottom: 1px solid #000;
  padding-bottom: 3mm;
  margin-bottom: 3mm;
}
.sheet-header strong { font: bold 16pt var(--report-serif); }
.sheet-header > span { max-width: 48%; text-align: right; font-size: 9pt; }
.company-header .company-logo { width: 51mm; height: 12mm; object-fit: contain; object-position: left center; }
.company-header .company-name { text-align: right; font: bold 18pt "KaiTi", "STKaiti", var(--report-serif); white-space: nowrap; }
.company-header .company-name-en { display: block; margin-top: 1mm; font: 9pt/1.2 "Times New Roman", serif; }
.sheet-content { flex: 1; width: var(--report-body-width); max-width: 100%; margin: 0 auto; }
.sheet-footer { padding-top: 4mm; text-align: center; color: #000; font: 9pt/1.2 var(--report-serif); }
section[id] { scroll-margin-top: 58px; }
h1 { margin: 8mm 0 9mm; font: bold 22pt/1.4 var(--report-serif); text-align: center; }
h2 { margin: 2mm 0 5mm; font: bold 16pt/1.45 var(--report-serif); }
h3 { margin: 5mm 0 4mm 9.6mm; font: bold 14pt/1.4 var(--report-serif); }
.condition { font: 12pt/1.45 var(--report-serif); margin: 4mm 0 2mm 8mm; text-align: left; }
.table-caption { font: 12pt/1.3 var(--report-serif); margin: 4mm 0 1mm 8mm; }
.muted { color: #555; }
.table-scroll { width: 100%; overflow: auto; margin: 1mm 0 5mm; }
table.rt {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  text-align: center;
  font: 11pt/1.2 var(--report-serif);
  font-variant-numeric: tabular-nums;
}
table.rt th, table.rt td {
  border: .65px solid #000;
  padding: .6mm 1mm;
  vertical-align: middle;
  overflow-wrap: anywhere;
}
table.rt th { background: #fff; font-weight: 400; }
table.rt caption { padding-bottom: 2mm; text-align: left; font-size: 10pt; }
table.rt caption:empty { display: none; }
.rt.efficiency-table th, .rt.efficiency-table td { padding: .4mm .7mm; }
.rt.efficiency-table th { height: 15mm; }
.rt.efficiency-table td { font-weight: 400; }
.voltage-group { break-inside: avoid; }
.info-table th { text-align: left; width: 24%; }
.info-table td { text-align: left; }
.toc-title { font: 22pt/1.4 var(--report-serif); text-align: center; margin: 8mm 0 12mm; }
.toc { list-style: none; margin: 0; padding: 0; }
.toc li { display: flex; align-items: baseline; gap: 2mm; margin: 3mm 0; }
.toc .toc-level-1 { font: bold 16pt/1.45 var(--report-serif); margin-top: 5mm; }
.toc .toc-level-2 { font: 12pt/1.45 var(--report-serif); padding-left: 17mm; margin: 1mm 0; }
.toc .toc-level-3 { font: 12pt/1.45 var(--report-serif); padding-left: 22mm; margin: 1mm 0; }
.toc a { text-decoration: none; }
.toc .dots { flex: 1; min-width: 5mm; border-bottom: 1px dotted #000; }
.toc .toc-page-number { font: inherit; text-align: right; min-width: 5mm; }
.toc .status { font: 11pt var(--report-serif); color: #444; }
.coverage { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid #000; border-right: 0; border-bottom: 0; margin: 5mm 0; }
.coverage-item { display: flex; justify-content: space-between; gap: 2mm; border-right: 1px solid #000; border-bottom: 1px solid #000; padding: 2mm; font-size: 11pt; }
.coverage-item b { font-weight: 400; }
.coverage-item.empty { color: #555; }
.overview { font-size: 12pt; text-align: justify; }
.matrix-reading + .matrix-reading { border-top: 1px dotted #aaa; margin-top: 2mm; padding-top: 2mm; }
.matrix-reading small { display: block; font: 10pt/1.3 var(--report-serif); margin-top: 1mm; }
.shots { display: grid; grid-template-columns: 1fr 1fr; border-top: 1px solid #000; border-left: 1px solid #000; gap: 0; margin: 4mm 0; }
.shots figure { margin: 0; padding: 1.5mm; border-right: 1px solid #000; border-bottom: 1px solid #000; }
.shots img { display: block; width: 100%; height: 49mm; object-fit: contain; }
.shots figcaption { padding-top: 1mm; font: 10pt/1.4 var(--report-serif); text-align: center; overflow-wrap: anywhere; }
.missing-shot { min-height: 49mm; padding-top: 15mm; font-size: 11pt; text-align: center; }
.efficiency-curves { display: block; margin: 3mm 0 0; min-width: 0; }
.curve {
  min-width: 0;
  margin: 0 auto;
  padding: 1.5mm;
  border: .65px solid #000;
  break-inside: avoid;
}
.efficiency-curves .curve { width: var(--report-curve-width); max-width: 100%; margin: 0 auto; }
.efficiency-curves .curve + .curve { margin-top: -.65px; }
.curve svg { display: block; width: 100%; height: auto; font: 20px var(--report-chart-font); }
.curve .chart-title { font: 30px var(--report-chart-font); fill: #444; }
.curve .point-label { font: 27px var(--report-chart-font); fill: #444; }
.curve figcaption { font: 11pt/1.4 var(--report-serif); text-align: center; margin-top: 1mm; }
.curve-legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 2mm 3mm; padding: 1.5mm 0 .5mm; font: 11pt/1.3 var(--report-chart-font); }
.curve-legend span { display: flex; align-items: center; gap: 1mm; }
.curve-legend i { display: inline-block; height: 2px; width: 18px; }
.record-details { margin: 4mm 0; color: #555; font-size: 11pt; }
.record-details > summary, .raw-records > summary { cursor: pointer; padding: 2mm 0; }
.raw-records { margin: 2mm 0; }
.raw-records pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 2mm; border: 1px solid #ddd; font: 9pt/1.4 ui-monospace, Consolas, monospace; }
.section-head { display: flex; justify-content: space-between; align-items: baseline; gap: 3mm; }
.pill { color: #555; font-size: 10pt; }
.analysis-note { border-left: 1px solid #000; padding-left: 3mm; }
.prose { white-space: pre-wrap; overflow-wrap: anywhere; font: 12pt/1.6 var(--report-serif); }
.finding { margin: 5mm 0; padding-left: 3mm; border-left: 1px solid #777; }
.finding h3 { margin: 0 0 2mm; }
.footer { font-size: 9pt; margin-top: 5mm; }
.mono { overflow-wrap: anywhere; font: 10pt/1.4 ui-monospace, Consolas, monospace; }
@media (max-width: 700px) {
  .document { margin: 10px auto; }
  .report-page { padding: 16px 12px; min-height: 0; margin-bottom: 12px; }
  .sheet-content { width: 100%; }
  .sheet-header { min-height: 0; gap: 10px; }
  .sheet-header strong { font-size: 12pt; }
  .sheet-header > span { font-size: 8pt; }
  .company-header .company-logo { width: 35%; height: auto; }
  .company-header .company-name { white-space: normal; font-size: 12pt; }
  .company-header .company-name-en { font-size: 7pt; }
  h1 { font-size: 18pt; margin: 5mm 0; }
  h3, .condition, .table-caption { margin-left: 0; }
  table.rt { min-width: 552px; }
  .coverage { grid-template-columns: 1fr; }
  .toolbar { padding: 8px 12px; }
  .toolbar strong { font-size: 10px; }
  .toc .toc-level-1 { font-size: 14pt; }
  .toc .toc-level-2, .toc .toc-level-3 { font-size: 11pt; padding-left: 5mm; }
  .shots img { height: auto; min-height: 24mm; }
  .sheet-footer { padding-top: 12px; }
}
@media print {
  @page {
    size: A4 portrait;
    margin: 28mm 31.8mm 19mm;
    @bottom-center { content: counter(page) " / " counter(pages); font: 9pt "SimSun", "Noto Serif CJK SC", serif; }
  }
  body { background: #fff; font-size: 12pt; print-color-adjust: exact; -webkit-print-color-adjust: exact; }
  .no-print, .record-details { display: none !important; }
  .document { width: auto; max-width: none; margin: 0; }
  .report-page { display: block; width: auto; max-width: none; min-height: 0; padding: 0; margin: 0; box-shadow: none; break-after: page; }
  .report-page:last-child { break-after: auto; }
  .sheet-content { width: 100%; max-width: 146.4mm; margin: 0 auto; }
  h2, h3, .condition, .table-caption { break-after: avoid; }
  .table-scroll { overflow: visible; }
  table.rt { min-width: 0; font-size: 11pt; }
  thead { display: table-header-group; }
  tr, figure, .finding { break-inside: avoid; }
  .curve svg { width: 100%; }
  .shots img { height: 49mm; }
  .screen-only { display: none !important; }
}

.report-page{position:relative;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block}
.sheet-header{height:15.5mm;min-height:15.5mm;margin-bottom:3mm;padding-bottom:2.5mm}
.sheet-content{height:231mm;width:146.5mm;margin:0 auto;overflow:visible}
.sheet-footer{position:absolute;left:0;right:0;bottom:25mm;padding:0}
.toc-title{font-weight:400;margin:8mm 0 12mm}.toc .toc-level-1{margin:4mm 0 2mm}.toc .toc-level-2{margin:1mm 0}
h2{margin:1mm 0 4mm;line-height:1.25}h3{margin:3mm 0 3mm 9.6mm;line-height:1.25}
.condition{margin:2mm 0 3mm 8mm;font-weight:400;line-height:1.25}.condition b{font-weight:400}
.table-caption{margin:1mm 0 .7mm 8mm;height:5mm}.table-scroll{margin:.7mm 0 3mm}
table.rt{font-size:11pt;line-height:1.05}table.rt th,table.rt td{padding:.4mm .7mm;white-space:pre-line;line-height:1.05}
.rt.efficiency-table th{height:15mm}.rt.efficiency-table td{height:5.5mm}.rt.matrix-table th{height:5.5mm}.rt.matrix-table td{height:5.5mm}
.rt.efficiency-table .ac-input{white-space:nowrap}
.efficiency-curves{margin:1mm 0 0}.curve .point-label{font-size:27px}.curve-legend{font-size:10pt;gap:1mm 2mm}
.shots{margin:0;border-color:black}.shots figure{padding:1.5mm}.shots img{height:41mm}.shots figcaption{font-size:11pt;line-height:1.1;min-height:5mm;padding:1mm 0 0}
.shot-load{font-size:12pt;line-height:1.2;margin:2.5mm 0 .8mm 8mm}.shot-block{margin:0 0 2mm;break-inside:avoid}
.finding{border:0;padding:0;margin:3mm 0}.finding h3{margin-left:0}.prose{font-size:12pt;line-height:1.45;margin:2mm 0 3mm}.recommendation{padding-left:5mm;text-indent:-5mm}.recommendation:before{content:"• ";}
@media(max-width:700px){.report-page{height:auto;min-height:0;padding:16px 12px}.sheet-content{height:auto;width:100%}.sheet-header{height:auto;min-height:0}.sheet-footer{position:static;margin-top:10mm}.shots img{height:auto}.toc .toc-level-1{font-size:14pt}.table-scroll{max-width:100%;overflow:auto}}
@media print{@page{size:A4 portrait;margin:0;@bottom-center{content:none}}.document{width:210mm;margin:0}.report-page{width:210mm;height:297mm;min-height:297mm;padding:10mm 16mm 23mm;display:block;break-after:page;overflow:hidden}.sheet-header{display:flex!important}.sheet-content{height:231mm;width:146.5mm;max-width:146.5mm}.sheet-footer{display:block!important}.shots img{height:41mm}.curve{break-inside:avoid}.no-print,.record-details{display:none!important}table.rt{font-size:11pt}}

"""

def _brand_header():
    image = '<strong>ATE</strong>'
    return ('<header class="sheet-header company-header">%s<div class="company-name">电源测试报告'
            '<span class="company-name-en">Power ATE Server</span></div></header>' % image)


def _page(body, title, identifier='', *, kind='', page=1):
    return ('<section class="report-page" data-page-kind="%s">%s'
            '<div class="sheet-content">%s</div><footer class="sheet-footer">%d / __REPORT_TOTAL_PAGES__</footer></section>'
            % (_esc(kind), _brand_header(), body, page))


class _ReportPages:
    """Build numbered physical A4 pages from bounded report blocks."""
    capacity = 231

    def __init__(self):
        self.pages = []
        self.parts = []
        self.used = 0
        self.kinds = []
        self.anchors = {}

    def flush(self):
        if self.parts:
            self.pages.append((''.join(self.parts), '-'.join(dict.fromkeys(self.kinds))))
        self.parts, self.kinds, self.used = [], [], 0

    def add(self, body, height, kind, *, anchor=None, new_page=False):
        if new_page or self.used + height > self.capacity:
            self.flush()
        if anchor:
            self.anchors[anchor] = len(self.pages) + 2
        self.parts.append(body)
        self.kinds.append(kind)
        self.used += height


def _text_height(text, *, size=12, width=146.5, line_height=1.45):
    units = sum(.54 if ord(character) < 128 else 1 for character in str(text))
    columns = width / (size * 25.4 / 72)
    lines = max(1, math.ceil(units / columns)) + str(text).count('\n')
    return lines * size * 25.4 / 72 * line_height


def _failure_table(kind, records):
    rows = []
    for record in records:
        reason = _failure_reason(record)
        if reason or record.get('valid') is False or record.get('confirmed') is False:
            label = no_load_label(record) if kind == 'efficiency' and is_efficiency_no_load(record) else _voltage_label(_voltage_key(record)).replace(' ', '')
            rows.append([label, reason or '未确认'])
    return _table(['输出电压', '测量异常'], rows, kind=kind + '-errors') if rows else ''


def render_report(all_records, meta=None):
    """Reference report layout generated only from the supplied frozen snapshot."""
    meta = meta or {}
    source = all_records or {}
    records = {}
    for kind in _ORDER:
        raw = source[kind] if kind in source else source.get(_ALIASES.get(kind, ''), [])
        records[kind] = [row for row in (raw or []) if isinstance(row, Mapping)]
    selected_raw = meta.get('selected_test_types')
    selected = set(_ORDER) if selected_raw is None else {normalize_test_type(item) for item in selected_raw}
    title = meta.get('title') or (meta.get('product') or '电源整机') + '测试报告'
    populated = [kind for kind in _ORDER if kind in selected and records[kind]]
    generated_at = china_timestamp()
    count = sum(len(records[kind]) for kind in selected)
    pages = _ReportPages()
    toc_entries = []
    info = '<p class="condition">报告日期（北京时间）：%s</p>' % _esc(generated_at.replace(' UTC+08:00', ''))
    numbers = {kind: index + 1 for index, kind in enumerate(populated)}
    for kind in populated:
        rows, number = records[kind], numbers[kind]
        heading = '<section id="%s" data-test-type="%s"><h2>%d %s</h2></section>' % (kind, kind, number, _esc(_LABELS[kind]))
        if number == 1:
            heading += info
        condition = _condition_text(kind, rows)
        condition_height = _text_height(html.unescape(re.sub('<[^>]+>', '', condition)), width=138) + 4 if condition else 0
        toc_entries.append((kind, '%d %s' % (number, _LABELS[kind]), 1))
        if kind == 'efficiency':
            loaded_rows = [row for row in rows if not is_efficiency_no_load(row) and not is_zero_load_setpoint(row)]
            no_load_rows = [row for row in rows if is_efficiency_no_load(row)]
            curves = _efficiency_curves(loaded_rows).removeprefix('<div class="efficiency-curves">').removesuffix('</div>')
            figures = [fragment + '</figure>' for fragment in curves.split('</figure>') if fragment]
            curve_id = 'efficiency-curves'
            curve_heading = '<section id="%s"><h3>%d.1 各输入电压对应的效率</h3></section>' % (curve_id, number)
            if figures:
                toc_entries.append((curve_id, '%d.1 各输入电压对应的效率' % number, 2))
            first = True
            for index in range(0, len(figures), 2):
                pair = figures[index:index + 2]
                body = (heading + curve_heading + condition if first else '') + '<div class="efficiency-curves">%s</div>' % ''.join(pair)
                cost = 84 * len(pair) + (28 + condition_height + (10 if number == 1 else 0) if first else 0)
                pages.add(body, cost, 'efficiency-curves', anchor=kind if first else None, new_page=first)
                if first:
                    pages.anchors[curve_id] = pages.anchors[kind]
                first = False
            data_id = 'efficiency-data'
            subsection = 2 if figures else 1
            if first:
                pages.add(heading + condition, 20 + condition_height, 'efficiency-data', anchor=kind, new_page=True)
            if loaded_rows:
                data_heading = '<section id="%s"><h3>%d.%d 效率测试数据</h3></section>' % (data_id, number, subsection)
                toc_entries.append((data_id, '%d.%d 效率测试数据' % (number, subsection), 2))
                pages.add(data_heading, 12, 'efficiency-data', anchor=data_id, new_page=bool(figures))
                subsection += 1
            for ac, ac_rows in sorted(_group_records(loaded_rows, _ac_key).items(), key=lambda item: (item[0][0] is None, item[0][0] or 0)):
                groups = _sorted_voltages(ac_rows)
                pending = []
                for _, voltage_rows in groups:
                    prospective = pending + voltage_rows
                    estimate = 23 + len(prospective) * 5.5
                    if pending and pages.used + estimate > pages.capacity:
                        pages.add(_efficiency_tables(pending, ac), 23 + len(pending) * 5.5, 'efficiency-data')
                        pending = []
                        prospective = voltage_rows
                    if not pending and pages.used + 23 + len(prospective) * 5.5 > pages.capacity:
                        pages.flush()
                    pending.extend(voltage_rows)
                if pending:
                    pages.add(_efficiency_tables(pending, ac), 23 + len(pending) * 5.5, 'efficiency-data')
            if no_load_rows:
                no_load_id = 'efficiency-no-load'
                no_load_heading = '<section id="%s"><h3>%d.%d 空载输入功耗</h3></section>' % (no_load_id, number, subsection)
                toc_entries.append((no_load_id, '%d.%d 空载输入功耗' % (number, subsection), 2))
                for start in range(0, len(no_load_rows), 12):
                    chunk = no_load_rows[start:start + 12]
                    headers, values = no_load_table(chunk)
                    body = (no_load_heading if start == 0 else '') + _wrap_table(
                        headers, values, kind=no_load_id, record_numbers=[row.get('n') for row in chunk])
                    pages.add(body, 25 + len(chunk) * 12, no_load_id, anchor=no_load_id if start == 0 else None)
            errors = _failure_table(kind, rows)
            if errors:
                pages.add(errors, 12 + sum(_text_height(_failure_reason(r), width=120, size=11) + 3 for r in rows if _failure_reason(r)), 'efficiency-data')
        elif kind == 'energy_efficiency':
            from src.report.energy_efficiency import energy_html_blocks
            from src.services.energy_efficiency import assess_saved_records
            assessment = assess_saved_records(rows)
            pages.add(heading, 20 + (10 if number == 1 else 0), kind, anchor=kind, new_page=True)
            for body, height in energy_html_blocks(rows, assessment):
                pages.add(body, height, kind + '-data')
        elif kind == 'harmonics':
            ordered = ordered_test_records(rows, kind)
            for start in range(0, len(ordered), 12):
                chunk = ordered[start:start + 12]
                title_block = heading + condition if start == 0 else ''
                pages.add(title_block + _measurement_tables(kind, chunk), 24 + 17 * len(chunk),
                          kind + '-data', anchor=kind if start == 0 else None, new_page=True)
            spectra = [values for record in ordered for values in spectrum_rows(record)]
            for start in range(0, len(spectra), 25):
                chunk = spectra[start:start + 25]
                table = _table(HARMONICS_DETAIL_HEADERS,
                               [[number, order, _fnum(rms, 8), _fnum(relative, 4)]
                                for number, order, rms, relative in chunk], kind='harmonics-spectrum')
                pages.add('<h3>%s</h3>%s' % (HARMONICS_DETAIL_TITLE, table),
                          20 + 8 * len(chunk), 'harmonics-spectrum', new_page=True)
        elif kind in ('ripple', 'dynamic', 'ocp'):
            table = _matrix(kind, rows)
            table_rows = table.count('<tr>')
            block_height = 14 + condition_height + 6 + table_rows * 7
            errors = _failure_table(kind, rows)
            errors_height = 0
            if errors:
                errors_height = 12 + sum(_text_height(_failure_reason(row) or '未确认', width=116, size=11) + 4
                                  for row in rows if _failure_reason(row) or row.get('valid') is False or row.get('confirmed') is False)
            pages.add(heading + condition + table + errors, block_height + errors_height,
                      kind + '-matrix', anchor=kind, new_page=True)
            for gallery in _shot_groups(kind, rows):
                images = gallery.count('<figure>')
                pages.add('<section data-test-type="%s">%s</section>' % (kind, gallery), math.ceil(images / 2) * 50 + 8,
                          kind + '-screenshots')
        elif kind == 'aging':
            summary = thermal_summary(rows)
            table_rows = [[item['channel'], item['name'], _fnum(item['first'], 1), _fnum(item['last'], 1),
                           _fnum(item['maximum'], 1)] for item in summary]
            content = heading + condition + _table(['通道', '测点', '起始(℃)', '最终(℃)', '最高(℃)'], table_rows, kind='temperature-summary')
            content += _temperature_curve(rows)
            pages.add(content, 14 + condition_height + 7 * (len(summary) + 1) + 106, 'aging-summary', anchor=kind, new_page=True)
        else:
            table = _freecombo_tables(rows) if kind == 'freecombo' else _measurement_tables(kind, rows)
            pages.add(heading + condition + table, 14 + condition_height + 8 * (len(rows) + 1), kind + '-data', anchor=kind, new_page=True)
            for gallery in _shot_groups(kind, rows):
                pages.add('<section data-test-type="%s">%s</section>' % (kind, gallery), math.ceil(gallery.count('<figure>') / 2) * 50 + 8, kind + '-screenshots')
        pages.add('<section data-test-type="%s">%s</section>' % (kind, _record_appendix(kind, rows)), 0, kind + '-records')
    pages.flush()
    toc = ['<nav aria-label="报告目录"><h1 class="toc-title">目录</h1><ol class="toc">']
    for anchor, label, level in toc_entries:
        toc.append('<li class="toc-level-%d"><a href="#%s">%s</a><span class="dots"></span><span class="toc-page-number">%d</span></li>' %
                   (level, anchor, _esc(label), pages.anchors.get(anchor, 2)))
    toc.append('</ol></nav>')
    rendered_pages = [_page(''.join(toc), title, kind='contents', page=1)]
    rendered_pages.extend(_page(body, title, kind=kind, page=index + 2) for index, (body, kind) in enumerate(pages.pages))
    selected_status = {kind: '已测量' if kind in populated else '未测量' if kind in selected else '未选入' for kind in _ORDER}
    provenance = {'template_id': TEMPLATE_ID, 'snapshot_id': meta.get('snapshot_id'), 'generated_at': generated_at,
                  'snapshot_time': china_timestamp(meta['generated_at']) if meta.get('generated_at') else None,
                  'records_count': count, 'counts': {kind: len(records[kind]) for kind in selected},
                  'selected_status': selected_status, 'facts': meta.get('facts'),
                  'explicit_failures': sum(row.get('valid') is False or bool(_failure_reason(row)) for kind in selected for row in records[kind]),
                  'efficiency_load_basis': {str(key): _load_reference(group)[1] for key, group in _group_records(
                      [row for row in records['efficiency'] if not is_efficiency_no_load(row) and not is_zero_load_setpoint(row)], _voltage_key).items()}}
    page_content = ''.join(rendered_pages).replace('__REPORT_TOTAL_PAGES__', str(len(rendered_pages)))
    page_content += '<template id="report-metadata">%s</template>' % _esc(_json(provenance))
    return ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="report-template" content="%s"><title>%s</title><style>%s</style></head><body>'
            '<div class="toolbar no-print"><strong>整机测试报告</strong><button type="button" onclick="window.print()">打印 / PDF</button></div>'
            '<main class="document">%s</main></body></html>' % (TEMPLATE_ID, _esc(title), _CSS, page_content))


class FullReportGenerator:
    def build(self, all_records, meta=None):
        return render_report(all_records, meta)
