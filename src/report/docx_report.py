# -*- coding: utf-8 -*-
"""整机测试报告 DOCX 生成器 (以原始 Word 模板为母版填充真实数据)

电源测试报告生成器。
做法: 直接打开工程内置的 Word 模板副本, 仅用测得的真实数据覆盖对应数据表格
(输入特性参数 / 效率 / 纹波 / 动态 / 过流), 其余 (页眉Logo/水印/页脚页码/字体/
表格边框/BOM/原理图/示波器截图/EMI/热成像/版本) 全部原样继承模板。产出的 .docx
可在 Word/WPS 直接编辑, 保留全部排版特征。

填充只覆盖单元格文本, 通过复用已有 run 的方式尽量保留原字体/字号。
"""
import os
import io
import re
import logging
from collections import OrderedDict

from src.utils.logger import log as _dlog
from src.report.supplements import thermal_summary
from src.domain.efficiency_results import is_efficiency_no_load, is_zero_load_setpoint
from src.report.efficiency_records import no_load_table

_TEMPLATE = os.path.join(os.path.dirname(__file__), 'templates', 'report_template_65w_1c.docx')

# 单口/无 port 记录归入的默认口 (避免生成「【None口】」标签)
_DEFAULT_PORT = '默认'


def _warn(msg):
    """warn 级日志: 标准 logging 与项目 km003c_debug.log 双写, 保证可见可追溯。"""
    try:
        logging.getLogger('docx_report').warning(msg)
    except Exception:
        pass
    _dlog('[docx_report][WARN] %s' % msg)


def _fnum(v, nd=None):
    if v is None or v == '':
        return ''
    try:
        f = float(v)
        if nd is not None:
            return ('%%.%df' % nd) % f
        return '%g' % f
    except (ValueError, TypeError):
        return str(v)


def _snum(v):
    """安全数值转换: None/''/'ERROR'/非法值统一返回 None, 不抛异常。"""
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _ripple_cell(r):
    """纹波单元格: vpp 非法/缺失时留空, 不抛异常。"""
    v = _snum(r.get('vpp'))
    return ('%dmV' % round(v * 1000)) if v is not None else ''


def _ripple_metric(r):
    """纹波最差值指标: vpp 非法/缺失返回 None (参与最差值选择时忽略)。"""
    return _snum(r.get('vpp'))


def _dyn_metric(r):
    """动态最差值指标: 优先 vpp, 回退 vmax-vmin; 非法值忽略返回 None。"""
    v = _snum(r.get('vpp'))
    if v is not None:
        return v
    vmax, vmin = _snum(r.get('vmax')), _snum(r.get('vmin'))
    if vmax is not None and vmin is not None:
        return vmax - vmin
    return None


def _ocp_cell(r):
    """过流单元格: ocp_current 非法/缺失时留空, 不抛异常。"""
    v = _snum(r.get('ocp_current'))
    return ('%.2fA（%s）' % (v, '已确认' if r.get('confirmed') is True else '候选，未确认')) if v is not None else ''


def _ocp_metric(r):
    """过流最差值指标: 取负值越大越差; 非法值返回 None。"""
    v = _snum(r.get('ocp_current'))
    return -v if v is not None else None


def _maxf(records, key):
    vals = []
    for r in records:
        v = r.get(key)
        try:
            if v is not None:
                vals.append(float(v))
        except (ValueError, TypeError):
            pass
    return max(vals) if vals else None


def _minf(records, key):
    vals = []
    for r in records:
        v = r.get(key)
        try:
            if v is not None:
                vals.append(float(v))
        except (ValueError, TypeError):
            pass
    return min(vals) if vals else None


def _int_in(text):
    """从 '5V'/'90V/60Hz' 提取首个整数, 用于表头/行标匹配。"""
    m = re.search(r'\d+', text or '')
    return int(m.group()) if m else None


def _set_cell(cell, text):
    """覆盖单元格文本, 尽量保留首个 run 的字体格式。"""
    text = '' if text is None else str(text)
    paras = cell.paragraphs
    if not paras:
        cell.text = text
        return
    p = paras[0]
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ''
    else:
        p.add_run(text)
    # 删除多余段落, 保持单元格单段
    for extra in paras[1:]:
        extra._element.getparent().remove(extra._element)


class DocxReportGenerator:
    """以 Word 模板为母版, 填充真实测试数据, 生成整机测试报告 docx。"""

    def __init__(self, template_path=None):
        self.template_path = template_path or _TEMPLATE

    # ---------------- 表格定位 (按表头文本, 比硬编码索引稳健) ----------------

    def _find_input_table(self, tables):
        for t in tables:
            if not t.rows:
                continue
            hdr = [c.text.strip() for c in t.rows[0].cells]
            if hdr[:5] == ['Item', 'Min.', 'Typ.', 'Max.', 'Test Result']:
                return t
        return None

    def _find_eff_tables(self, tables):
        res = []
        for t in tables:
            if t.rows and t.rows[0].cells and t.rows[0].cells[-1].text.strip() == 'Ave Eff-4 Point':
                res.append(t)
        return res  # 文档顺序: 90/115/230/264

    def _find_matrix_table(self, tables, title_kw):
        for t in tables:
            if t.rows and any(title_kw in c.text for c in t.rows[0].cells):
                return t
        return None

    # ---------------- 填充逻辑 ----------------

    def build(self, all_records, meta=None):
        from docx import Document
        doc = Document(self.template_path)
        tables = doc.tables

        eff = [record for record in (all_records.get('efficiency') or []) if not is_efficiency_no_load(record) and not is_zero_load_setpoint(record)]
        ripple = all_records.get('ripple') or []
        dynamic = all_records.get('dynamic') or []
        ocp = all_records.get('ocp') or []
        short = all_records.get('short') or []
        pvds = all_records.get('primary_vds') or []
        svds = all_records.get('secondary_vds') or []
        cs = all_records.get('cs') or []
        aging = all_records.get('aging') or []
        transformer = (meta or {}).get('transformer') or {}

        self._fill_input_params(self._find_input_table(tables), eff, ripple, ocp, short, pvds, svds)
        # 多口: 按口复制子章节; 单口/单项态: 就地填充
        self._fill_efficiency_ports(doc, eff)
        self._fill_matrix_ports(doc, 'Ripple Voltage', ripple, _ripple_cell,
                                metric_fn=_ripple_metric)
        self._fill_matrix_ports(doc, 'Dynamic Load', dynamic, self._dyn_cell,
                                metric_fn=_dyn_metric)
        self._fill_matrix_ports(doc, 'Output Current', ocp, _ocp_cell,
                                metric_fn=_ocp_metric)
        # 第11章 Flux Density: B = Ipk*Lp/(Np*Ae); Ipk 取 CS 波形最大值
        self._fill_flux(doc, cs, transformer)
        # 第14章 Thermal Test: 并入老化温升表
        self._fill_thermal(doc, aging)
        # 报告随配置变化: 未测试的测试项移除其章节
        self._remove_untested_sections(doc, all_records)
        self._append_measured_tables(doc, all_records)

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    @staticmethod
    def _append_measured_tables(doc, records):
        from docx.shared import Pt
        from docx.oxml import OxmlElement
        from src.report.supplements import supplemental_tables
        tables = supplemental_tables(records, include_waveforms=True)
        headers, rows = no_load_table(records.get('efficiency') or [])
        if rows:
            tables.insert(0, ('空载输入功耗', headers, rows))
        if not tables:
            return
        doc.add_page_break()
        doc.add_heading('附录：实测记录', level=1)
        for title, headers, rows in tables:
            doc.add_heading(title, level=2)
            table = doc.add_table(rows=1, cols=len(headers))
            table.style = 'Table Grid'
            repeat = OxmlElement('w:tblHeader')
            table.rows[0]._tr.get_or_add_trPr().append(repeat)
            for cell, value in zip(table.rows[0].cells, headers):
                cell.text = value
            for values in rows:
                for cell, value in zip(table.add_row().cells, values):
                    cell.text = '' if value is None else str(value)
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.font.size = Pt(9)

    @staticmethod
    def _dyn_cell(r):
        vmax, vmin = _snum(r.get('vmax')), _snum(r.get('vmin'))
        if vmax is not None and vmin is not None:
            return '%.2fV %.2fV' % (vmax, vmin)
        return _fnum(_snum(r.get('vpp')), 3)

    # ---------------- 多口按口复制子章节 ----------------

    @staticmethod
    def _group_by_port(records):
        """按 port 字段分组, 保持首现顺序。返回 (ordered_ports, {port: [recs]})。
        port 缺失/为 None/空串时归入默认口, 避免生成「【None口】」标签。"""
        order = []
        by = {}
        for r in records:
            p = r.get('port')
            if p is None or p == '':
                p = _DEFAULT_PORT
            if p not in by:
                by[p] = []
                order.append(p)
            by[p].append(r)
        return order, by

    @staticmethod
    def _label_para(text):
        """构造一个加粗端口标题段落元素 (供插入到文档体)。"""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        p = OxmlElement('w:p')
        r = OxmlElement('w:r')
        rpr = OxmlElement('w:rPr')
        b = OxmlElement('w:b')
        rpr.append(b)
        r.append(rpr)
        t = OxmlElement('w:t')
        t.set(qn('xml:space'), 'preserve')
        t.text = text
        r.append(t)
        p.append(r)
        return p

    def _fill_efficiency_ports(self, doc, eff):
        """效率 4.2: 单口就地填; 多口按口复制 (Vin标题+表格) 块并加口标题。"""
        import copy
        from docx.oxml.ns import qn
        from docx.table import Table
        eff_tables = self._find_eff_tables(doc.tables)
        if not eff_tables or not eff:
            self._fill_efficiency(eff_tables, eff)
            return
        ports, by = self._group_by_port(eff)
        # 首口就地填充; 多口时在首表前插入口标题
        first = ports[0]
        # 插入标签前先缓存各表关联的 Vin 标题段 (标签 addprevious 会改变后续
        # getprevious() 结果; 且模板中部分表紧邻前驱是空段落, 需向上取最近的
        # 'Vin=' 标题段), 避免复制循环取到口标签/空段导致章节结构错乱
        vin_paras = []
        for t in eff_tables:
            node = t._tbl.getprevious()
            vin = None
            while node is not None and node.tag == qn('w:p'):
                txt = ''.join(x.text or '' for x in node.findall('.//' + qn('w:t'))).strip()
                if txt.startswith('Vin='):
                    vin = node
                    break
                node = node.getprevious()
            vin_paras.append(vin)
        if len(ports) > 1:
            lbl = self._label_para('【%s口】' % first)
            # 标签插到 Vin 标题段之前, 保持 标签 -> Vin标题 -> 表格 顺序
            if vin_paras[0] is not None:
                vin_paras[0].addprevious(lbl)
            else:
                eff_tables[0]._tbl.addprevious(lbl)
        self._fill_efficiency(eff_tables, by[first])
        # 后续口: 深拷贝 (Vin段落+表格) 块插到最后一张效率表之后
        anchor = eff_tables[-1]._tbl
        for p in ports[1:]:
            lbl = self._label_para('【%s口】' % p)
            anchor.addnext(lbl)
            anchor = lbl
            new_tables = []
            for src, vin in zip(eff_tables, vin_paras):
                if vin is not None:
                    new_p = copy.deepcopy(vin)
                    anchor.addnext(new_p)
                    anchor = new_p
                new_tbl = copy.deepcopy(src._tbl)
                anchor.addnext(new_tbl)
                anchor = new_tbl
                new_tables.append(Table(new_tbl, src._parent))
            self._fill_efficiency(new_tables, by[p])

    def _fill_matrix_ports(self, doc, title_kw, records, cell_fn, metric_fn=None):
        """矩阵表(纹波/动态/过流): 单口就地填; 多口按口复制单表并加口标题。"""
        import copy
        from docx.table import Table
        table = self._find_matrix_table(doc.tables, title_kw)
        if table is None or not records:
            if table is None and records:
                _warn('模板匹配失败: 未找到 "%s" 矩阵表, 该章节数据未填充' % title_kw)
            self._fill_matrix(table, records, cell_fn, metric_fn)
            return
        ports, by = self._group_by_port(records)
        first = ports[0]
        if len(ports) > 1:
            lbl = self._label_para('【%s口】' % first)
            table._tbl.addprevious(lbl)
        self._fill_matrix(table, by[first], cell_fn, metric_fn)
        anchor = table._tbl
        for p in ports[1:]:
            lbl = self._label_para('【%s口】' % p)
            anchor.addnext(lbl)
            anchor = lbl
            new_tbl = copy.deepcopy(table._tbl)
            anchor.addnext(new_tbl)
            anchor = new_tbl
            self._fill_matrix(Table(new_tbl, table._parent), by[p], cell_fn, metric_fn)

    def _fill_input_params(self, table, eff, ripple, ocp, short, pvds, svds):
        if table is None:
            _warn('模板匹配失败: 未找到输入特性参数表 (表头 Item|Min.|Typ.|Max.|Test Result), 第2章参数未填充')
            return
        # 效率: 各输入电压最大效率
        eff_summary = ''
        seen = []
        for r in eff:
            iv = r.get('ac_v')
            if iv is not None and iv not in seen:
                seen.append(iv)
        try:
            seen = sorted(seen, key=lambda x: float(x))
        except (ValueError, TypeError):
            pass
        for iv in seen:
            me = _maxf([r for r in eff if r.get('ac_v') == iv], 'eff')
            if me is not None:
                eff_summary += '%.2f%%@%sV   ' % (me, _fnum(iv))
        eff_summary = eff_summary.strip()

        rip_max = _maxf(ripple, 'vpp')
        ocp_min = _minf(ocp, 'ocp_current')
        ocp_max = _maxf(ocp, 'ocp_current')
        gan = _maxf(pvds, 'vmax')
        sr = _maxf(svds, 'vmax')
        short_ok = any(r.get('protected') for r in short)

        for row in table.rows[1:]:
            cells = row.cells
            item = cells[0].text.strip()
            if item == 'Efficiency':
                _set_cell(cells[1], eff_summary)
            elif item == 'Ripple (mV)' and rip_max is not None:
                _set_cell(cells[1], '实测最大 %dmV (spec <200mV)' % round(rip_max * 1000))
            elif item == 'Over Current Protection' and ocp_min is not None and ocp_max is not None:
                _set_cell(cells[1], '%.2f~%.2fA' % (ocp_min, ocp_max))
            elif item == 'Output Short Protection' and short_ok:
                _set_cell(cells[1], '保护生效, <1W')
            elif item == 'Stress on Primary GaN' and gan is not None:
                _set_cell(cells[2], '%.1f' % gan)
            elif item == 'Stress on SR MOSFET' and sr is not None:
                _set_cell(cells[2], '%.1f' % sr)

    def _fill_efficiency(self, eff_tables, eff):
        if not eff_tables:
            if eff:
                _warn('模板匹配失败: 未找到效率表 (表头 "Ave Eff-4 Point"), 效率数据未填充')
            return
        groups = OrderedDict()
        for r in eff:
            groups.setdefault(r.get('ac_v'), []).append(r)
        # 按模板每张表自身的 Vin 标签匹配数据组 (避免输入不全时错位)
        for table in eff_tables:
            if len(table.rows) < 2:
                continue
            target_iv = _int_in(table.rows[1].cells[0].text)
            match_iv = None
            for iv in groups:
                if iv is not None and _int_in('%sV' % iv) == target_iv:
                    match_iv = iv
                    break
            if match_iv is not None:
                self._fill_one_eff_table(table, match_iv, groups[match_iv])
            else:
                # 本次未测该输入电压: 清空数据列, 保留结构与标签
                for row in table.rows[1:]:
                    for ci in (2, 3, 4, 5, 6):
                        if ci < len(row.cells):
                            _set_cell(row.cells[ci], '')

    def _fill_one_eff_table(self, table, ac_v, recs):
        ac_f = recs[0].get('ac_f', '') if recs else ''
        # 按输出档 (pd_v 或 round(vout)) 分组; 先净化 pd_v/vout, 避免 'ERROR'/脏数据抛异常
        subs = OrderedDict()
        for r in recs:
            vs = _snum(r.get('pd_v'))
            if vs is None:
                vo = _snum(r.get('vout'))
                vs = round(vo) if vo is not None else ''
            subs.setdefault(vs, []).append(r)
        try:
            ordered_vs = sorted(subs.keys(),
                                key=lambda x: (_snum(x) if _snum(x) is not None else -1e18))
        except (ValueError, TypeError):
            ordered_vs = list(subs.keys())

        data_rows = table.rows[1:]  # 模板固定 25 行 = 5 档 x 5 点
        GROUP = 5
        for g in range(5):
            base = g * GROUP
            if base >= len(data_rows):
                break
            if g < len(ordered_vs):
                vs = ordered_vs[g]
                pts = sorted(subs[vs], key=lambda x: (_snum(x.get('cur')) or 0), reverse=True)
                effs = [e for e in (_snum(p.get('eff')) for p in pts) if e is not None]
                top4 = effs[:4] if len(effs) >= 4 else effs
                ave = (sum(top4) / len(top4)) if top4 else None
                for k in range(GROUP):
                    ri = base + k
                    if ri >= len(data_rows):
                        break
                    cells = data_rows[ri].cells
                    _set_cell(cells[0], '%sV/%sHz' % (_fnum(ac_v), ac_f))
                    _set_cell(cells[1], '%sV' % _fnum(vs))
                    if k < len(pts):
                        p = pts[k]
                        e = _snum(p.get('eff'))
                        io_ = p.get('iout') if p.get('iout') is not None else p.get('cur')
                        _set_cell(cells[2], _fnum(p.get('vout'), 3))
                        _set_cell(cells[3], _fnum(io_, 3))
                        _set_cell(cells[4], _fnum(p.get('pin'), 3))
                        _set_cell(cells[5], (_fnum(e, 2) + '%') if e is not None else '')
                    else:
                        for ci in (2, 3, 4, 5):
                            _set_cell(cells[ci], '')
                    _set_cell(cells[6], (_fnum(ave, 2) + '%') if ave is not None else '')
            else:
                # 模板多出的档位, 清空数据列 (保留结构)
                for k in range(GROUP):
                    ri = base + k
                    if ri >= len(data_rows):
                        break
                    cells = data_rows[ri].cells
                    for ci in (2, 3, 4, 5, 6):
                        _set_cell(cells[ci], '')

    def _fill_matrix(self, table, records, cell_fn, metric_fn=None):
        """填充 输入电压(行) x 输出档(列) 矩阵表。
        模板结构: row0=标题(合并), row1=表头(Input Voltage|5V|9V|12V|15V|20V), row2..=各输入电压。
        输出档从 pd_v 推导, pd_v 为空时回退到 round(vout) (适配器模式固定输出)。
        先清空全部数据单元格(杠绝模板旧值残留), 再按真实数据填写;
        同一 (输入,输出) 有多条记录时取最差值 (metric_fn 最大), 无数据则留空。
        """
        if table is None or len(table.rows) < 3:
            return
        header = table.rows[1].cells
        col_outs = [_int_in(c.text) for c in header[1:]]
        # 1) 先清空所有数据单元格
        for row in table.rows[2:]:
            for ci in range(1, len(row.cells)):
                _set_cell(row.cells[ci], '')
        if not records:
            return

        def _out_of(r):
            # 输出电压推导: PD档位优先, 否则依次回退到实测/空载/基准输出电压
            for key in ('pd_v', 'vout', 'v_no_load', 'v_base', 'v_load'):
                v = r.get(key)
                if v is not None:
                    try:
                        return int(round(float(v)))
                    except (ValueError, TypeError):
                        pass
            return None

        # 2) 按 (输入,输出) 分组, 取最差值代表
        groups = {}
        for r in records:
            iv = _int_in('%sV' % r.get('ac_v')) if r.get('ac_v') is not None else None
            ov = _out_of(r)
            if iv is None:
                continue
            groups.setdefault((iv, ov), []).append(r)
        rep = {}
        for k, recs in groups.items():
            if metric_fn:
                rep[k] = max(recs, key=lambda rr: (metric_fn(rr) if metric_fn(rr) is not None else -1e18))
            else:
                rep[k] = recs[-1]
        # 3) 回填
        for row in table.rows[2:]:
            cells = row.cells
            iv = _int_in(cells[0].text)
            for ci, ov in enumerate(col_outs, start=1):
                if ci >= len(cells):
                    break
                rec = rep.get((iv, ov))
                if rec is not None:
                    _set_cell(cells[ci], cell_fn(rec))

    # ---------------- 第11章 Flux Density (CS B值) ----------------

    def _fill_flux(self, doc, cs, transformer):
        """CS 磁通密度 B = Ipk*Lp/(Np*Ae); Lp=uH, Ae=mm^2, B=T (因子相抵)。
        Ipk 取 CS 波形最大值(记录 'vmax', 示波器 Vmax 测量), 兼容旧记录 'ipk';
        同一输入电压多记录时取最大 Ipk。Lp/Np/Ae 取变压器参数(手动填写)。
        写入模板 flux 表末行。
        """
        if not transformer or not cs:
            return
        lp = transformer.get('lp_uh')
        np_ = transformer.get('np')
        ae = transformer.get('ae_mm2')
        try:
            lp = float(lp); np_ = float(np_); ae = float(ae)
        except (TypeError, ValueError):
            return
        if not (lp and np_ and ae):
            return
        # 定位 flux 表 (包含 'CS波形' 标题行)
        table = None
        for t in doc.tables:
            if any('CS波形' in c.text for row in t.rows for c in row.cells):
                table = t
                break
        if table is None:
            _warn('模板匹配失败: 未找到含 "CS波形" 的磁通密度表, 第11章 B值未填充')
            return
        # 标题行: 包含 '输入' 的行 -> 映射列到输入电压; 值行: 最后一行
        cap_row = None
        for row in table.rows:
            if any('输入' in c.text for c in row.cells):
                cap_row = row
                break
        col_iv = {}
        if cap_row is not None:
            for ci, c in enumerate(cap_row.cells):
                m = re.search(r'(\d+)V', c.text)
                if m:
                    col_iv[ci] = int(m.group(1))
        # 每个输入电压的 Ipk: 取 CS 波形最大值(vmax), 兼容旧记录 ipk; 多记录取最大
        ipk_by_iv = {}
        for r in cs:
            ipk = r.get('vmax')
            if ipk is None:
                ipk = r.get('ipk')  # 兼容旧记录
            if ipk is None:
                continue
            iv = _int_in('%sV' % r.get('ac_v')) if r.get('ac_v') is not None else None
            try:
                val = float(ipk)
            except (TypeError, ValueError):
                continue
            if iv not in ipk_by_iv or val > ipk_by_iv[iv]:
                ipk_by_iv[iv] = val
        if not ipk_by_iv:
            return
        b_by_iv = {iv: v * lp / (np_ * ae) for iv, v in ipk_by_iv.items()}
        val_row = table.rows[-1]
        for ci in range(len(val_row.cells)):
            iv = col_iv.get(ci)
            if iv in b_by_iv:
                _set_cell(val_row.cells[ci], '%.3f' % b_by_iv[iv])

    # ---------------- 未测试项章节移除 (报告随配置变化) ----------------

    # 可移除测试项章节: 顶级标题正则 -> 测试类型 (None=产品级章节, 总保留)
    _SECTION_HEADINGS = [
        (r'^1\s', None), (r'^2\s', None), (r'^3\s', None),
        (r'^4\s', 'efficiency'), (r'^5[.\s]', 'ripple'), (r'^6\s', 'dynamic'),
        (r'^7\s', 'ocp'), (r'^8\s', 'short'), (r'^9\s', 'primary_vds'),
        (r'^10\s', 'secondary_vds'), (r'^11\s', 'cs'),
        (r'^12\s', None), (r'^13\s', None), (r'^14\s', None), (r'^15\s', None),
    ]
    _REMOVABLE_TYPES = {'efficiency', 'ripple', 'dynamic', 'ocp', 'short',
                        'primary_vds', 'secondary_vds', 'cs'}

    def _remove_untested_sections(self, doc, all_records):
        """移除本次未测试的测试项章节 (报告随配置变化)。
        1) 正文顶级标题 (pStyle='2'): 移除 [本标题, 下一顶级标题) 区间;
        2) 目录 TOC 缓存条目 (pStyle='7'): 同步移除已删章节对应行 (跳过外层域定义段落);
        3) 置 updateFields=true, 让 Word 打开时重建 TOC 页码。
        产品级章节(关键特性/设计参数/EMI/Thermal/版本)总保留。
        """
        from docx.oxml.ns import qn
        tested = {t for t in self._REMOVABLE_TYPES if all_records.get(t)}
        pats = [(re.compile(p), t) for p, t in self._SECTION_HEADINGS]

        def _pstyle(el):
            pPr = el.find(qn('w:pPr'))
            if pPr is not None:
                ps = pPr.find(qn('w:pStyle'))
                if ps is not None:
                    return ps.get(qn('w:val'))
            return ''

        def _ptext(el):
            return ''.join(t.text or '' for t in el.findall('.//' + qn('w:t'))).strip()

        def _match_type(txt):
            for pat, typ in pats:
                if pat.match(txt):
                    return typ, True
            return None, False

        body = doc.element.body
        children = list(body.iterchildren())
        p_tag = qn('w:p')
        instrtext_tag = qn('w:instrText')
        # 1) 正文顶级标题 (pStyle='2'): 定位位置与类型
        marks = []  # (index, type)
        for i, ch in enumerate(children):
            if ch.tag != p_tag or _pstyle(ch) != '2':
                continue
            txt = _ptext(ch)
            if not txt:
                continue
            typ, ok = _match_type(txt)
            if ok:
                marks.append((i, typ))
        # 对每个可移除且未测试的章节, 移除 [本标题, 下一顶级标题) 区间
        for k, (idx, typ) in enumerate(marks):
            if typ in self._REMOVABLE_TYPES and typ not in tested:
                end = marks[k + 1][0] if k + 1 < len(marks) else len(children)
                for ch in children[idx:end]:
                    parent = ch.getparent()
                    if parent is not None:
                        parent.remove(ch)
        # 2) 目录 TOC 缓存条目 (pStyle='7'): 移除已删章节对应行
        #    含 TOC 域起止符(fldChar)的段落勿删, 以免破坏域结构 (交由 updateFields 重建)
        for ch in children:
            if ch.tag != p_tag or _pstyle(ch) != '7':
                continue
            # 跳过承载外层 TOC 域定义(instrText 含 'TOC')的段落, 以免破坏域结构;
            # 各条目内部的 PAGEREF 页码子域是自洽的, 随条目整体删除不会失衡
            if any('TOC' in (it.text or '') for it in ch.findall('.//' + instrtext_tag)):
                continue
            txt = _ptext(ch)
            if not txt:
                continue
            typ, ok = _match_type(txt)
            if ok and typ in self._REMOVABLE_TYPES and typ not in tested:
                parent = ch.getparent()
                if parent is not None:
                    parent.remove(ch)
        # 3) 让 Word 打开时自动更新域 (TOC 页码随删节校正)
        self._enable_update_fields(doc)

    @staticmethod
    def _enable_update_fields(doc):
        """在 settings 中置 <w:updateFields w:val="true"/>, 使 Word/WPS 打开时重建 TOC。"""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        try:
            settings = doc.settings.element
        except Exception as e:
            _warn('模板异常: 读取 settings.updateFields 失败 (%s)' % e)
            return
        if settings.find(qn('w:updateFields')) is not None:
            return
        el = OxmlElement('w:updateFields')
        el.set(qn('w:val'), 'true')
        settings.insert(0, el)

    def _fill_thermal(self, doc, aging):
        """Insert one finite-temperature summary row per measurement channel."""
        rows = thermal_summary(aging)
        if not rows:
            return
        target = None
        for p in doc.paragraphs:
            if 'Thermal Test' in p.text:
                target = p
                break
        if target is None:
            _warn('模板匹配失败: 未找到 "14 Thermal Test" 章节标题, 老化温升表未插入')
            return
        tbl = doc.add_table(rows=len(rows) + 1, cols=7)
        try:
            tbl.style = 'Table Grid'
        except Exception as e:
            _warn('模板异常: 老化温升表应用 "Table Grid" 样式失败 (%s)' % e)
        headers = ('通道', '测温点', '首温(℃)', '末温(℃)', '最高(℃)', '有效数', '缺失数')
        for cell, header in zip(tbl.rows[0].cells, headers):
            _set_cell(cell, header)
        for i, row in enumerate(rows, 1):
            label = (row['name'] if row['name'] == row['last_name'] else
                     '%s → %s' % (row['name'], row['last_name']))
            values = (row['channel'], label, _fnum(row['first'], 1),
                      _fnum(row['last'], 1), _fnum(row['maximum'], 1),
                      row['valid_samples'], row['missing_samples'])
            for cell, value in zip(tbl.rows[i].cells, values):
                _set_cell(cell, value)
        # 移动到 Thermal 标题之后
        target._p.addnext(tbl._tbl)
        note = doc.add_paragraph('首温、末温均为有效读数；名称变化时显示首末标签。全量逐点数据请通过 XLSX 导出。')
        tbl._tbl.addnext(note._p)
