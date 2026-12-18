# -*- coding: utf-8 -*-
"""
导出 Blueprint
包含: CSV 导出(保存到桌面)、CSV 下载(浏览器下载)、JSON 导出。
CSV 表头/数据行/统计摘要统一复用 app_state.build_efficiency_csv, 消除重复逻辑。
"""
import os, time, json, csv, io, re
from urllib.parse import quote as _url_quote
from flask import Blueprint, request, jsonify, Response, send_file

from src.services.runtime import state as st, get_services
from src.domain.test_types import BY_ID, normalize_test_type
from src.report.xlsx_report import _save_xlsx
from src.utils.logger import log as _log
from src.utils.record_time import xlsx_test_stamp

bp = Blueprint('export', __name__)

_XLSX_MIMETYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
_XLSX_LABELS = {'ripple': '纹波', 'brown': 'Brown-in-out测试', 'ocp': '过流测试', 'aging': '老化测试'}


def _xlsx_names(snapshot, kind=None, archive=None):
    name = _XLSX_LABELS.get(kind, BY_ID[kind].label) if kind is not None else '全部测试数据'
    stamp = xlsx_test_stamp((row for rows in snapshot.values() for row in rows), archive)
    return '%s_%s.xlsx' % (name, stamp), '%s_%s.xlsx' % (kind or 'all_tests', stamp)


def _xlsx_response(output, filename, fallback):
    disposition = "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (fallback, _url_quote(filename, safe=''))
    return Response(output, mimetype=_XLSX_MIMETYPE, direct_passthrough=True,
                    headers={'Content-Disposition': disposition, 'Cache-Control': 'no-store'})


def _xlsx_archive(kind, filename):
    if kind is None or not re.fullmatch(r'[A-Za-z0-9_-]+\.json', filename):
        raise ValueError('请选择有效的历史备份')
    with st._test_lock:
        if st.test_running:
            return None, (jsonify({'ok': False, 'error': '测试进行中，不能导出历史备份'}), 409)
    archive = st._archive_read(kind, filename)
    if not isinstance(archive, dict):
        return None, (jsonify({'ok': False, 'error': '备份不存在或无法读取'}), 404)
    stored_kind = archive.get('test_type')
    if stored_kind is not None and normalize_test_type(stored_kind) != kind:
        raise ValueError('备份测试类型与所选测试不一致')
    rows = archive.get('records')
    if not isinstance(rows, list) or len(rows) > BY_ID[kind].max_records or any(not isinstance(row, dict) for row in rows):
        raise ValueError('历史备份记录格式或数量无效')
    if not rows:
        raise ValueError('所选历史备份没有记录可导出')
    return archive, None


def _build_csv_string(headers, rows, summary_rows):
    """构建 CSV 字符串"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows + summary_rows:
        writer.writerow(row)
    csv_content = output.getvalue()
    output.close()
    return csv_content


def _download_response(content, filename, ascii_fallback, mimetype):
    """构建浏览器下载 Response (RFC 5987 中文文件名)"""
    encoded_filename = _url_quote(filename)
    disposition = "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_fallback, encoded_filename)
    return Response(content, mimetype=mimetype, headers={'Content-Disposition': disposition})


@bp.route('/api/export', methods=['POST'])
def api_export():
    """导出 CSV 到桌面指定路径 (服务器模式: 返回浏览器下载)"""
    data = request.get_json(silent=True) or {}

    with st._records_lock:
        records_snapshot = list(st.test_records)
    if not records_snapshot:
        return jsonify({'ok': False, 'error': '无数据可导出'}), 400

    headers, rows, summary_rows = st.build_efficiency_csv(records_snapshot)

    if st.headless_server_mode:
        filename = data.get('filename', '') or '效率测试数据_%s.csv' % time.strftime('%Y%m%d_%H%M%S')
        if not filename.endswith('.csv'):
            filename += '.csv'
        st._log_access('EXPORT_CSV', filename)
        return _download_response('\ufeff' + _build_csv_string(headers, rows, summary_rows),
                                   filename, 'efficiency_data_%s.csv' % time.strftime('%Y%m%d_%H%M%S'), 'text/csv')

    # 桌面模式: 写文件到桌面
    path = data.get('path', '')
    if not path:
        safe_name = data.get('filename', '') or '效率测试数据_%s.csv' % time.strftime('%Y%m%d_%H%M%S')
        # 安全检查: 先去掉路径分隔符, 再检查 ..
        safe_name = safe_name.replace('/', '').replace('\\', '')
        if '..' in safe_name:
            return jsonify({'ok': False, 'error': '非法的文件名'}), 400
        path = os.path.join(os.path.expanduser('~'), 'Desktop', safe_name)
    # 防止路径注入: 规范化并验证路径
    path = os.path.normpath(path)
    if '..' in path:
        return jsonify({'ok': False, 'error': '非法的文件路径'}), 400
    desktop = os.path.normpath(os.path.join(os.path.expanduser('~'), 'Desktop'))
    if not path.startswith(desktop + os.sep) and path != desktop:
        return jsonify({'ok': False, 'error': '只能导出到桌面目录'}), 400
    # M5: 拒绝纯目录路径, 避免把桌面目录变成 Desktop.csv
    if not path.endswith('.csv'):
        if os.path.isdir(path):
            return jsonify({'ok': False, 'error': '请提供文件名而非目录'}), 400
        path += '.csv'

    try:
        st.engine.export_csv(path, headers, rows + summary_rows)
        st._log_access('EXPORT_CSV', path)
        return jsonify({'ok': True, 'path': path})
    except Exception as e:
        _log("API error in bp_export: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/export/csv_dialog', methods=['POST'])
def api_export_csv_dialog():
    """弹出原生保存对话框, 用户选择保存位置后导出 CSV。

    跨线程: Flask 在后台线程, QFileDialog 在主线程执行 (通过 dialog_helper 信号)。
    返回:
        {ok: true, path: '...'}      成功
        {ok: false, cancelled: true} 用户取消
        {ok: false, error: '...'}    失败 (无数据等)
    """
    with st._records_lock:
        records_snapshot = list(st.test_records)
    if not records_snapshot:
        return jsonify({'ok': False, 'error': '无数据可导出'}), 400

    headers, rows, summary_rows = st.build_efficiency_csv(records_snapshot)

    if st.headless_server_mode:
        filename = '效率测试数据_%s.csv' % time.strftime('%Y%m%d_%H%M%S')
        st._log_access('EXPORT_CSV_DIALOG', filename)
        return _download_response('\ufeff' + _build_csv_string(headers, rows, summary_rows),
                                   filename, 'efficiency_data_%s.csv' % time.strftime('%Y%m%d_%H%M%S'), 'text/csv')

    from src.desktop.dialogs import ask_save_filename
    default_name = '效率测试数据_%s.csv' % time.strftime('%Y%m%d_%H%M%S')
    path = ask_save_filename(
        default_name=default_name,
        default_dir=os.path.join(os.path.expanduser('~'), 'Desktop'),
        default_filter='CSV 文件 (*.csv);;所有文件 (*)',
    )
    if not path:
        return jsonify({'ok': False, 'cancelled': True})
    if not path.lower().endswith('.csv'):
        path += '.csv'

    try:
        st.engine.export_csv(path, headers, rows + summary_rows)
        st._log_access('EXPORT_CSV_DIALOG', path)
        return jsonify({'ok': True, 'path': path})
    except Exception as e:
        _log("API error in bp_export: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/export_csv_download', methods=['GET'])
def api_export_csv_download():
    """导出 CSV 为文件下载(浏览器弹出保存对话框)"""
    with st._records_lock:
        records_snapshot = list(st.test_records)
    if not records_snapshot:
        return jsonify({'ok': False, 'error': '无数据可导出'}), 400

    headers, rows, summary_rows = st.build_efficiency_csv(records_snapshot)

    filename = '效率测试数据_%s.csv' % time.strftime('%Y%m%d_%H%M%S')
    st._log_access('EXPORT_CSV_DOWNLOAD', filename)
    return _download_response('\ufeff' + _build_csv_string(headers, rows, summary_rows),
                              filename, 'efficiency_data_%s.csv' % time.strftime('%Y%m%d_%H%M%S'), 'text/csv')


@bp.route('/api/export/report', methods=['GET'])
def export_report():
    """导出效率测试 HTML 报告（自包含, 内嵌 Chart.js 图表 + 统计摘要 + 数据表）"""
    with st._records_lock:
        records_snapshot = list(st.test_records)
    if not records_snapshot:
        return jsonify({'ok': False, 'error': '无数据可导出'}), 400

    from src.report.report_generator import ReportGenerator
    try:
        gen = ReportGenerator()
        html_content, filename = gen.generate_efficiency_report(records_snapshot)
    except Exception as e:
        return jsonify({'ok': False, 'error': _report_error(e, 'export_report')}), 500

    st._log_access('EXPORT_REPORT', filename)
    ascii_fallback = 'efficiency_report_%s.html' % time.strftime('%Y%m%d_%H%M%S')
    return _download_response(html_content, filename, ascii_fallback, 'text/html')


@bp.route('/api/export/efficiency_judge', methods=['GET'])
def export_efficiency_judge():
    """Retire inference-based compliance claims over ordinary efficiency data."""
    return jsonify({'ok': False, 'code': 'energy_efficiency_moved',
                    'error': '能效判定已迁移至独立的七级能效测试；普通效率记录不作标准符合性判定。',
                    'page': '/energy-efficiency',
                    'assessment_path': '/api/energy_efficiency/assessment',
                    'export_path': '/api/export/xlsx?test_type=energy_efficiency'}), 410


@bp.route('/api/export/efficiency_judge_table', methods=['GET'])
def export_efficiency_judge_table():
    return export_efficiency_judge()


def _collect_all_records():
    return get_services().reports.report_records()


@bp.route('/api/export/full_report/precheck', methods=['GET'])
def export_full_report_precheck():
    """报告生成前预检: 返回各类型记录条数, 供前端判断是否有数据可生成。

    只读操作(仅复制记录列表), 不触碰仪器、不生成文档。
    前端大报告改用浏览器原生下载后无法读取错误响应体, 故需此端点前置判断。
    """
    all_records = _collect_all_records()
    counts = {k: len(v or []) for k, v in all_records.items()}
    return jsonify({'ok': True, 'has_data': any(counts.values()), 'counts': counts})


def _report_error(exc, where):
    """报告生成失败的面向用户错误文案。

    完整堆栈写日志; 返回前端的信息带上异常类型与摘要, 使用户能自助定位
    (如模板缺失/权限不足/依赖未装), 同时去掉绝对路径并限长避免泄露内部结构。
    """
    import traceback
    _log('API error in %s: %s\n%s' % (where, exc, traceback.format_exc()))
    detail = str(exc) or exc.__class__.__name__
    # 去掉盘符开头的绝对路径前缀, 只保留文件名
    detail = re.sub(r'[A-Za-z]:[\\/][^\s]*[\\/]', '', detail)
    detail = detail.replace('\n', ' ').strip()[:200]
    return '报告生成失败: %s (%s)' % (detail, exc.__class__.__name__)


@bp.route('/api/export/full_report', methods=['GET'])
def export_full_report():
    """Retired generation route; existing DOCX files and templates are preserved."""
    return jsonify({'ok': False, 'code': 'report_docx_retired',
                    'error': '整机 DOCX 报告已停用，请点击“整机报告”生成 HTML 和测试数据 XLSX'}), 410


def _request_test_types(data=None):
    """Repeated query parameters and JSON lists share an explicit selection contract."""
    if data is not None and 'test_types' in data:
        from src.services.reports import selected_test_types
        return selected_test_types(data['test_types'])
    if 'test_types' in request.args:
        from src.services.reports import selected_test_types
        values = request.args.getlist('test_types')
        return selected_test_types([kind for value in values for kind in value.split(',') if kind])
    return None


@bp.route('/api/export/report_bundle', methods=['POST'])
def export_report_bundle():
    """Generate the report and its supporting XLSX from the same fixed snapshot."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'ok': False, 'error': '请提供报告参数对象'}), 400
    try:
        result = get_services().reports.generate_report_bundle(
            test_types=_request_test_types(data), analysis=data.get('analysis'),
            snapshot_id=data.get('snapshot_id'), title=data.get('title'))
        return jsonify(result)
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    except Exception as exc:
        return jsonify({'ok': False, 'error': _report_error(exc, 'report_bundle')}), 500


@bp.route('/api/export/report_artifact/<snapshot_id>/<artifact_id>/<format>', methods=['GET'])
def export_report_artifact(snapshot_id, artifact_id, format):
    try:
        path, filename = get_services().reports.report_artifact(snapshot_id, artifact_id, format)
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 404
    response = send_file(path, as_attachment=True, download_name=filename,
                         mimetype='text/html' if format == 'html' else _XLSX_MIMETYPE)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@bp.route('/api/export/full_report_html', methods=['GET'])
def export_full_report_html():
    """一键生成整机测试报告 HTML (自包含/网页内可编辑/可导出可打印PDF)。

    数据源与 DOCX 版一致 (_collect_all_records: 单项态测试记录)。
    ?inline=1 时直接在浏览器内嵌预览 (不触发下载)。
    """
    all_records = _collect_all_records()
    if not any(all_records.get(k) for k in all_records):
        return jsonify({'ok': False, 'error': '无数据可生成报告'}), 400

    from src.report.report_generator import ReportGenerator
    try:
        gen = ReportGenerator()
        html_content, filename = gen.generate_full_report(all_records)
    except Exception as e:
        return jsonify({'ok': False, 'error': _report_error(e, 'export_full_report_html')}), 500

    st._log_access('EXPORT_FULL_REPORT_HTML', filename)
    if request.args.get('inline') == '1':
        return Response(html_content, mimetype='text/html')
    ascii_fallback = 'full_test_report_%s.html' % time.strftime('%Y%m%d_%H%M%S')
    return _download_response(html_content, filename, ascii_fallback, 'text/html')


@bp.route('/api/export/xlsx', methods=['GET', 'POST'])
def api_export_xlsx():
    """Download one legacy type or an explicit selection of test projects."""
    try:
        data = request.get_json(silent=True) if request.method == 'POST' else None
        if data is not None and not isinstance(data, dict):
            raise ValueError('导出参数必须为对象')
        kinds = _request_test_types(data)
        kind = request.args.get('test_type')
        if kinds is not None and kind is not None:
            raise ValueError('请使用 test_type 或 test_types 中的一种选择方式')
        if kind is not None:
            kind = normalize_test_type('efficiency' if kind == 'eff' else kind)
        backup = request.args.get('backup')
        if backup is not None and (kinds is not None or kind is None):
            raise ValueError('历史备份导出只支持一个测试项目')
        services = get_services()
        archive = None
        if backup is not None:
            archive, error = _xlsx_archive(kind, backup)
            if error:
                return error
            snapshot = {kind: archive['records']}
        elif kind is not None:
            snapshot = {kind: services.records.snapshot(kind)}
        else:
            snapshot = services.records.snapshot_all()
        wb, image_map = services.reports.workbook(kind, test_types=kinds, snapshot=snapshot)
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    output = io.BytesIO()
    _save_xlsx(wb, image_map, output)

    name_kind = kind or (kinds[0] if kinds is not None and len(kinds) == 1 else None)
    named_rows = {selected: snapshot.get(selected, []) for selected in kinds} if kinds is not None else snapshot
    filename, fallback = _xlsx_names(named_rows, name_kind, archive)
    st._log_access('EXPORT_XLSX_DL', filename)
    return _xlsx_response(output, filename, fallback)


@bp.route('/api/export/xlsx_dialog', methods=['POST'])
def api_export_xlsx_dialog():
    """弹出原生保存对话框, 用户选择保存位置后导出 XLSX。
    返回: {ok: true, path: '...'} / {ok: false, cancelled: true} / {ok: false, error: '...'}
    """
    services = get_services()
    snapshot = services.records.snapshot_all()
    filename, fallback = _xlsx_names(snapshot)
    if st.headless_server_mode:
        wb, image_map = services.reports.workbook(snapshot=snapshot)
        output = io.BytesIO()
        _save_xlsx(wb, image_map, output)
        st._log_access('EXPORT_XLSX', filename)
        return _xlsx_response(output, filename, fallback)

    from src.desktop.dialogs import ask_save_filename
    path = ask_save_filename(
        default_name=filename,
        default_dir=os.path.join(os.path.expanduser('~'), 'Desktop'),
        default_filter='Excel 工作簿 (*.xlsx);;所有文件 (*)',
    )
    if not path:
        return jsonify({'ok': False, 'cancelled': True})
    if not path.lower().endswith('.xlsx'):
        path += '.xlsx'

    wb, image_map = services.reports.workbook(snapshot=snapshot)
    try:
        _save_xlsx(wb, image_map, path)
        st._log_access('EXPORT_XLSX', path)
        return jsonify({'ok': True, 'path': path})
    except Exception as e:
        _log("API error in bp_export: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


@bp.route('/api/export/<test_type>', methods=['GET', 'POST'])
def export_single_type(test_type):
    """导出单个测试类型的XLSX（含截图）。

    支持 GET: 移动端浏览器无法在异步 fetch 后可靠触发编程式下载,
    需用户手势内同步导航到 GET 端点 (Content-Disposition: attachment) 走原生下载。
    """
    try:
        normalized = normalize_test_type('efficiency' if test_type == 'eff' else test_type)
        services = get_services()
        snapshot = {normalized: services.records.snapshot(normalized)}
        wb, image_map = services.reports.workbook(normalized, snapshot=snapshot)
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    output = io.BytesIO()
    _save_xlsx(wb, image_map, output)

    filename, fallback = _xlsx_names(snapshot, normalized)
    st._log_access('EXPORT_XLSX_SINGLE', filename)
    return _xlsx_response(output, filename, fallback)








@bp.route('/api/export/json', methods=['POST'])
def api_export_json():
    """导出记录为 JSON 文件(含统计摘要)"""
    data = request.get_json(silent=True) or {}
    filename = data.get('filename', '') or '效率测试数据_%s.json' % time.strftime('%Y%m%d_%H%M%S')
    filename = filename.replace('/', '').replace('\\', '')
    if '..' in filename:
        return jsonify({'ok': False, 'error': '非法的文件名'}), 400
    if not filename.endswith('.json'):
        filename += '.json'
    path = os.path.join(os.path.expanduser('~'), 'Desktop', filename)
    path = os.path.normpath(path)
    if '..' in path:
        return jsonify({'ok': False, 'error': '非法的文件路径'}), 400
    with st._records_lock:
        records_snapshot = list(st.test_records)
    effs = [r.get('eff') for r in records_snapshot if r.get('eff') is not None]
    summary = {'count': len(records_snapshot)}
    if effs:
        summary['eff_min'] = round(min(effs), 2)
        summary['eff_max'] = round(max(effs), 2)
        summary['eff_avg'] = round(sum(effs) / len(effs), 2)
        sorted_effs = sorted(effs)
        mid = len(sorted_effs) // 2
        summary['eff_median'] = round(sorted_effs[mid] if len(sorted_effs) % 2 else (sorted_effs[mid - 1] + sorted_effs[mid]) / 2, 2)
    export_data = {
        'version': '3.0',
        'export_time': time.strftime('%Y-%m-%d %H:%M:%S'),
        'summary': summary,
        'records': records_snapshot,
    }
    if st.headless_server_mode:
        filename = '效率测试数据_%s.json' % time.strftime('%Y%m%d_%H%M%S')
        st._log_access('EXPORT_JSON', filename)
        return _download_response(json.dumps(export_data, ensure_ascii=False, indent=2),
                                   filename, 'efficiency_data_%s.json' % time.strftime('%Y%m%d_%H%M%S'),
                                   'application/json')

    # 桌面模式: 写文件到桌面
    try:
        tmp_path = path + '.tmp'
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
        st._log_access('EXPORT_JSON', path)
        return jsonify({'ok': True, 'path': path})
    except Exception as e:
        _log("API error in bp_export: %s" % e)
        return jsonify({'ok': False, 'error': '操作失败，请查看服务器日志'}), 500


def _build_xlsx(test_type=None):
    return get_services().reports.workbook(test_type)


