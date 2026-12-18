"""Efficiency table/quality schema shared by CSV and workbook exports."""
from src.domain.efficiency_results import efficiency_number, efficiency_summary, is_pd_cc_off_no_load, is_adapter_no_load, is_protocol_no_load, is_efficiency_no_load


QUALITY_HEADERS = ['采样方式', '有效采样数', '采样时长(s)', '积分时长(s)', '积分窗口数', '收敛', '采样质量说明', '失败原因']
NO_LOAD_HEADERS = ['测量工况', 'VBUS积分前(V)', 'VBUS积分后(V)']


def no_load_label(record):
    if is_adapter_no_load(record) or is_protocol_no_load(record):
        proof = record.get('no_load_connection') or {}
        valid = (isinstance(proof, dict) and proof.get('state') == 'load_off_acknowledged'
                 and proof.get('source') == 'electronic_load_command_ack'
                 and proof.get('output_off_ack') is True and proof.get('current_zero_ack') is True)
        label = '适配器空载' if is_adapter_no_load(record) else str(record.get('protocol') or record.get('fast_charge_protocol')).strip().upper() + '空载'
        return label if valid else label + '（负载关闭未确认）'
    if not is_pd_cc_off_no_load(record):
        return ''
    connection = record.get('no_load_connection')
    verified = isinstance(connection, dict) and connection.get('state') == 'cc_released_verified'
    return '空载（CC已释放）' if verified else '空载（CC释放未核验）'


def no_load_observation(record, phase):
    for key in ('km003c_observation', 'no_load_connection'):
        observations = record.get(key)
        sample = observations.get(phase) if isinstance(observations, dict) else None
        if isinstance(sample, dict) and sample.get('status') == 'measured':
            voltage = efficiency_number(sample.get('voltage_v'))
            if voltage is not None:
                return voltage
    return None


def no_load_cells(record):
    if not is_efficiency_no_load(record):
        return ['', '', '']
    return [no_load_label(record)] + [value if (value := no_load_observation(record, phase)) is not None else ''
                                    for phase in ('before', 'after')]


def efficiency_display_record(record):
    """Normalize target labels only; preserve real readings and the source snapshot."""
    if is_pd_cc_off_no_load(record):
        return {**record, 'pd_v': 0, 'cur': 0, 'eff': None}
    if is_adapter_no_load(record) or is_protocol_no_load(record):
        return {**record, 'pd_v': 5 if is_protocol_no_load(record) else record.get('pd_v'),
                'cur': 0, 'vout': None, 'iout': None, 'pout': None, 'eff': None}
    return record


def no_load_table(records):
    """One row per actual shared measurement, never clone it into voltage groups."""
    headers = ['AC (V/Hz)', '工况', '目标 (V/A)', '输入功耗 (W)', 'VBUS前/后 (V)', '时间']
    rows = []
    def number(value):
        parsed = efficiency_number(value)
        return '' if parsed is None else format(parsed, '.9g')
    for record in records:
        if not is_efficiency_no_load(record):
            continue
        readings = [number(no_load_observation(record, phase)) for phase in ('before', 'after')]
        rows.append(['%s/%s' % (number(record.get('ac_v')), number(record.get('ac_f'))),
                     no_load_label(record), '0 A' if is_adapter_no_load(record) else '5 V / 0 A' if is_protocol_no_load(record) else '0 V / 0 A', number(record.get('pin')),
                     ' / '.join(value or '—' for value in readings), record.get('timestamp', '')])
    return headers, rows


def has_power_quality(records):
    """Keep the paired optional columns when either measurement was supplied."""
    return any(row.get('thd') is not None or row.get('pf') is not None for row in records)


def protocol_label(record):
    """Only explicit protocol metadata identifies a protocol; pd_v is a legacy key."""
    labels = {'pd': 'PD', 'qc': 'QC', 'qc2': 'QC 2.0', 'qc3': 'QC 3.0',
              'ufcs': 'UFCS', 'adapter': '适配器'}
    for key in ('protocol', 'fast_charge_protocol'):
        value = record.get(key)
        if isinstance(value, str) and value.strip().lower() in labels:
            return labels[value.strip().lower()]
    return ''


def with_protocol_column(headers, rows, records):
    """Append identity without shifting existing measurements, charts or screenshots."""
    labels = [protocol_label(record) for record in records]
    if not any(labels):
        return headers, rows
    return headers + ['协议'], [row + [label] for row, label in zip(rows, labels)]


def has_quality(records):
    return any(row.get('measurement_method') or row.get('error_reason') for row in records)


def quality_cells(row):
    return [{'steady': '稳态平均', 'integration': '功率积分'}.get(row.get('measurement_method'), ''),
            row.get('samples', ''), row.get('measurement_duration_s', ''), row.get('integration_s', ''),
            row.get('integration_windows', ''),
            ('是' if row['converged'] else '否') if row.get('converged') is not None else '',
            row.get('quality_reason', ''), row.get('error_reason', '')]


def build_efficiency_csv(records):
    has_pd = any(row.get('pd_v') is not None or is_pd_cc_off_no_load(row) for row in records)
    has_optional = has_power_quality(records)
    quality = has_quality(records)
    has_no_load = any(is_efficiency_no_load(row) for row in records)
    headers = ['#', 'AC_V', 'AC_F'] + (['V_set(V)'] if has_pd else [])
    headers += ['I_set(A)', 'Pin(W)', 'Vout(V)', 'Iout(A)', 'Pout(W)', 'Eff(%)']
    headers += ['THD(%)', 'PF'] if has_optional else []
    headers += QUALITY_HEADERS if quality else []
    headers += NO_LOAD_HEADERS if has_no_load else []
    keys = ['cur', 'pin', 'vout', 'iout', 'pout', 'eff'] + (['thd', 'pf'] if has_optional else [])
    rows = []
    for record in records:
        record = efficiency_display_record(record)
        row = [record.get(key, '') for key in ('n', 'ac_v', 'ac_f')]
        if has_pd:
            row.append(record.get('pd_v') if record.get('pd_v') is not None else '')
        for key in keys:
            value = efficiency_number(record.get(key))
            row.append(value if value is not None else '')
        if quality:
            row.extend(quality_cells(record))
        if has_no_load:
            row.extend(no_load_cells(record))
        rows.append(row)
    headers, rows = with_protocol_column(headers, rows, records)
    summary = efficiency_summary(records)
    summary_rows = []
    if summary.get('eff_count'):
        summary_rows = [['统计摘要', ''], ['平均效率', '%.4f' % summary['eff_avg']],
                        ['最低效率', '%.4f' % summary['eff_min']], ['最高效率', '%.4f' % summary['eff_max']],
                        ['效率标准差', '%.4f' % summary['eff_std']], ['测试记录数', str(summary['total'])]]
        for row in summary_rows:
            row.extend([''] * (len(headers) - len(row)))
    return headers, rows, summary_rows
