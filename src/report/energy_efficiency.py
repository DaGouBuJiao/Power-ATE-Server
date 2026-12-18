"""Energy-test tables from frozen records and an explicit assessment snapshot."""
import html
import json
import math
from datetime import datetime

from src.domain.efficiency_results import efficiency_number
from src.report.efficiency_order import ordered_efficiency_records


ENERGY_SHEETS = ('七级能效测试',)
_STATUS = {'pass': '所测门限通过', 'fail': '所测门限不通过', 'incomplete': '数据不完整',
           'not_applicable': '不适用', 'not_assessed': '未评估', 'reported': '仅记录',
           'not_required': '无需判定'}
_CHECK_LOADS = {'average_efficiency': (100, 75, 50, 25), 'avg': (100, 75, 50, 25),
                'low_load_efficiency': (10,), 'light': (10,),
                'rated_power_factor': (100,), 'pf': (100,)}


def _safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(key): _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    return value


def _text(value):
    if value is None:
        return ''
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(_safe(value), ensure_ascii=False, allow_nan=False)
    return str(_safe(value) if _safe(value) is not None else '')


def _display(value):
    value = _safe(value)
    if value is None:
        return '—'
    if isinstance(value, float):
        return ('%.6f' % value).rstrip('0').rstrip('.')
    return _text(value)


def _is_no_load(record):
    return record.get('measurement_kind') == 'no_load' or record.get('load_percent') == 0


def _confirmation_time(value):
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else None
        return stamp is not None and stamp.tzinfo is not None and stamp.utcoffset() is not None
    except (ValueError, TypeError, OverflowError):
        return False


def _connection_cells(record):
    """Describe saved evidence; this is not a substitute for the rule assessment."""
    if not _is_no_load(record):
        return ['', '', '', '']
    source = record.get('measurement_source')
    source_label = ('仅测AC输入功率' if source == 'ac_input_only' else
                    _text(source) if source else '未记录，不能确认仅测输入功率')
    connection = record.get('no_load_connection')
    if not isinstance(connection, dict):
        return [source_label, '未确认断线', '', '']
    recorded_state = connection.get('state')
    meta = record.get('energy_efficiency_meta')
    product = meta.get('product') if isinstance(meta, dict) else None
    if recorded_state in ('cc_released_verified', 'load_off_acknowledged'):
        from src.domain.energy_efficiency import _no_load_connection_error
        error = _no_load_connection_error(record, product)
        if recorded_state == 'load_off_acknowledged':
            return [source_label, error or '电子负载已关闭并归零', '', '电子负载 OFF/0 A 确认']
        return [source_label, error or 'CC已释放，VBUS持续核验通过',
                _safe(connection.get('confirmed_at')), 'POWER-Z CC释放']
    ports = connection.get('ports')
    if isinstance(ports, dict) and isinstance(product, dict) and product.get('output_type') == 'multiport':
        requested = product.get('ports')
        expected = {port['id'] for port in requested if isinstance(port, dict) and isinstance(port.get('id'), str)} if isinstance(requested, list) else set()
        verified = (bool(expected) and ports.keys() == expected
                    and all(isinstance(proof, dict) and proof.get('verified') is True for proof in ports.values())
                    and record.get('measurement_status') == 'valid')
        return [source_label, '各端口空载状态已核验' if verified else '端口空载证据不完整', '', '逐端口核验']
    confirmed_at = connection.get('confirmed_at')
    checkpoint_id = connection.get('checkpoint_id')
    if recorded_state != 'operator_confirmed_detached':
        status = '未确认断线' + ('（记录状态：%s）' % _text(recorded_state) if recorded_state else '')
    elif (connection.get('source') != 'operator_checkpoint'
          or connection.get('checkpoint_kind') != 'energy_no_load_detach'
          or not isinstance(checkpoint_id, str) or not checkpoint_id.strip()
          or not _confirmation_time(confirmed_at)):
        status = '断线确认信息不完整'
    else:
        meta_run = meta.get('run_id') if isinstance(meta, dict) else None
        owners = [value for value in (record.get('run_id'), record.get('task_id'), meta_run) if value]
        from src.domain.energy_efficiency import _evidence_run_ids
        if (not record.get('run_id') or any(value != record.get('run_id') for value in owners)
                or connection.get('run_id') not in _evidence_run_ids(record)):
            status = '断线确认不属于本次运行'
        else:
            status = '人工确认已断线'
    return [source_label, status, _safe(confirmed_at), _safe(checkpoint_id)]


def assessment_rows(assessment):
    assessment = assessment or {}
    rows = [['阈值比对', _STATUS.get(assessment.get('threshold_status'), '数据不完整')],
            ['完整法规符合性', _STATUS.get(assessment.get('compliance_status'), '未评估')],
            ['说明', assessment.get('reason') or '本结果仅作研发阈值比对，不代替完整法规测试方法及认证。']]
    standard = assessment.get('standard') or {}
    if standard:
        rows.append(['比对标准', standard.get('name') or standard.get('id', '')])
        rows.append(['适用日期', standard.get('application_date', '')])
    for key, label in (('method_limitations', '方法限制'), ('warnings', '提示')):
        for value in assessment.get(key) or []:
            rows.append([label, _text(value)])
    for key, label in (('missing_points', '缺失测点'), ('invalid_records', '无效测点')):
        for point in assessment.get(key) or []:
            rows.append([label, '%s：%s' % (point.get('point_id', ''), point.get('reason', ''))])
    for child in assessment.get('assessments') or []:
        rows.append(['各标准判定', '%s：%s；%s' % (child.get('standard_id', child.get('standard', {}).get('id', '')), _STATUS.get(child.get('status'), '数据不完整'), child.get('reason', ''))])
    def checks(values):
        for check in values:
            unit = check.get('unit', '')
            value = check.get('value')
            measured = _display(value)
            limit = check.get('limit')
            description = '%s；实测 %s%s' % (_STATUS.get(check.get('status'), '数据不完整'), measured, unit)
            if limit is not None:
                description += '；要求 %s %s%s' % (check.get('comparison', ''), _display(limit), unit)
            if check.get('reason'):
                description += '；' + _text(check['reason'])
            rows.append([check.get('label') or check.get('id', '测量项'), description])

    if not assessment.get('groups'):
        checks(assessment.get('checks') or [])
    for group in assessment.get('groups') or []:
        rows.append(['测试工况', group.get('label') or group.get('id', '')])
        rows.append(['额定 / 负载基准', '%s V / %s A / %s W；基准 %s A' % (
            _text(group.get('voltage')), _text(group.get('rated_current')),
            _text(group.get('rated_power')), _text(group.get('reference_current')))])
        checks(group.get('checks') or [])
    return rows


def _quantity(value, unit):
    value = efficiency_number(value)
    return '' if value is None else format(value, '.9g') + (' ' if unit and unit != '%' else '') + unit


def _ac_condition(voltage, frequency):
    values = [value for value in (_quantity(voltage, 'V'), _quantity(frequency, 'Hz')) if value]
    return 'AC ' + ' / '.join(values) if values else ''


def _output_condition(voltage, current):
    return ' / '.join(filter(None, (_quantity(voltage, 'V'), _quantity(current, 'A'))))


def _port_condition(point):
    ports = point.get('ports')
    if not isinstance(ports, list):
        return ''
    return ' / '.join('%s %s' % (port.get('port_id', ''), _quantity(port.get('voltage'), 'V'))
                      for port in ports if isinstance(port, dict))


def _load_label(point):
    load = _quantity(point.get('load_percent'), '%')
    return load + '负载' if load else _quantity(point.get('cur'), 'A') or '负载未记录'


def _verdict(assessment, *, overall=False):
    status = assessment.get('threshold_status') or assessment.get('status')
    reason = assessment.get('reason')
    if overall and reason == '按标准独立判定；完整法规符合性未评估':
        reason = ''  # The sheet already shows each standard and the regulatory scope.
    if not overall and assessment.get('checks') and status in ('pass', 'fail'):
        reason = ''
    if not reason and not (assessment.get('groups') or assessment.get('checks') or assessment.get('assessments')):
        reason = '；'.join(assessment.get('warnings') or [])
    parts = [_STATUS.get(status, '数据不完整'), reason]
    if overall:
        scope = '完整法规符合性' + _STATUS.get(assessment.get('compliance_status'), '未评估')
        if not reason or scope not in reason:
            parts.append(scope)
        if any(text.startswith('调试运行') for text in assessment.get('method_limitations') or ()):
            parts.append('仅供调试')
    return '\n'.join(filter(None, parts))


def _multiport_rule_points(points, required_ac, check_id, combination, loads):
    if not required_ac:
        return []
    expected_ac = required_ac.get('voltage'), required_ac.get('frequency')
    candidates = [point for point in points if (point.get('ac_v'), point.get('ac_f')) == expected_ac]
    if check_id == 'no_load':
        return [point for point in candidates if point.get('measurement_kind') == 'no_load']
    if check_id == 'light':
        combination += ':light'
    return [point for point in candidates if point.get('load_percent') in loads
            and combination in point.get('combination_ids', [])]


def _check_rows(assessment, standard, combined=None):
    standard_name = standard.get('name') or standard.get('id', '')
    required_ac = standard.get('required_ac') or {}
    combined = combined or {}
    issue_source = combined if combined.get('measured_points') is not None else assessment
    problems = {entry.get('point_id'): entry.get('reason')
                for entry in (issue_source.get('missing_points') or []) + (issue_source.get('invalid_records') or [])
                if isinstance(entry.get('point_id'), str)}
    for group in assessment.get('groups') or [{'checks': assessment.get('checks') or []}]:
        points = group.get('points') or []
        for check in group.get('checks') or []:
            check_id, _, combination = check.get('id', '').partition(':')
            load = _CHECK_LOADS.get(check_id, ())
            is_no_load = check_id in ('no_load', 'no_load_power')
            point_id = check.get('point_id')
            related = [point for point in points if (point_id and point.get('point_id') == point_id)
                       or point.get('load_percent') in load]
            if not points and combined.get('points'):
                related = _multiport_rule_points(combined['points'], required_ac, check_id, combination, load)
            condition = (related or points or [{}])[0]
            ac = _ac_condition(condition.get('ac_v', required_ac.get('voltage')),
                               condition.get('ac_f', required_ac.get('frequency')))
            reference_current = group.get('reference_current') or group.get('rated_current')
            output = '' if is_no_load else (_output_condition(group.get('voltage'), reference_current)
                                            or _port_condition(condition))
            conditions = [ac, output]
            if len(load) > 1:
                conditions.append('负载 ' + ' / '.join('%s%%' % value for value in load))
            context = ' · '.join(filter(None, conditions))
            item = '\n'.join(filter(None, (check.get('label') or check_id, context)))

            unit = check.get('unit', '')
            limit = _quantity(check.get('limit'), unit)
            candidates = check.get('candidate_limits') or (group.get('no_load_candidate_limits_W') if is_no_load else None)
            if candidates:
                rule = '候选上限 ' + ' / '.join(_quantity(value, unit) for value in candidates)
            elif limit:
                comparison = {'>=': '≥', '<=': '≤'}.get(check.get('comparison'), check.get('comparison', ''))
                rule = comparison + ' ' + limit
            else:
                rule = '仅披露，无数值门限'

            reading = _quantity(check.get('value'), unit)
            status = _STATUS.get(check.get('status'), '数据不完整')
            result = [status + '｜判定值 ' + reading if reading else status]
            reason = check.get('reason')
            if reason and check_id not in ('average_efficiency', 'low_load_efficiency'):
                result.append(reason)
            if check.get('status') == 'incomplete':
                for point in related:
                    problem = problems.get(point.get('point_id'))
                    if problem and problem != reason:
                        result.append(_load_label(point) + '：' + problem)
            yield item, '\n'.join(filter(None, (standard_name, rule))), '\n'.join(dict.fromkeys(result))


def _recorded_efficiency(record, sample):
    reading = _quantity(record.get('eff'), '%') or _quantity(sample.get('efficiency'), '%')
    if reading:
        return reading
    input_power = efficiency_number(record.get('pin'))
    output_power = efficiency_number(record.get('pout'))
    if input_power and output_power is not None and 0 <= output_power <= input_power:
        return _quantity(100 * (output_power / input_power), '%')
    return ''


def _measurement_rows(records, assessment):
    """Group saved readings by practical test condition, without exporting internal IDs."""
    groups = {}
    measured = assessment.get('measured_points') or {}
    invalid = {item['point_id']: item.get('reason') for item in assessment.get('invalid_records') or []
               if isinstance(item.get('point_id'), str)}
    for record in ordered_efficiency_records(records):
        no_load = _is_no_load(record)
        ac = _ac_condition(record.get('ac_v'), record.get('ac_f'))
        point = record.get('plan_point')
        point = point if isinstance(point, dict) else {}
        port_settings = point.get('ports')
        if no_load:
            item = '空载功率实测'
            output = ''
        elif isinstance(port_settings, list) and port_settings:
            item = '多口带载实测'
            output = ' · '.join(filter(None, (_text(record.get('combination_id')), _port_condition(point))))
        else:
            item = '带载效率实测'
            rated_voltage = record.get('rated_voltage') or record.get('pd_v')
            output = _output_condition(rated_voltage, record.get('reference_current') or record.get('rated_current'))
        context = ' · '.join(filter(None, (ac, output)))
        label = '\n'.join(filter(None, (item, context)))

        record_id = record.get('point_id')
        if not isinstance(record_id, str):
            record_id = None
        sample = measured.get(record_id) or {}
        reading = _quantity(record.get('pin'), 'W') if no_load else _recorded_efficiency(record, sample)
        load = efficiency_number(record.get('load_percent'))
        detail = [reading or '无有效读数']
        if no_load:
            source, state, _, _ = _connection_cells(record)
            detail.extend((source, state))
        failure = (record.get('error_reason') or record.get('quality_reason') or invalid.get(record_id)
                   or ('测量无效' if record.get('measurement_status') == 'failed' or record.get('valid') is False else ''))
        if failure:
            detail.append('未纳入判定：' + _text(failure))
        prefix = '' if no_load else _load_label(record) + '：'
        groups.setdefault(label, []).append((load or 0, prefix + '｜'.join(filter(None, detail))))
    for label, readings in groups.items():
        # Split only long groups (for example, imported retries) so no cell hides results.
        readings.sort(key=lambda entry: -entry[0])
        for offset in range(0, len(readings), 6):
            yield label, '', '\n'.join(reading for _, reading in readings[offset:offset + 6])


def _workbook_rows(records, assessment):
    assessments = assessment.get('assessments') or []
    metadata = assessment.get('metadata') or {}
    single = assessment.get('standard') or metadata.get('standard') or {}
    standards = assessment.get('standards') or metadata.get('standards') or []
    by_id = {standard['id']: standard for standard in standards}
    if len(assessments) > 1:
        criterion = '各适用标准所测门限'
    else:
        standard = standards[0] if standards else single
        criterion = standard.get('name') or standard.get('id', '')
    yield '总体判定', criterion, _verdict(assessment, overall=True)
    if assessments:
        for child in assessments:
            standard_id = child.get('standard_id')
            standard = child.get('standard') or by_id.get(standard_id) or {'id': standard_id or ''}
            yield '标准判定', standard.get('name') or standard.get('id', ''), _verdict(child)
            yield from _check_rows(child, standard, assessment)
    else:
        yield from _check_rows(assessment, single)
    yield from _measurement_rows(records, assessment)


def append_energy_worksheets(workbook, records, assessment):
    """Add a test-and-verdict worksheet using the selected record snapshot."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.utils import get_column_letter

    sheet = workbook.create_sheet(ENERGY_SHEETS[0])
    widths = (44, 46, 66)
    for column, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    rows = [('测试项目', '判定标准', '判定结果'), *_workbook_rows(records, assessment or {})]
    for row_index, values in enumerate(rows, 1):
        line_count = 1
        summary = values[0] in ('总体判定', '标准判定')
        for column, (value, width) in enumerate(zip(values, widths), 1):
            value = ILLEGAL_CHARACTERS_RE.sub('', value)
            cell = sheet.cell(row_index, column, value or None)
            if value:
                cell.data_type = 's'  # Historical text is never an Excel formula.
            cell.font = Font(name='微软雅黑', size=10, bold=row_index == 1 or summary,
                             color='FFFFFF' if row_index == 1 else '172333')
            cell.alignment = Alignment(vertical='top', wrap_text=True)
            if row_index == 1 or summary or row_index % 2 == 0:
                color = '246978' if row_index == 1 else 'DDEEF2' if summary else 'F0F6F8'
                cell.fill = PatternFill('solid', fgColor=color)
            line_count = max(line_count, sum(max(1, math.ceil(sum(2 if ord(char) > 127 else 1 for char in line)
                                                              / (width - 2))) for line in value.splitlines()))
        sheet.row_dimensions[row_index].height = 26 if row_index == 1 else max(22, min(400, line_count * 15 + 5))
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = sheet.dimensions
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = 'landscape'
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.print_title_rows = '1:1'
    return ENERGY_SHEETS


def energy_html_blocks(records, assessment):
    """Bounded report blocks; caller owns page numbering and shared layout."""
    def table(headers, rows):
        escape = lambda value: html.escape(_display(value))
        return ('<div class="table-scroll"><table class="rt" data-kind="energy-efficiency">'
                '<thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
                    ''.join('<th>%s</th>' % escape(value) for value in headers),
                    ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % escape(value) for value in row)
                            for row in rows)))

    def height(values):
        return 7 + sum(max(math.ceil(sum(1 if ord(char) > 127 else .55 for char in _text(value)) / 18)
                               for value in row) * 5 + 2 for row in values)

    summary_rows = assessment_rows(assessment)
    for index in range(0, len(summary_rows), 5):
        chunk = summary_rows[index:index + 5]
        yield table(['评估项目', '结果 / 说明'], chunk), height(chunk)
    columns = ('n', 'ac_v', 'rated_voltage', 'load_percent', 'pin', 'pout', 'eff')
    headers = ['#', 'AC(V)', '额定输出(V)', '负载(%)', 'Pin(W)', 'Pout(W)', '效率(%)']
    ordered = ordered_efficiency_records(records)
    for index in range(0, len(ordered), 20):
        chunk = ordered[index:index + 20]
        values = [[('' if _is_no_load(record) and record.get(key) is None else record.get(key))
                   for key in columns] for record in chunk]
        yield table(headers, values), 12 + len(chunk) * 7
    for record in ordered:
        if not _is_no_load(record):
            continue
        source, state, confirmed_at, checkpoint_id = _connection_cells(record)
        connection = record.get('no_load_connection')
        connection = connection if isinstance(connection, dict) else {}
        dc_note = '仅设为0 A不能证明输出和协议连接已断开。'
        if record.get('measurement_source') == 'ac_input_only':
            dc_note = ('输入端专用测量未采集DC侧；相应输出电压、电流、功率、效率和PF留空。'
                       if all(record.get(key) is None for key in ('vout', 'iout', 'pout', 'eff', 'pf'))
                       else '记录仍含DC或PF值，需核对是否独立输入端测量；导出保留原值。')
        evidence_rows = [
            ['空载测量来源', source],
            ['输入采样方法', '%s；积分 %s s；采样 %s s' % (
                {'integration': '功率积分', 'steady': '稳态平均'}.get(record.get('measurement_method'),
                                                        _display(record.get('measurement_method'))),
                _display(record.get('integration_s')), _display(record.get('measurement_duration_s')))],
            ['空载状态核验', state],
            ['确认时间', confirmed_at], ['核验方式', checkpoint_id],
            ['确认关联运行', connection.get('run_id')],
            ['确认方式', '人工操作确认' if connection.get('source') == 'operator_checkpoint' else connection.get('source')],
            ['DC侧读数', dc_note],
        ]
        for index in range(0, len(evidence_rows), 4):
            chunk = evidence_rows[index:index + 4]
            yield table(['空载记录 %s' % _text(record.get('n')), '测量来源与状态核验'], chunk), height(chunk)
    reasons = {}
    for record in ordered:
        reason = record.get('error_reason') or record.get('quality_reason')
        if reason:
            reasons.setdefault(_text(reason), []).append(_text(record.get('n')))
    for reason, numbers in reasons.items():
        values = [['、'.join(numbers), reason]]
        yield table(['记录', '采样 / 异常说明'], values), height(values)
