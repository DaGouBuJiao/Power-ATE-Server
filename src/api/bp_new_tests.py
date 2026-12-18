# -*- coding: utf-8 -*-
"""
三项新测试数据管理 Blueprint (纹波/动态响应/过流点)
包含: records 查询、clear、CSV 导出。
数据存储在 app_state 共享层 (ripple_records / dynamic_records / ocp_records),
通过 st.<name> 访问, 确保 main.py 的 /api/run/{ripple,dynamic,ocp} 清空操作
与引擎回调写入的数据对同一列表可见。
"""
import os, time, io, csv, urllib.parse
from contextlib import contextmanager, nullcontext
from flask import Blueprint, jsonify, Response, request

from src.services.runtime import get_services, state as st
from src.utils.file_helper import export_csv
from src.utils.logger import log as _log
from src.utils.record_time import record_for_display

bp = Blueprint('new_tests', __name__)


class _ClearRejected(Exception):
    def __init__(self, message, code='task_state_unavailable'):
        super().__init__(message)
        self.code = code


@contextmanager
def _clear_admission(services):
    """Hold the same admission lock as start, through clear and persistence."""
    try:
        engine = services.engine
        ensure = getattr(engine, '_ensure_lifecycle', None)
        if callable(ensure):
            ensure()
        lock = getattr(engine, '_task_lock', None)
        snapshot = getattr(engine, 'task_snapshot', None)
    except Exception:
        raise _ClearRejected('无法确认测试状态，禁止清空记录') from None
    if lock is None or not callable(snapshot):
        raise _ClearRejected('无法确认测试状态，禁止清空记录')
    with lock:
        try:
            task = snapshot()
            thread = getattr(engine, '_thread', None)
            alive = thread is not None and thread.is_alive()
            active = getattr(engine, '_task_active', False)
            legacy_running = getattr(services.state, 'test_running', False)
        except Exception:
            raise _ClearRejected('无法确认测试状态，禁止清空记录') from None
        if not isinstance(task, dict) or task.get('state') not in (
                'idle', 'completed', 'failed', 'cancelled'):
            raise _ClearRejected('测试运行或收尾中，禁止清空记录', 'test_running')
        if active or alive or legacy_running:
            raise _ClearRejected('测试运行或收尾中，禁止清空记录', 'test_running')
        yield


def _clear_log(message):
    # Diagnostics cannot reject a committed clear and encourage resubmission.
    try:
        _log(message)
    except Exception:
        pass


def _persist_clear(state, response):
    saved = False
    reason = '当前服务未配置自动备份保存能力'
    try:
        backup = getattr(state, '_auto_backup_records', None)
        if callable(backup):
            lock = getattr(state, '_records_backup_lock', None)
            with lock if lock is not None else nullcontext():
                saved = backup(allow_empty=True) is True
                detail = getattr(state, '_records_backup_error', None)
                reason = detail if isinstance(detail, str) and detail else '自动备份写入失败'
    except Exception as error:
        reason = '自动备份执行异常（%s）' % type(error).__name__
    response['backup_saved'] = saved
    if not saved:
        response['warning'] = ('记录已清空，但%s；本次修改尚未写入备份，'
                               '服务重启后可能丢失。请勿重复提交本次操作。') % reason
        _clear_log('records: %s' % response['warning'])


def _clear_records(kind):
    services = get_services()
    try:
        with _clear_admission(services):
            try:
                previous = services.records.clear(kind)
            except Exception as error:
                return jsonify({'ok': False, 'code': 'record_clear_failed',
                                'error': '记录清空失败（%s）' % type(error).__name__}), 500
            response = {'ok': True, 'test_type': kind, 'records': [], 'count': 0,
                        'deleted': len(previous)}
            _persist_clear(services.state, response)
    except _ClearRejected as error:
        return jsonify({'ok': False, 'code': error.code, 'error': str(error)}), 409
    try:
        services.state._broadcast({'event': 'records_sync', 'data': {'test_type': kind}})
    except Exception as error:
        _clear_log('records: 记录已清空，同步通知失败: %s' % type(error).__name__)
    return jsonify(response)


def _csv_download_response(headers, rows, filename):
    """服务器模式: 构建 CSV 并返回浏览器下载 Response"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    csv_content = output.getvalue()
    output.close()
    ascii_fallback = filename.encode('ascii', 'replace').decode('ascii')
    encoded_filename = urllib.parse.quote(filename)
    disposition = "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_fallback, encoded_filename)
    return Response(
        '\ufeff' + csv_content,
        mimetype='text/csv',
        headers={'Content-Disposition': disposition}
    )


def _export_csv_common(headers, rows, fname):
    """导出 CSV: 服务器模式返回下载, 桌面模式保存到桌面。
    ?dl=1 强制返回下载响应 (移动端手势内导航下载, 不受桌面模式影响)。
    """
    if st.headless_server_mode or request.args.get('dl') == '1':
        return _csv_download_response(headers, rows, fname)
    path = os.path.join(os.path.expanduser('~'), 'Desktop', fname)
    export_csv(path, headers, rows)
    return jsonify({'ok': True, 'path': path})


# ==================== 数据查询 API ====================
@bp.route('/api/ripple/records', methods=['GET'])
def api_ripple_records():
    """获取纹波测试记录"""
    with st._ripple_lock:
        return jsonify({'records': [record_for_display(r) for r in st.ripple_records], 'count': len(st.ripple_records)})

@bp.route('/api/dynamic/records', methods=['GET'])
def api_dynamic_records():
    """获取动态响应测试记录"""
    with st._dynamic_lock:
        return jsonify({'records': [record_for_display(r) for r in st.dynamic_records], 'count': len(st.dynamic_records)})

@bp.route('/api/ocp/records', methods=['GET'])
def api_ocp_records():
    """获取过流点测试记录"""
    with st._ocp_lock:
        return jsonify({'records': list(st.ocp_records), 'count': len(st.ocp_records)})

@bp.route('/api/cpscan/records', methods=['GET'])
def api_cpscan_records():
    """获取恒功率扫描测试记录"""
    with st._cpscan_lock:
        return jsonify({'records': list(st.cpscan_records), 'count': len(st.cpscan_records)})

@bp.route('/api/aging/records', methods=['GET'])
def api_aging_records():
    """获取老化温度测试记录"""
    with st._aging_lock:
        return jsonify({'records': list(st.aging_records), 'count': len(st.aging_records)})


# ==================== 数据清空 API ====================
@bp.route('/api/ripple/clear', methods=['POST'])
def api_ripple_clear():
    return _clear_records('ripple')

@bp.route('/api/dynamic/clear', methods=['POST'])
def api_dynamic_clear():
    return _clear_records('dynamic')

@bp.route('/api/ocp/clear', methods=['POST'])
def api_ocp_clear():
    return _clear_records('ocp')

@bp.route('/api/cpscan/clear', methods=['POST'])
def api_cpscan_clear():
    return _clear_records('cpscan')

@bp.route('/api/aging/clear', methods=['POST'])
def api_aging_clear():
    return _clear_records('aging')


# ==================== CSV 导出 API ====================
@bp.route('/api/export/ripple', methods=['GET', 'POST'])
def api_export_ripple():
    """导出纹波测试 XLSX (委托 bp_export 通用 XLSX 导出, 含截图嵌入)"""
    with st._ripple_lock:
        records = list(st.ripple_records)
    if not records:
        return jsonify({'ok': False, 'error': '无纹波测试数据'}), 400
    # 委托 bp_export.export_single_type 生成 XLSX (含截图嵌入、格式化表头)
    from src.api.bp_export import export_single_type
    return export_single_type('ripple')


@bp.route('/api/export/dynamic', methods=['GET', 'POST'])
def api_export_dynamic():
    """导出动态响应测试 XLSX (委托 bp_export 通用 XLSX 导出, 含截图嵌入)"""
    with st._dynamic_lock:
        records = list(st.dynamic_records)
    if not records:
        return jsonify({'ok': False, 'error': '无动态响应测试数据'}), 400
    # 委托 bp_export.export_single_type 生成 XLSX (含截图嵌入、格式化表头)
    from src.api.bp_export import export_single_type
    return export_single_type('dynamic')


@bp.route('/api/export/ocp', methods=['GET', 'POST'])
def api_export_ocp():
    """导出过流点测试 CSV"""
    with st._ocp_lock:
        records = list(st.ocp_records)
    if not records:
        return jsonify({'ok': False, 'error': '无过流点测试数据'}), 400
    has_pdv = any(r.get('pd_v') is not None for r in records)
    headers = ['#', 'AC_V', 'AC_F']
    if has_pdv: headers.append('PD_V')
    headers.extend(['Start(A)', 'Step(A)', 'Max(A)', 'OCP_I(A)', 'OCP_V(V)', 'Trip(s)', 'V_base(V)', 'Screenshot', 'Time'])
    rows = []
    for r in records:
        row = [r.get('n', ''), r.get('ac_v', ''), r.get('ac_f', '')]
        if has_pdv: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([
            r.get('start_current', ''), r.get('step_current', ''), r.get('max_current', ''),
            r.get('ocp_current') if r.get('ocp_current') is not None else 'N/A',
            r.get('ocp_voltage') if r.get('ocp_voltage') is not None else 'N/A',
            r.get('trip_time') if r.get('trip_time') is not None else 'N/A',
            r.get('v_baseline') if r.get('v_baseline') is not None else '',
            r.get('screenshot') or '', r.get('timestamp', ''),
        ])
        rows.append(row)
    return _export_csv_common(headers, rows, '过流点测试_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))


@bp.route('/api/export/cpscan', methods=['GET', 'POST'])
def api_export_cpscan():
    """导出恒功率扫描测试 CSV"""
    with st._cpscan_lock:
        records = list(st.cpscan_records)
    if not records:
        return jsonify({'ok': False, 'error': '无恒功率扫描测试数据'}), 400
    headers = ['#', 'AC_V', 'AC_F', 'VF_Group', 'I_set(A)', 'Vout(V)', 'Iout(A)', 'Power(W)', 'Dropout', 'Time']
    rows = []
    for r in records:
        row = [
            r.get('n', ''), r.get('ac_v', ''), r.get('ac_f', ''),
            r.get('vf_group', ''),
            r.get('cur') if r.get('cur') is not None else '',
            r.get('vout') if r.get('vout') is not None else '',
            r.get('iout') if r.get('iout') is not None else '',
            r.get('power') if r.get('power') is not None else '',
            '是' if r.get('dropout') else '否',
            r.get('timestamp', ''),
        ]
        rows.append(row)
    return _export_csv_common(headers, rows, '恒功率扫描_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))


@bp.route('/api/aging/export', methods=['GET', 'POST'])
def api_export_aging():
    """导出老化温度测试 CSV。
    表头: 时间戳, 已运行(s), 输出电压(V), 输出电流(A), <通道名 x N>; 每采样一行。
    断偶/通道关/负载未回读 (None) 导出为空字符串。
    """
    with st._aging_lock:
        records = list(st.aging_records)
    if not records:
        return jsonify({'ok': False, 'error': '无老化温度测试数据'}), 400
    # 通道名取最后一条记录 (整个测试同一套名称); 兼容缺失
    last = records[-1]
    names = last.get('names') or []
    n_ch = 0
    for r in records:
        n_ch = max(n_ch, len(r.get('temps') or []))
    if len(names) < n_ch:
        names = list(names) + ['CH%d' % (i + 1) for i in range(len(names), n_ch)]
    headers = ['时间戳', '已运行(s)', '输出电压(V)', '输出电流(A)'] + [names[i] for i in range(n_ch)]
    rows = []
    for r in records:
        temps = r.get('temps') or []
        vout = r.get('vout')
        iout = r.get('iout')
        row = [r.get('ts', ''), r.get('elapsed', ''),
               '' if vout is None else vout, '' if iout is None else iout]
        for i in range(n_ch):
            v = temps[i] if i < len(temps) else None
            row.append('' if v is None else v)
        rows.append(row)
    return _export_csv_common(headers, rows, '老化温度曲线_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))


# ==================== 五项波形/保护测试 (短路/原边Vds/副边Vds/ZVS/CS) ====================
# ---- 记录查询 ----
@bp.route('/api/short/records', methods=['GET'])
def api_short_records():
    with st._short_lock:
        return jsonify({'records': list(st.short_records), 'count': len(st.short_records)})

@bp.route('/api/primary_vds/records', methods=['GET'])
def api_primary_vds_records():
    with st._primary_vds_lock:
        return jsonify({'records': list(st.primary_vds_records), 'count': len(st.primary_vds_records)})

@bp.route('/api/secondary_vds/records', methods=['GET'])
def api_secondary_vds_records():
    with st._secondary_vds_lock:
        return jsonify({'records': list(st.secondary_vds_records), 'count': len(st.secondary_vds_records)})

@bp.route('/api/zvs/records', methods=['GET'])
def api_zvs_records():
    with st._zvs_lock:
        return jsonify({'records': list(st.zvs_records), 'count': len(st.zvs_records)})

@bp.route('/api/cs/records', methods=['GET'])
def api_cs_records():
    with st._cs_lock:
        return jsonify({'records': list(st.cs_records), 'count': len(st.cs_records)})

# ---- 记录清空 ----
@bp.route('/api/short/clear', methods=['POST'])
def api_short_clear():
    return _clear_records('short')

@bp.route('/api/primary_vds/clear', methods=['POST'])
def api_primary_vds_clear():
    return _clear_records('vds_primary')

@bp.route('/api/secondary_vds/clear', methods=['POST'])
def api_secondary_vds_clear():
    return _clear_records('vds_secondary')

@bp.route('/api/zvs/clear', methods=['POST'])
def api_zvs_clear():
    return _clear_records('zvs')

@bp.route('/api/cs/clear', methods=['POST'])
def api_cs_clear():
    return _clear_records('cs')

# ---- CSV 导出 ----
@bp.route('/api/export/short', methods=['GET', 'POST'])
def api_export_short():
    with st._short_lock:
        records = list(st.short_records)
    if not records:
        return jsonify({'ok': False, 'error': '无短路保护测试数据'}), 400
    has_pdv = any(r.get('pd_v') is not None for r in records)
    headers = ['#', '模式', 'AC_V', 'AC_F']
    if has_pdv: headers.append('PD_V')
    headers.extend(['类型', '预设电流(A)', '基准Vout(V)', '跌落Vout(V)', '保护生效', '恢复时间(s)', '截图', '时间'])
    rows = []
    for r in records:
        row = [r.get('n', ''), r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', '')]
        if has_pdv: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([
            r.get('type', ''), r.get('pre_current', ''),
            r.get('v_base') if r.get('v_base') is not None else '',
            r.get('v_drop') if r.get('v_drop') is not None else '',
            '是' if r.get('protected') else '否',
            r.get('recovery_time') if r.get('recovery_time') is not None else 'N/A',
            r.get('screenshot') or '', r.get('timestamp', ''),
        ])
        rows.append(row)
    return _export_csv_common(headers, rows, '短路保护测试_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))


@bp.route('/api/export/primary_vds', methods=['GET', 'POST'])
def api_export_primary_vds():
    return _export_vds('primary')


@bp.route('/api/export/secondary_vds', methods=['GET', 'POST'])
def api_export_secondary_vds():
    return _export_vds('secondary')


def _export_vds(kind):
    lock = st._primary_vds_lock if kind == 'primary' else st._secondary_vds_lock
    recs = st.primary_vds_records if kind == 'primary' else st.secondary_vds_records
    label = '原边Vds' if kind == 'primary' else '副边Vds'
    with lock:
        records = list(recs)
    if not records:
        return jsonify({'ok': False, 'error': '无%s测试数据' % label}), 400
    has_pdv = any(r.get('pd_v') is not None for r in records)
    headers = ['#', '模式', 'AC_V', 'AC_F']
    if has_pdv: headers.append('PD_V')
    headers.extend(['类型', '负载电流(A)', '档位(V/div)', '触发阈值(V)', '预扫MAX(V)', 'MAX(V)', '已触发', '截图', '时间'])
    rows = []
    for r in records:
        row = [r.get('n', ''), r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', '')]
        if has_pdv: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([
            r.get('type', ''), r.get('load_current', ''),
            r.get('scale', ''), r.get('trig_level', ''),
            r.get('vmax_pre') if r.get('vmax_pre') is not None else '',
            r.get('vmax') if r.get('vmax') is not None else '',
            '是' if r.get('triggered') else '否',
            r.get('screenshot') or '', r.get('timestamp', ''),
        ])
        rows.append(row)
    return _export_csv_common(headers, rows, '%s测试_%s.csv' % (label, time.strftime('%Y%m%d_%H%M%S')))


@bp.route('/api/export/zvs', methods=['GET', 'POST'])
def api_export_zvs():
    with st._zvs_lock:
        records = list(st.zvs_records)
    if not records:
        return jsonify({'ok': False, 'error': '无ZVS波形测试数据'}), 400
    has_pdv = any(r.get('pd_v') is not None for r in records)
    headers = ['#', '模式', 'AC_V', 'AC_F', '备注']
    if has_pdv: headers.append('PD_V')
    headers.extend(['类型', '负载电流(A)', 'CH1(原边Vds)MAX', 'CH2(副边整流Vds)MAX', 'CH3(副边整流Vgs)MAX', '截图', '时间'])
    rows = []
    for r in records:
        row = [r.get('n', ''), r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', ''), r.get('note', '')]
        if has_pdv: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([
            r.get('type', ''), r.get('load_current', ''),
            r.get('ch1_vmax') if r.get('ch1_vmax') is not None else '',
            r.get('ch2_vmax') if r.get('ch2_vmax') is not None else '',
            r.get('ch3_vmax') if r.get('ch3_vmax') is not None else '',
            r.get('screenshot') or '', r.get('timestamp', ''),
        ])
        rows.append(row)
    return _export_csv_common(headers, rows, 'ZVS波形测试_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))


@bp.route('/api/export/cs', methods=['GET', 'POST'])
def api_export_cs():
    with st._cs_lock:
        records = list(st.cs_records)
    if not records:
        return jsonify({'ok': False, 'error': '无CS波形测试数据'}), 400
    has_pdv = any(r.get('pd_v') is not None for r in records)
    headers = ['#', '模式', 'AC_V', 'AC_F']
    if has_pdv: headers.append('PD_V')
    headers.extend(['类型', '负载电流(A)', '档位(V/div)', 'MAX(V)', '截图', '时间'])
    rows = []
    for r in records:
        row = [r.get('n', ''), r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', '')]
        if has_pdv: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([
            r.get('type', ''), r.get('load_current', ''),
            r.get('scale', ''),
            r.get('vmax') if r.get('vmax') is not None else '',
            r.get('screenshot') or '', r.get('timestamp', ''),
        ])
        rows.append(row)
    return _export_csv_common(headers, rows, 'CS波形测试_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))


# ==================== AI 波形分析会话 (修复166) ====================
@bp.route('/api/waveform/records', methods=['GET'])
def api_waveform_records():
    """获取 AI 波形分析会话记录"""
    with st._waveform_lock:
        return jsonify({'records': list(st.waveform_records), 'count': len(st.waveform_records)})


@bp.route('/api/waveform/clear', methods=['POST'])
def api_waveform_clear():
    return _clear_records('waveform')


@bp.route('/api/export/waveform', methods=['GET', 'POST'])
def api_export_waveform():
    """导出 AI 波形分析会话记录 CSV (测量数据为 JSON 文本列)"""
    with st._waveform_lock:
        records = list(st.waveform_records)
    if not records:
        return jsonify({'ok': False, 'error': '无AI波形分析数据'}), 400
    headers = ['#', '标签', '类型', '测量数据', '截图', '时间']
    rows = []
    for r in records:
        rows.append([
            r.get('n', ''), r.get('label', ''), r.get('kind', ''),
            r.get('measurements', ''), r.get('screenshot') or '', r.get('timestamp', ''),
        ])
    return _export_csv_common(headers, rows, 'AI波形分析_%s.csv' % time.strftime('%Y%m%d_%H%M%S'))
