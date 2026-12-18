"""Reports use detached records; AI annotations never replace measurements."""
import copy
import json
import math
import os
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone

from src.core import efficiency_judge as efficiency_judge
from src.domain.test_types import TEST_TYPES, normalize_test_type
from src.report.harmonics import HARMONICS_DETAIL_TITLE
from src.runtime_paths import data_path

_SHEETS = {item.id: item.label for item in TEST_TYPES if item.id != 'waveform'}
_SHEETS['aging'] = '老化温度曲线'
_BUNDLE_LOCK = threading.RLock()


def selected_test_types(kinds):
    """Explicit selections are nonempty; retained single-type exports are compatible."""
    if not isinstance(kinds, (list, tuple)) or not kinds:
        raise ValueError('请至少选择一个测试项目')
    normalized = {normalize_test_type(kind) for kind in kinds}
    if 'waveform' in normalized:
        raise ValueError('波形分析请使用波形归档导出')
    return [item.id for item in TEST_TYPES if item.id in normalized]


def _text(value, field, maximum=8000):
    if not isinstance(value, str) or len(value) > maximum:
        raise ValueError('%s 必须是长度不超过 %d 的文本' % (field, maximum))
    return value


def _finite_records(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _finite_records(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite_records(item) for item in value]
    return value


def _record_facts(records):
    """Counts and record flags are measured facts, never model-authored totals.

    Validity buckets are disjoint. An explicit failure or unconfirmed OCP
    excludes a row even when a legacy producer also marked it valid. Efficiency
    uses its existing finite-value contract plus an explicit convergence flag
    when the producer omits ``valid``. Otherwise missing validity remains
    unknown; these counts are not compliance verdicts.
    """
    from src.domain.efficiency_results import valid_efficiency

    def quality(kind, row):
        if (row.get('valid') is False or row.get('measurement_status') == 'failed'
                or kind == 'ocp' and row.get('confirmed') is False):
            return 'invalid'
        if kind in ('efficiency', 'energy_efficiency'):
            if not valid_efficiency(row):
                return 'invalid' if row.get('valid') is True or row.get('eff') is not None else 'unknown'
            if row.get('valid') is True or row.get('converged') is True:
                return 'valid'
            return 'unknown'
        return 'valid' if row.get('valid') is True else 'unknown'

    per_type = {}
    for kind, rows in records.items():
        statuses = [quality(kind, row) for row in rows]
        invalid, valid = statuses.count('invalid'), statuses.count('valid')
        per_type[kind] = {'records': len(rows), 'valid': valid, 'invalid': invalid,
                          'validity_unknown': len(rows) - valid - invalid,
                          'unconfirmed': sum(row.get('confirmed') is False for row in rows),
                          'with_failure_reason': sum(bool(row.get('error_reason') or row.get('failure_reason')
                                                          or row.get('valid') is False and row.get('quality_reason'))
                                                     for row in rows)}
    populated = [kind for kind, rows in records.items() if rows]
    empty = [kind for kind, rows in records.items() if not rows]
    return {'record_count': sum(item['records'] for item in per_type.values()),
            'selected_type_count': len(records), 'populated_type_count': len(populated),
            'empty_type_count': len(empty), 'populated_types': populated, 'empty_types': empty,
            'valid_record_count': sum(item['valid'] for item in per_type.values()),
            'invalid_record_count': sum(item['invalid'] for item in per_type.values()),
            'validity_unknown_count': sum(item['validity_unknown'] for item in per_type.values()),
            'per_type': per_type}


def _fact_summary(facts):
    return ('冻结记录 %d 条；所选 %d 个测试类型中，%d 个有记录、%d 个无记录。'
            '记录有效性：明确有效 %d 条、无效或未确认 %d 条、未标注 %d 条。'
            % (facts['record_count'], facts['selected_type_count'], facts['populated_type_count'],
               facts['empty_type_count'], facts['valid_record_count'], facts['invalid_record_count'],
               facts['validity_unknown_count']))


def _validate_summary_facts(summary, facts):
    """Reject explicit snapshot-wide count claims, not local measurements.

    Free text cannot be fully fact-checked. These narrow phrases catch global
    arithmetic contradictions while leaving observations, units, record IDs,
    per-test counts and recommendations intact. Structured facts remain the
    authoritative totals even when no recognized claim appears in the text.
    """
    rules = (
        ('record_count', r'(?:本次|本轮|该|此|当前)?(?:报告|快照)(?:中)?(?:记录)?\s*'
         r'(?:共|合计|总计|总共|共有|包含|共计)\s*(\d+)\s*条'),
        ('record_count', r'(?:本次|本轮)\s*(?:共|合计|总计|总共|共有|共计)\s*(\d+)\s*条'),
        ('valid_record_count', r'(?:^|[。；\n])\s*(?:(?:本次|本轮|该|当前)(?:报告|快照)(?:的)?|全快照|所有)?\s*'
         r'有效(?:测量|记录)(?:合计|共计|总计|总共|共有|共)\s*(\d+)\s*条'),
        ('selected_type_count', r'(?:所选|已选|选中)\s*(\d+)\s*(?:个|项)\s*测试(?:类型|项目)'),
        ('populated_type_count', r'覆盖\s*所选\s*\d+\s*(?:个|项)\s*测试类型中的\s*(\d+)\s*(?:个|项)'),
        ('populated_type_count', r'(?:本次|本轮|该|当前)(?:报告|快照)(?:有数据|有记录|覆盖)\s*'
         r'(\d+)\s*(?:个|项)\s*(?:测试)?(?:类型|项目)'),
        ('empty_type_count', r'(?:^|[。；\n])\s*(?:无记录|未测试)的测试(?:类型|项目)\s*'
         r'(?:合计|共计|总计|总共|共有|共|为)\s*(\d+)\s*(?:个|项)'),
    )
    for field, pattern in rules:
        for match in re.finditer(pattern, summary):
            if int(match.group(1)) != facts[field]:
                raise ValueError('分析摘要的全局统计与冻结记录不一致：%s 应为 %d。%s'
                                 % (field, facts[field], _fact_summary(facts)))
    # An explicit enumerated list may be a subset. Compare its own item count,
    # rather than treating every local "共 N 项" as the selected type total.
    pattern = r'([A-Za-z\u4e00-\u9fff]+(?:\s*、\s*[A-Za-z\u4e00-\u9fff]+)+)\s*共\s*(\d+)\s*项(?:无任何记录|无记录|未测试)'
    for match in re.finditer(pattern, summary):
        if int(match.group(2)) != len(match.group(1).split('、')):
            raise ValueError('分析摘要的无记录项目列表与计数不一致。%s' % _fact_summary(facts))
    if (facts['invalid_record_count'] or facts['validity_unknown_count']) and re.search(
            r'(?:^|[。；\n])\s*(?:所有|全部|本次快照|本轮报告|本报告)(?:的)?(?:记录|测量|结果)\s*'
            r'(?:均|全部|都)?\s*(?:有效|通过)', summary):
        raise ValueError('分析摘要不能把无效、未确认或未标注记录统称有效或通过。%s' % _fact_summary(facts))


def _record_summaries(records):
    """A bounded model context aggregates every row, rather than treating a preview as complete."""
    from src.domain.efficiency_results import efficiency_number, efficiency_summary
    from src.report.supplements import thermal_summary
    metrics = {'ripple': ('vpp', 'vout'), 'dynamic': ('vpp', 'vmax', 'vmin'),
               'short_power': ('pin_avg_w', 'integration_s'),
               'harmonics': ('input_rms_a', 'pin_w', 'thdi_pct', 'pf'),
               'brown': ('brown_in_v', 'brown_out_v', 'bus_voltage_v', 'capacitance_uf', 'load_ratio'),
               'ocp': ('ocp_current', 'ocp_voltage'), 'cpscan': ('power', 'vout'),
               'vds_primary': ('vmax',), 'vds_secondary': ('vmax',),
               'zvs': ('ch1_vmax', 'ch2_vmax', 'ch3_vmax'), 'cs': ('vmax',)}
    result = {}
    for kind, rows in records.items():
        summary = {'total': len(rows),
                   'explicit_valid': sum(row.get('valid') is True for row in rows),
                   'explicit_invalid': sum(row.get('valid') is False for row in rows),
                   'validity_unmarked': sum(row.get('valid') is not True and row.get('valid') is not False
                                            for row in rows),
                   'with_failure_reason': sum(bool(row.get('error_reason') or row.get('failure_reason')
                                                   or row.get('valid') is False and row.get('quality_reason'))
                                              for row in rows)}
        if kind in ('efficiency', 'energy_efficiency'):
            summary['efficiency'] = efficiency_summary(rows)
            if kind == 'energy_efficiency':
                from src.services.energy_efficiency import assess_saved_records
                summary['assessment'] = assess_saved_records(rows)
        elif kind == 'aging':
            summary['temperature_channels'] = thermal_summary(rows)
        else:
            summary['measurements'] = {}
            for field in metrics.get(kind, ()):
                values = [efficiency_number(row.get(field)) for row in rows
                          if row.get('valid') is not False and row.get('measurement_status') != 'failed']
                valid = [value for value in values if value is not None]
                if valid:
                    summary['measurements'][field] = {'min': min(valid), 'max': max(valid),
                                                       'mean': sum(valid) / len(valid),
                                                       'samples': len(valid)}
        result[kind] = summary
    return result


def validated_analysis(analysis, records):
    """Only plain text with actual selected record references is accepted."""
    if analysis is None:
        return None
    if not isinstance(analysis, dict):
        raise ValueError('报告分析必须为结构化对象')
    if set(analysis) - {'summary', 'findings', 'recommendations'}:
        raise ValueError('报告分析包含不支持的字段')
    result = {'summary': _text(analysis.get('summary', ''), '分析摘要'),
              'findings': [], 'recommendations': []}
    _validate_summary_facts(result['summary'], _record_facts(records))
    findings = analysis.get('findings', [])
    recommendations = analysis.get('recommendations', [])
    if not isinstance(findings, list) or len(findings) > 100:
        raise ValueError('分析发现必须为最多 100 条的列表')
    if not isinstance(recommendations, list) or len(recommendations) > 100:
        raise ValueError('分析建议必须为最多 100 条的列表')
    for finding in findings:
        if not isinstance(finding, dict):
            raise ValueError('分析发现必须为对象')
        if set(finding) - {'test_type', 'record_numbers', 'text'}:
            raise ValueError('分析发现包含不支持的字段')
        kind = normalize_test_type(finding.get('test_type'))
        if kind not in records:
            raise ValueError('分析引用了未选择的测试项目: %s' % kind)
        numbers = finding.get('record_numbers', [])
        if not isinstance(numbers, list) or not numbers or len(numbers) > 1000:
            raise ValueError('分析发现必须引用真实记录编号')
        available = [row.get('n') for row in records[kind]]
        if any(not isinstance(number, (int, float, str)) or isinstance(number, bool)
               or isinstance(number, float) and not math.isfinite(number) or number not in available
               for number in numbers):
            raise ValueError('分析引用了不存在的记录编号: %s' % kind)
        result['findings'].append({'test_type': kind,
                                  'record_numbers': copy.deepcopy(numbers),
                                  'text': _text(finding.get('text'), '发现内容')})
    result['recommendations'] = [_text(value, '分析建议') for value in recommendations]
    return result


class ReportService:
    def __init__(self, records):
        self.records = records

    def workbook(self, kind=None, test_types=None, snapshot=None):
        from src.report.xlsx_report import build_xlsx
        from src.report.energy_efficiency import ENERGY_SHEETS, append_energy_worksheets
        from src.services.energy_efficiency import assess_saved_records

        def add_energy(workbook, rows):
            append_energy_worksheets(workbook, rows, assess_saved_records(rows))

        if test_types is not None:
            kinds = selected_test_types(test_types)
            rows = snapshot if snapshot is not None else self.records.snapshot_all()
            selected = {name: copy.deepcopy(rows.get(name, [])) for name in kinds}
            if not any(selected.values()):
                raise ValueError('所选测试项目没有记录可导出')
            wb, images = build_xlsx(selected)
            keep = {_SHEETS[name] for name in kinds} | {'截图附件'}
            if 'brown' in kinds:
                keep.add('欠压扫描明细')
            if 'harmonics' in kinds:
                keep.add(HARMONICS_DETAIL_TITLE)
            if 'energy_efficiency' in kinds:
                add_energy(wb, selected['energy_efficiency'])
                keep.update(ENERGY_SHEETS)
            if 'efficiency' in kinds:
                keep.add('_chart_data')
            for sheet in list(wb.worksheets):
                if sheet.title not in keep:
                    wb.remove(sheet)
            return wb, {name: paths for name, paths in images.items() if name in keep}
        if kind is not None:
            kind = normalize_test_type('efficiency' if kind == 'eff' else kind)
            if kind == 'waveform':
                raise ValueError('波形分析请使用波形归档导出')
        rows = snapshot if snapshot is not None else self.records.snapshot_all()
        if kind == 'energy_efficiency':
            from openpyxl import Workbook
            wb = Workbook()
            wb.remove(wb.active)
            add_energy(wb, rows.get(kind, []))
            return wb, {}
        wb, images = build_xlsx(rows, kind)
        if kind is None and rows.get('energy_efficiency'):
            add_energy(wb, rows['energy_efficiency'])
        return wb, images

    def report_records(self):
        """Adapt canonical identities to the retained report template slots."""
        rows = self.records.snapshot_all()
        rows['primary_vds'] = rows.pop('vds_primary', [])
        rows['secondary_vds'] = rows.pop('vds_secondary', [])
        return rows

    def _bundle_directory(self, snapshot_id):
        if not isinstance(snapshot_id, str) or not re.fullmatch(r'[0-9a-f]{32}', snapshot_id):
            raise ValueError('无效的报告快照编号')
        return data_path('outputs', 'reports', 'bundles', snapshot_id)

    def _load_snapshot(self, snapshot_id):
        path = os.path.join(self._bundle_directory(snapshot_id), 'records.json')
        try:
            with open(path, encoding='utf-8') as handle:
                return json.load(handle)
        except FileNotFoundError as exc:
            raise ValueError('报告快照不存在，请重新选择测试项目生成') from exc

    def prepare_report_snapshot(self, test_types):
        kinds = selected_test_types(test_types)
        source = self.records.snapshot_all()
        rows = {kind: _finite_records(copy.deepcopy(source.get(kind, []))) for kind in kinds}
        if not any(rows.values()):
            raise ValueError('所选测试项目没有记录可生成整机报告')
        snapshot_id = uuid.uuid4().hex
        snapshot = {'snapshot_id': snapshot_id, 'test_types': kinds,
                    'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
                    'records': rows}
        directory = self._bundle_directory(snapshot_id)
        os.makedirs(directory, exist_ok=False)
        with open(os.path.join(directory, 'records.json'), 'w', encoding='utf-8') as handle:
            json.dump(snapshot, handle, ensure_ascii=False, allow_nan=False)
        facts = _record_facts(rows)
        return {'snapshot_id': snapshot_id, 'test_types': kinds,
                'counts': {kind: len(value) for kind, value in rows.items()},
                'facts': facts, 'fact_summary': _fact_summary(facts),
                'summaries': _record_summaries(rows),
                'records': {kind: value[:10] for kind, value in rows.items()},
                'truncated': {kind: len(value) > 10 for kind, value in rows.items()}}

    def read_report_snapshot(self, snapshot_id, test_type, offset=0, limit=100):
        kind = normalize_test_type(test_type)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError('分页起点必须为非负整数')
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError('每页记录数必须为 1 至 500')
        snapshot = self._load_snapshot(snapshot_id)
        if kind not in snapshot['records']:
            raise ValueError('该报告快照不包含测试项目: %s' % kind)
        rows = snapshot['records'][kind]
        return {'snapshot_id': snapshot_id, 'test_type': kind, 'total': len(rows),
                'offset': offset, 'records': rows[offset:offset + limit]}

    def generate_report_bundle(self, test_types=None, analysis=None, snapshot_id=None, title=None):
        """HTML and XLSX come from one persisted snapshot, including after restart."""
        from src.report.full_report import FullReportGenerator, TEMPLATE_ID
        from src.report.xlsx_report import _save_xlsx
        if snapshot_id is None:
            snapshot_id = self.prepare_report_snapshot(test_types)['snapshot_id']
        snapshot = self._load_snapshot(snapshot_id)
        if test_types is not None and selected_test_types(test_types) != snapshot['test_types']:
            raise ValueError('所选测试项目与报告快照不一致')
        title = _text('整机测试报告' if title is None else title, '报告标题', 160).strip()
        if not title:
            raise ValueError('报告标题不能为空')
        rows = snapshot['records']
        analysis = validated_analysis(analysis, rows)
        facts = _record_facts(rows)
        artifact_created_at = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
        artifact_id = uuid.uuid4().hex
        directory = self._bundle_directory(snapshot_id)
        meta = {'snapshot_id': snapshot_id, 'generated_at': snapshot['generated_at'],
                'product': title, 'title': title, 'analysis': analysis,
                'selected_test_types': snapshot['test_types'], 'facts': facts,
                'fact_summary': _fact_summary(facts), 'artifact_created_at': artifact_created_at,
                'template_id': TEMPLATE_ID}
        html = FullReportGenerator().build(copy.deepcopy(rows), meta)
        workbook, image_map = self.workbook(test_types=snapshot['test_types'], snapshot=rows)
        # Publish both completed files under a unique revision; failed writes cannot
        # replace a previous report or expose an incomplete artifact pair.
        html_name, xlsx_name = artifact_id + '.html', artifact_id + '.xlsx'
        html_path, xlsx_path = os.path.join(directory, html_name), os.path.join(directory, xlsx_name)
        with _BUNDLE_LOCK:
            try:
                with open(html_path + '.tmp', 'w', encoding='utf-8') as handle:
                    handle.write(html)
                _save_xlsx(workbook, image_map, xlsx_path + '.tmp')
                os.replace(html_path + '.tmp', html_path)
                os.replace(xlsx_path + '.tmp', xlsx_path)
                manifest = {'artifact_id': artifact_id, 'snapshot_id': snapshot_id,
                            'title': title, 'html': html_name, 'xlsx': xlsx_name,
                            'artifact_created_at': artifact_created_at, 'template_id': TEMPLATE_ID,
                            'facts': facts, 'fact_summary': _fact_summary(facts)}
                with open(os.path.join(directory, artifact_id + '.json'), 'w', encoding='utf-8') as handle:
                    json.dump(manifest, handle, ensure_ascii=False)
            except Exception:
                for path in (html_path + '.tmp', xlsx_path + '.tmp', html_path, xlsx_path):
                    if os.path.isfile(path):
                        os.remove(path)
                raise
        url = '/api/export/report_artifact/%s/%s/' % (snapshot_id, artifact_id)
        return {'ok': True, 'snapshot_id': snapshot_id, 'artifact_id': artifact_id,
                'counts': {kind: len(value) for kind, value in rows.items()},
                'facts': facts, 'fact_summary': _fact_summary(facts),
                'artifact_created_at': artifact_created_at, 'template_id': TEMPLATE_ID,
                'html_url': url + 'html', 'xlsx_url': url + 'xlsx',
                'html_filename': title + '.html', 'xlsx_filename': '测试数据.xlsx'}

    def report_artifact(self, snapshot_id, artifact_id, format):
        if not isinstance(artifact_id, str) or not re.fullmatch(r'[0-9a-f]{32}', artifact_id):
            raise ValueError('无效的报告文件编号')
        if format not in ('html', 'xlsx'):
            raise ValueError('不支持的报告格式')
        directory = self._bundle_directory(snapshot_id)
        try:
            with open(os.path.join(directory, artifact_id + '.json'), encoding='utf-8') as handle:
                manifest = json.load(handle)
            path = os.path.join(directory, artifact_id + '.' + format)
            if not os.path.isfile(path):
                raise FileNotFoundError(path)
        except FileNotFoundError as exc:
            raise ValueError('报告文件不存在，请重新生成整机报告') from exc
        filename = (manifest['title'] + '.html') if format == 'html' else '测试数据.xlsx'
        return path, filename
