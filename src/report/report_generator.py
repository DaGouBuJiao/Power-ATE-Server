# -*- coding: utf-8 -*-
"""
报告生成器: 汇总测试数据、渲染模板

支持生成自包含 HTML 报告 (内嵌 Chart.js 图表 + 统计摘要 + 数据表格)。
"""
import os
import json
import time
import html as _html
import threading
import zipfile
from datetime import datetime
from src.utils.file_helper import export_csv
from src.runtime_paths import data_path
from src.report.efficiency_records import (has_power_quality, protocol_label, NO_LOAD_HEADERS,
                                           no_load_cells, efficiency_display_record)
from src.domain.efficiency_results import efficiency_number, valid_efficiency, is_efficiency_no_load, is_pd_cc_off_no_load

# ============================================================
# keep-last-N 报告目录整理 (修复166续72 #6)
# ============================================================
_PRUNE_LOCK = threading.Lock()
_REPORT_EXTS = ('.html', '.docx', '.xlsx', '.csv')


def prune_reports_dir(output_dir, keep=None):
    """报告目录只保留最近 keep 份 (mtime 降序), 超出的按月移入
    <父目录>/archive_zip/reports_YYYY-MM.zip。只移动不删除 (防误伤,
    原始文件随时可从 zip 解回)。返回移动数量; 单文件失败不阻塞其余。
    keep=None 时读 config.json report_keep_last (默认 20, <=0 关闭)。"""
    if keep is None:
        keep = 20
        try:
            from src.core import app_state as _st
            keep = int(_st._saved_config.get('report_keep_last', 20))
        except Exception:
            pass
    if keep <= 0 or not os.path.isdir(output_dir):
        return 0
    with _PRUNE_LOCK:
        entries = []
        for name in os.listdir(output_dir):
            p = os.path.join(output_dir, name)
            if not os.path.isfile(p) or not name.lower().endswith(_REPORT_EXTS):
                continue
            try:
                entries.append((os.path.getmtime(p), p, name))
            except OSError:
                continue
        entries.sort(key=lambda e: e[0], reverse=True)
        archive_root = os.path.join(os.path.dirname(os.path.abspath(output_dir)), 'archive_zip')
        moved = 0
        for mtime, p, name in entries[keep:]:
            month = time.strftime('%Y-%m', time.localtime(mtime))
            zpath = os.path.join(archive_root, 'reports_%s.zip' % month)
            try:
                os.makedirs(archive_root, exist_ok=True)
                # ZIP_STORED: docx/xlsx 本身已是 zip 压缩, 二次 deflate 纯烧 CPU
                with zipfile.ZipFile(zpath, 'a', zipfile.ZIP_STORED) as zf:
                    arcname = name
                    if arcname in zf.namelist():
                        stem, ext = os.path.splitext(name)
                        arcname = '%s_%d%s' % (stem, int(mtime), ext)
                    zf.write(p, arcname)
                os.remove(p)
                moved += 1
            except Exception:
                continue
        return moved

# Chart.js 路径 (v3.9.1, 199KB)
_CHART_JS_PATH = os.path.join(os.path.dirname(__file__), 'templates', 'chart.min.js')

# 与前端 CHART_COLORS 一致的配色
CHART_COLORS = ['#3B82F6', '#22C55E', '#EF4444', '#F59E0B', '#8B5CF6', '#06B6D4', '#EC4899', '#64748B']


class ReportGenerator:
    """测试报告生成器"""

    def __init__(self, output_dir='outputs/reports'):
        """
        Args:
            output_dir: 报告输出目录
        """
        self.output_dir = (data_path('outputs', 'reports', legacy=output_dir)
                           if output_dir == 'outputs/reports' else output_dir)
        os.makedirs(self.output_dir, exist_ok=True)

    def _prune(self):
        """每次落盘后触发 keep-last-N 整理; 整理失败绝不影响已完成的导出。"""
        try:
            prune_reports_dir(self.output_dir)
        except Exception:
            pass

    def _timestamp(self):
        """生成时间戳字符串 (用于文件名)"""
        return time.strftime('%Y%m%d_%H%M%S')

    def generate_csv(self, headers, data, filename=None):
        """生成 CSV 报告, 返回文件绝对路径。"""
        if not filename:
            filename = 'report_%s.csv' % self._timestamp()
        if not filename.endswith('.csv'):
            filename += '.csv'
        path = os.path.join(self.output_dir, filename)
        export_csv(path, headers, data)
        self._prune()
        return path

    def generate_summary(self, test_data):
        """生成测试摘要 dict。"""
        effs = [d.get('eff', 0) for d in (test_data or []) if 'eff' in d]
        summary = {
            'total_points': len(test_data or []),
            'avg_efficiency': sum(effs) / len(effs) if effs else 0,
            'max_efficiency': max(effs) if effs else 0,
            'min_efficiency': min(effs) if effs else 0,
        }
        if effs:
            summary['generated_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
        return summary

    def generate_html(self, test_data, summary=None, filename=None):
        """生成 HTML 报告, 返回文件绝对路径。"""
        if summary is None:
            summary = self.generate_summary(test_data)
        if not filename:
            filename = 'report_%s.html' % self._timestamp()
        if not filename.endswith('.html'):
            filename += '.html'
        path = os.path.join(self.output_dir, filename)

        rows_html = ''
        for d in test_data[:100]:
            rows_html += '<tr>'
            for k in ['pin', 'vout', 'iout', 'pout', 'eff']:
                rows_html += '<td>%.3f</td>' % d.get(k, 0) if isinstance(d.get(k), (int, float)) else '<td>-</td>'
            rows_html += '</tr>\n'

        html = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>电源效率测试报告</title>
<style>
body {{ font-family: 'Microsoft YaHei', sans-serif; margin: 20px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: center; }}
th {{ background-color: #4CAF50; color: white; }}
.summary {{ background: #f9f9f9; padding: 15px; margin-bottom: 20px; }}
</style>
</head>
<body>
<h1>电源效率测试报告</h1>
<div class="summary">
<p>生成时间: {generated_at}</p>
<p>测试点数: {total_points}</p>
<p>平均效率: {avg_efficiency:.2f}%</p>
<p>最高效率: {max_efficiency:.2f}%</p>
<p>最低效率: {min_efficiency:.2f}%</p>
</div>
<table>
<tr><th>输入功率(W)</th><th>输出电压(V)</th><th>输出电流(A)</th><th>输出功率(W)</th><th>效率(%)</th></tr>
{rows}
</table>
</body>
</html>'''.format(rows=rows_html, **summary)

        with open(path, 'w', encoding='utf-8') as f:
            f.write(html)
        self._prune()  # 续72 (#6)
        return path

    # ================================================================
    # 效率测试 HTML 报告 (自包含, 内嵌 Chart.js)
    # ================================================================

    def generate_efficiency_report(self, records, meta=None):
        """生成效率测试自包含 HTML 报告。

        Args:
            records: 效率测试记录列表 (dict: n, ac_v, ac_f, pd_v, cur, pin, vout, iout, pout, eff, thd, pf, timestamp)
            meta: 可选元信息 dict (version 等)

        Returns:
            (html_string, filename) 元组
        """
        if not records:
            raise ValueError('无数据可生成报告')

        filename = '效率测试报告_%s.html' % self._timestamp()
        generated_at = time.strftime('%Y-%m-%d %H:%M:%S')

        # --- 统计摘要 ---
        effs = [efficiency_number(r['eff']) for r in records if valid_efficiency(r)]
        stats = self._calc_stats(effs)

        # --- 图表数据 (按 ac_v/ac_f/pd_v 分组) ---
        chart_datasets = self._build_chart_datasets(records)

        # --- 数据表格 ---
        has_pd = any(r.get('pd_v') is not None or is_pd_cc_off_no_load(r) for r in records)
        table_html = self._build_table_html(records, has_pd, has_power_quality(records))

        # --- Chart.js 内嵌 ---
        chart_js_code = ''
        chart_section = ''
        if chart_datasets and os.path.isfile(_CHART_JS_PATH):
            try:
                with open(_CHART_JS_PATH, 'r', encoding='utf-8') as f:
                    chart_js_code = f.read()
                chart_section = self._build_chart_section(chart_datasets, stats)
            except Exception:
                chart_js_code = ''
                chart_section = ''

        # --- 组装 HTML ---
        version = (meta or {}).get('version', '4.0')
        html = self._assemble_html(
            generated_at=generated_at,
            record_count=len(records),
            stats=stats,
            chart_js_code=chart_js_code,
            chart_section=chart_section,
            table_html=table_html,
            version=version,
        )

        # --- 保存到 outputs/reports/ ---
        path = os.path.join(self.output_dir, filename)
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(html)
        except Exception:
            pass  # 保存失败不影响下载

        self._prune()  # 续72 (#6): keep-last-N, 防 outputs/reports 只增不减撑爆磁盘
        return html, filename

    def _calc_stats(self, effs):
        """计算效率统计摘要"""
        if not effs:
            return {'avg': 0, 'min': 0, 'max': 0, 'std': 0, 'median': 0, 'count': 0}
        n = len(effs)
        avg = sum(effs) / n
        std = (sum((e - avg) ** 2 for e in effs) / n) ** 0.5
        sorted_effs = sorted(effs)
        if n % 2 == 0:
            median = (sorted_effs[n // 2 - 1] + sorted_effs[n // 2]) / 2
        else:
            median = sorted_effs[n // 2]
        return {
            'avg': avg,
            'min': min(effs),
            'max': max(effs),
            'std': std,
            'median': median,
            'count': n,
        }

    def _build_chart_datasets(self, records):
        """按 (ac_v, ac_f, pd_v) 分组构建图表数据集"""
        groups = {}
        for r in records:
            current = efficiency_number(r.get('cur'))
            if not valid_efficiency(r) or current is None:
                continue
            ac_v = r.get('ac_v', '')
            ac_f = r.get('ac_f', 50)
            pd_v = r.get('pd_v')
            # 标签格式与前端 buildLabel 一致
            label = '%sV %sHz' % (ac_v, ac_f or 50)
            if pd_v is not None:
                label += ' @ %sV' % pd_v
            key = label
            if key not in groups:
                groups[key] = []
            groups[key].append({'x': current, 'y': efficiency_number(r['eff'])})

        datasets = []
        for i, (label, points) in enumerate(groups.items()):
            # 按电流排序
            points.sort(key=lambda p: p['x'])
            color = CHART_COLORS[i % len(CHART_COLORS)]
            datasets.append({
                'label': label,
                'data': points,
                'borderColor': color,
                'backgroundColor': color,
                'fill': False,
                'tension': 0.1,
                'pointRadius': 3,
            })
        return datasets

    def _build_chart_section(self, chart_datasets, stats):
        """构建图表 HTML 区域 (含 Chart.js 初始化脚本)"""
        # XSS 防护: '</' → '<\/' 防止记录值 (如 label) 含 </script> 逃逸脚本上下文
        datasets_json = json.dumps(chart_datasets, ensure_ascii=False).replace('</', '<\\/')
        avg_eff = stats.get('avg', 0)
        return '''
<div class="chart-section">
  <h2>效率曲线</h2>
  <div class="chart-wrapper">
    <canvas id="effChart"></canvas>
  </div>
</div>
<script>
(function() {
  var datasets = %s;
  var avgEff = %.4f;
  var avgLinePlugin = {
    id: 'avgLine',
    afterDraw: function(chart) {
      var yScale = chart.scales.y;
      var xScale = chart.scales.x;
      var yPixel = yScale.getPixelForValue(avgEff);
      if (yPixel < yScale.top || yPixel > yScale.bottom) return;
      var ctx = chart.ctx;
      ctx.save();
      ctx.strokeStyle = '#f39c12';
      ctx.lineWidth = 1;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.moveTo(xScale.left, yPixel);
      ctx.lineTo(xScale.right, yPixel);
      ctx.stroke();
      ctx.fillStyle = '#f39c12';
      ctx.font = '11px Consolas, monospace';
      ctx.fillText('avg: ' + avgEff.toFixed(2) + '%%', xScale.right - 90, yPixel - 4);
      ctx.restore();
    }
  };
  new Chart(document.getElementById('effChart').getContext('2d'), {
    type: 'line',
    data: { datasets: datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { type: 'linear', title: { display: true, text: '输出电流 (A)' }, min: 0 },
        y: { title: { display: true, text: '效率 (%%)' }, min: 0, max: 100 }
      },
      plugins: {
        legend: { position: 'bottom' },
        tooltip: {
          callbacks: {
            label: function(ctx) {
              return ctx.dataset.label + ': ' + ctx.parsed.y.toFixed(2) + '%% @ ' + ctx.parsed.x.toFixed(2) + 'A';
            }
          }
        }
      }
    },
    plugins: [avgLinePlugin]
  });
})();
</script>
''' % (datasets_json, avg_eff)

    def _build_table_html(self, records, has_pd, has_thd):
        """构建完整数据表格 HTML"""
        # Retain the legacy argument for callers, but PF does not depend on THD.
        has_optional = has_thd or has_power_quality(records)
        has_protocol = any(protocol_label(record) for record in records)
        has_no_load = any(is_efficiency_no_load(record) for record in records)
        headers = ['#', 'AC_V', 'AC_F']
        if has_pd:
            headers.append('V_set(V)')
        headers.extend(['I_set(A)', 'Pin(W)', 'Vout(V)', 'Iout(A)', 'Pout(W)', 'Eff(%)'])
        if has_optional:
            headers.extend(['THD(%)', 'PF'])
        if has_no_load:
            headers.extend(NO_LOAD_HEADERS)
        if has_protocol:
            headers.append('协议')

        html_parts = ['<table class="data-table">\n<thead><tr>']
        for h in headers:
            html_parts.append('<th>%s</th>' % h)
        html_parts.append('</tr></thead>\n<tbody>\n')

        for r in records:
            r = efficiency_display_record(r)
            html_parts.append('<tr>')
            # 数值净化: 全部经 html.escape, 防测试数据注入恶意脚本 (安全#5)
            html_parts.append('<td>%s</td>' % _html.escape(str(r.get('n', ''))))
            html_parts.append('<td>%s</td>' % _html.escape(str(r.get('ac_v', ''))))
            html_parts.append('<td>%s</td>' % _html.escape(str(r.get('ac_f', ''))))
            if has_pd:
                pd_v = r.get('pd_v')
                html_parts.append('<td>%s</td>' % (_html.escape(str(pd_v)) if pd_v is not None else ''))
            html_parts.append('<td>%s</td>' % self._fmt_val(r.get('cur')))
            pin = efficiency_number(r.get('pin'))
            pin_text = (format(pin, '.9g') if pin is not None else '') if is_efficiency_no_load(r) else self._fmt_val(pin, 3)
            html_parts.append('<td>%s</td>' % pin_text)
            for key in ('vout', 'iout', 'pout'):
                value = efficiency_number(r.get(key))
                text = (format(value, '.9g') if value is not None else '') if is_efficiency_no_load(r) else self._fmt_val(value, 3)
                html_parts.append('<td>%s</td>' % text)
            html_parts.append('<td>%s</td>' % ('' if is_efficiency_no_load(r) else self._fmt_val(r.get('eff'), 2)))
            if has_optional:
                html_parts.append('<td>%s</td>' % self._fmt_val(efficiency_number(r.get('thd')), 2))
                html_parts.append('<td>%s</td>' % self._fmt_val(efficiency_number(r.get('pf')), 3))
            if has_no_load:
                html_parts.extend('<td>%s</td>' % self._fmt_val(value) for value in no_load_cells(r))
            if has_protocol:
                html_parts.append('<td>%s</td>' % _html.escape(protocol_label(r)))
            html_parts.append('</tr>\n')

        html_parts.append('</tbody></table>')
        return ''.join(html_parts)

    @staticmethod
    def _fmt_val(v, decimals=None):
        """格式化数值 (非数值字段统一转义, 防 XSS)"""
        if v is None:
            return '-'
        if isinstance(v, (int, float)):
            if decimals is not None:
                return ('%%.%df' % decimals) % v
            return str(v)
        return _html.escape(str(v))

    def _assemble_html(self, generated_at, record_count, stats, chart_js_code, chart_section, table_html, version):
        """组装完整 HTML 报告"""
        css = (
            '* { margin: 0; padding: 0; box-sizing: border-box; }'
            "body { font-family: 'Microsoft YaHei', 'Segoe UI', sans-serif; background: #f5f7fa; color: #333; padding: 24px; }"
            '.report-header { text-align: center; margin-bottom: 24px; }'
            '.report-header h1 { font-size: 24px; color: #1a1a2e; margin-bottom: 8px; }'
            '.report-header .meta { font-size: 13px; color: #666; }'
            '.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 24px; }'
            '.stat-card { background: #fff; border-radius: 8px; padding: 16px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }'
            '.stat-card .stat-value { font-size: 22px; font-weight: 700; color: #0d9488; }'
            '.stat-card .stat-label { font-size: 12px; color: #888; margin-top: 4px; }'
            '.chart-section { background: #fff; border-radius: 8px; padding: 20px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }'
            '.chart-section h2 { font-size: 16px; margin-bottom: 12px; color: #1a1a2e; }'
            '.chart-wrapper { position: relative; height: 400px; }'
            '.data-section { background: #fff; border-radius: 8px; padding: 20px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); overflow-x: auto; }'
            '.data-section h2 { font-size: 16px; margin-bottom: 12px; color: #1a1a2e; }'
            '.data-table { border-collapse: collapse; width: 100%; font-size: 13px; }'
            '.data-table th, .data-table td { border: 1px solid #e2e8f0; padding: 6px 10px; text-align: center; }'
            '.data-table th { background: #0d9488; color: #fff; font-weight: 600; position: sticky; top: 0; }'
            '.data-table tr:nth-child(even) { background: #f8fafc; }'
            '.data-table tr:hover { background: #e6fffa; }'
            '.report-footer { text-align: center; font-size: 12px; color: #999; padding: 16px 0; }'
        )
        chart_js_script = '<script>%s</script>' % chart_js_code if chart_js_code else ''
        def stat(key, decimals=2, suffix='%'):
            return (('%.*f' % (decimals, stats[key])) + suffix) if stats['count'] else '—'
        parts = [
            '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n',
            '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n',
            '<title>电源效率测试报告</title>\n<style>\n', css, '\n</style>\n',
            chart_js_script, '\n</head>\n<body>\n',
            '<div class="report-header">\n  <h1>电源效率测试报告</h1>\n',
            '  <div class="meta">生成时间: %s &nbsp;|&nbsp; 测试记录: %d 条</div>\n</div>\n\n' % (generated_at, record_count),
            '<div class="stats-grid">\n',
            '  <div class="stat-card"><div class="stat-value">%s</div><div class="stat-label">平均效率</div></div>\n' % stat('avg'),
            '  <div class="stat-card"><div class="stat-value">%s</div><div class="stat-label">中位效率</div></div>\n' % stat('median'),
            '  <div class="stat-card"><div class="stat-value">%s</div><div class="stat-label">最高效率</div></div>\n' % stat('max'),
            '  <div class="stat-card"><div class="stat-value">%s</div><div class="stat-label">最低效率</div></div>\n' % stat('min'),
            '  <div class="stat-card"><div class="stat-value">%s</div><div class="stat-label">标准差</div></div>\n' % stat('std', 4, ''),
            '  <div class="stat-card"><div class="stat-value">%d</div><div class="stat-label">记录数</div></div>\n' % stats['count'],
            '</div>\n\n',
            chart_section, '\n\n',
            '<div class="data-section">\n  <h2>测试数据</h2>\n  ', table_html, '\n</div>\n\n',
            '<div class="report-footer">\n  电源效率测试工具 v%s &nbsp;|&nbsp; 报告生成于 %s\n</div>\n' % (version, generated_at),
            '\n</body>\n</html>',
        ]
        return ''.join(parts)

    # ================================================================
    # 整机测试报告 (仿 65W PD 单C 模板, 完整 15 章, 可编辑 HTML)
    # ================================================================

    def generate_full_report(self, all_records, meta=None):
        """生成整机测试报告 (仿模板全 15 章, 可网页内直接编辑)。

        Args:
            all_records: dict, 键为 efficiency/ripple/dynamic/ocp/short/
                primary_vds/secondary_vds/zvs/cs, 值为对应测试记录列表。
            meta: 可选 dict (product / generated_at / version)。

        Returns:
            (html_string, filename)
        """
        from src.report.full_report import CHINA_TIME, FullReportGenerator
        meta = dict(meta or {})
        meta.setdefault('generated_at', datetime.now(CHINA_TIME).isoformat(timespec='seconds'))
        html = FullReportGenerator().build(all_records, meta)
        filename = '整机测试报告_%s.html' % datetime.now(CHINA_TIME).strftime('%Y%m%d_%H%M%S')
        try:
            with open(os.path.join(self.output_dir, filename), 'w', encoding='utf-8') as f:
                f.write(html)
        except Exception:
            pass  # 保存失败不影响下载
        self._prune()  # 续72 (#6)
        return html, filename

    def generate_full_report_docx(self, all_records, meta=None):
        """Deprecated generator; historical Word documents remain intact."""
        raise ValueError('整机 DOCX 报告已停用，请使用整机报告 HTML 和测试数据 XLSX')
