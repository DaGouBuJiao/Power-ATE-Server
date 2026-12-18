"""Workbook rendering from immutable record snapshots; no HTTP or devices."""
import os
import io
import math
from src.report.efficiency_records import (
    QUALITY_HEADERS, has_power_quality, has_quality, protocol_label,
    quality_cells, with_protocol_column, NO_LOAD_HEADERS, no_load_cells, efficiency_display_record,
)
from src.report.efficiency_order import ordered_efficiency_records
from src.report.record_order import ordered_test_records
from src.report.harmonics import (HARMONICS_DETAIL_HEADERS, HARMONICS_DETAIL_TITLE,
                                  HARMONICS_METRICS, HARMONICS_SETTINGS, spectrum_rows)
from src.domain.efficiency_results import efficiency_number, valid_efficiency, is_efficiency_no_load, is_pd_cc_off_no_load


def _postprocess_xlsx_hyperlinks(raw, image_map):
    """修复126: zip 级后处理, 让数据行的小截图图片本身可点击, 跳转到"截图附件"大图。

    openpyxl 的绘图对象不支持直接挂超链接, 需在保存后修改 drawing XML:
    - 每个 pic 的 <cNvPr> 内插入 <a:hlinkClick r:id="..."/>;
    - 对应 drawing 的 rels 追加 hyperlink 关系 — Target 为该大图所在单元格引用
      ("'截图附件'!B%d") 且带 TargetMode="External" (Excel 图片内链惯用法, 修复127)。
    image_map: {含缩略图的sheet名: ["'截图附件'!B%d", ...]} 图片嵌入顺序;
    不在结果工作簿中的 sheet 自动忽略。返回处理后的 bytes。
    """
    if not image_map:
        return raw
    import zipfile
    import re
    import xml.etree.ElementTree as ET

    A_NS = 'http://schemas.openxmlformats.org/drawingml/2006/main'
    R_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    P_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
    SS_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'

    zin = zipfile.ZipFile(io.BytesIO(raw))

    def _rd(name, default=None):
        try:
            return zin.read(name)
        except KeyError:
            return default

    # 1) sheet 显示名(workbook.xml <sheet> 顺序) -> sheet 部件文件名 (worksheets/sheetN.xml)
    wbxml = _rd('xl/workbook.xml')
    sheet_disp = []  # (name, rId)
    if wbxml is not None:
        root = ET.fromstring(wbxml)
        for sh in root.iter('{%s}sheet' % SS_NS):
            sheet_disp.append((sh.get('name'), sh.get('{%s}id' % R_NS)))
    rid2part = {}
    wbr = _rd('xl/_rels/workbook.xml.rels')
    if wbr is not None:
        root = ET.fromstring(wbr)
        for rel in root.iter('{%s}Relationship' % P_NS):
            rid2part[rel.get('Id')] = rel.get('Target', '').lstrip('/')
    sheet_part = {}
    for name, rid in sheet_disp:
        if rid in rid2part:
            sheet_part[name] = rid2part[rid]

    # 2) 每个 sheet 的 drawing 部件文件
    sheet_drawing = {}  # sheet名 -> xl/drawings/drawingK.xml
    for name, part in sheet_part.items():
        srels = _rd('xl/worksheets/_rels/%s.rels' % part.rsplit('/', 1)[-1])
        if srels is None:
            continue
        root = ET.fromstring(srels)
        dtarget = None
        for rel in root.iter('{%s}Relationship' % P_NS):
            if rel.get('Type', '').endswith('/drawing'):
                dtarget = rel.get('Target')
        if dtarget:
            dtarget = dtarget.lstrip('/')
            if not dtarget.startswith('xl/'):
                dtarget = 'xl/' + dtarget
            sheet_drawing[name] = dtarget

    draw_paths = {}
    for sh, paths in image_map.items():
        d = sheet_drawing.get(sh)
        if d and paths:
            draw_paths[d] = list(paths)
    if not draw_paths:
        return raw

    updates = {}  # part名 -> bytes
    # 3) 逐 drawing 修改: 给每个 pic 的 cNvPr 加 hlinkClick; rels 加内部位置关系
    for draw_part, paths in draw_paths.items():
        xml = _rd(draw_part, b'').decode('utf-8')
        rel_part = 'xl/drawings/_rels/%s.rels' % draw_part.rsplit('/', 1)[-1]
        _cNvPr = re.compile(r'<cNvPr\b[^>]*?/>')
        matches = list(_cNvPr.finditer(xml))
        n = min(len(matches), len(paths))
        if not n:
            continue
        add_rels = []
        # 从后往前插, 避免索引错位
        for k in range(n - 1, -1, -1):
            m = matches[k]
            rid = 'rIdLink%d' % k
            # paths[k] 是单元格引用串 "'截图附件'!B%d"。修复127: 图片链到"本工作簿
            # 内位置"必须保留 TargetMode="External" (Excel 惯用法: External = 指向
            # 包外引用 — URL 或单元格引用串; 缺 TargetMode 会被当作包内 part 路径,
            # 单元格引用找不到对应 part → 图片点击失效, 即修复126 的回归根因)
            add_rels.append('<Relationship Type="%s/hyperlink" Target="%s" '
                            'TargetMode="External" Id="%s"/>' % (R_NS, paths[k], rid))
            tag = m.group(0)
            new_tag = tag[:-2] + '><a:hlinkClick xmlns:a="%s" xmlns:r="%s" r:id="%s"/></cNvPr>' % (
                A_NS, R_NS, rid)
            xml = xml[:m.start()] + new_tag + xml[m.end():]
        updates[draw_part] = xml.encode('utf-8')
        rel_xml = _rd(rel_part)
        if rel_xml is None:
            updates[rel_part] = ('<Relationships xmlns="%s">%s</Relationships>' % (
                P_NS, ''.join(reversed(add_rels)))).encode('utf-8')
        else:
            s = rel_xml.decode('utf-8')
            s = s.replace('</Relationships>', ''.join(reversed(add_rels)) + '</Relationships>')
            updates[rel_part] = s.encode('utf-8')

    # 4) 重打包: 替换被修改的部件, 其余原样
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, updates.get(item.filename, zin.read(item.filename)))
    return out.getvalue()


def _save_xlsx(wb, image_map, dest):
    """保存 xlsx 并对内嵌小截图图片加"点击跳转截图附件大图"内部超链接 (修复126)。
    dest: BytesIO(内容会被替换) 或文件路径字符串。"""
    tmp = io.BytesIO()
    wb.save(tmp)
    raw = _postprocess_xlsx_hyperlinks(tmp.getvalue(), image_map)
    if isinstance(dest, str):
        with io.open(dest, 'wb') as f:
            f.write(raw)
        return dest
    dest.seek(0)
    dest.write(raw)
    dest.seek(0)
    return dest


def build_xlsx(records, test_type=None):
    """构建 XLSX 工作簿 (9 个 Sheet), 返回 openpyxl Workbook。
    test_type: 指定时只导出该类型对应的 Sheet (单类型导出)。
    """
    import openpyxl
    from openpyxl.comments import Comment
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.hyperlink import Hyperlink
    from src.utils.record_time import record_for_display

    records = {kind: [record_for_display(record) for record in rows]
               for kind, rows in records.items()}

    eff_records = ordered_efficiency_records(records.get('efficiency', []))
    ripple_records = ordered_test_records(records.get('ripple', []), 'ripple')
    dynamic_records = ordered_test_records(records.get('dynamic', []), 'dynamic')
    ocp_records = ordered_test_records(records.get('ocp', []), 'ocp')
    short_records = ordered_test_records(records.get('short', []), 'short')
    pvds_records = ordered_test_records(records.get('vds_primary', []), 'vds_primary')
    svds_records = ordered_test_records(records.get('vds_secondary', []), 'vds_secondary')
    zvs_records = ordered_test_records(records.get('zvs', []), 'zvs')
    cs_records = ordered_test_records(records.get('cs', []), 'cs')
    freecombo_records = records.get('freecombo', [])
    cpscan_records = records.get('cpscan', [])
    aging_records = records.get('aging', [])

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # 类型 -> 数据 Sheet 名 (单类型导出用; 若缺失/空则不匹配任何 Sheet)
    _TYPE_SHEET_MAP = {
        'efficiency': '效率测试', 'ripple': '纹波测试', 'dynamic': '动态响应',
        'ocp': '过流点', 'short': '短路保护',
        'vds_primary': '原边Vds', 'vds_secondary': '副边Vds',
        'zvs': 'ZVS波形', 'cs': 'CS波形', 'freecombo': '自由组合',
        'cpscan': '恒功率扫描', 'aging': '老化温度曲线',
        'short_power': '输出短路测试', 'brown': '输入欠压保护', 'harmonics': '谐波测试',
    }
    # 修复128: 单类型导出时只保留目标类型的大图 — 否则 _embed_full_image 会为
    # 读到的所有类型记录(纹波/动态/OCP…)都往"截图附件"嵌入完整图, 最后虽删了
    # 多余数据页, "截图附件"却残留其它类型截图 (动态导出混入上次纹波截图)。
    _single_keep = _TYPE_SHEET_MAP.get(test_type or '', '') or ''

    # 修复124: 收集各 Sheet 内嵌图片的原图路径(按嵌入顺序), 供保存后 zip 后处理加
    # "点击图片打开原图" 超链接用。key 为 sheet 名, value 为原图绝对路径列表。
    image_map = {}

    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    header_font_white = Font(bold=True, size=11, color='FFFFFF')
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    center_align = Alignment(horizontal='center', vertical='center')
    link_font = Font(color='0563C1', underline='single')

    def _char_width(s):
        """计算显示宽度: 中文字符约等于 2 个英文字符宽度"""
        w = 0
        for ch in str(s):
            if '\u4e00' <= ch <= '\u9fff' or '\u3000' <= ch <= '\u303f' or '\uff00' <= ch <= '\uffef':
                w += 2
            else:
                w += 1
        return w

    # ---- 隐藏 Sheet: 存放所有截图 ----
    ws_shots = wb.create_sheet('截图附件')
    ws_shots.column_dimensions['A'].width = 16
    ws_shots.column_dimensions['B'].width = 100
    _shot_rows = {}  # (sheet_name, row_idx) -> row in ws_shots
    _next_shot_row = 1  # ws_shots 行号

    def _embed_full_image(sheet_name, row_idx, path, label):
        """将完整分辨率图片嵌入 ws_shots 的当前行, 返回其在截图附件的行号 B{row}。

        修复126: 返回行号供调用方构造内部位置链接 target "'截图附件'!B%d" —
        单击数据行小截图跳转到此处对应大图 (非 fix124 的 file:/// 磁盘链接, 那是
        理解反了: 用户要的是工作簿内跳转到大图, 不是打开原图文件)。
        修复128: 单类型导出时仅接受目标类型 Sheet 的图片, 其它类型直接返回 None
        (不占 ws_shots 行号, 也不产生缩略图目标映射)。
        """
        if _single_keep and sheet_name != _single_keep:
            return None
        nonlocal _next_shot_row
        key = (sheet_name, row_idx)
        if not isinstance(path, str) or not path or not os.path.exists(path):
            if key not in _shot_rows:
                _shot_rows[key] = _next_shot_row
                ws_shots.cell(row=_next_shot_row, column=1, value=label)
                _next_shot_row += 1
            return _shot_rows[key]
        if key not in _shot_rows:
            try:
                from openpyxl.drawing.image import Image as XlImage
                # Keep source pixels in the attachment; only scale its drawing.
                # PNG/JPEG can be embedded directly without decoding/re-encoding.
                xl_img = XlImage(path)
                ratio = min(1, 640 / xl_img.width,
                            int((409 - 4) / 0.75) / xl_img.height)
                xl_img.width = max(1, int(xl_img.width * ratio))
                xl_img.height = max(1, int(xl_img.height * ratio))
                xl_img.anchor = 'B%d' % _next_shot_row
                ws_shots.add_image(xl_img)
                ws_shots.row_dimensions[_next_shot_row].height = xl_img.height * 0.75 + 4
            except Exception:
                pass
            ws_shots.cell(row=_next_shot_row, column=1, value=label)
            _shot_rows[key] = _next_shot_row
            _next_shot_row += 1
        return _shot_rows[key]

    def write_sheet(ws, headers, rows, shot_label_fn=None, embed_thumb=True, source_records=()):
        """写入 Sheet 数据, 自动识别'截图'列。
        embed_thumb=True: 数据行内嵌缩略图+超链接; False: 仅超链接(完整图在'截图附件'Sheet)。"""
        if source_records:
            headers, rows = with_protocol_column(headers, rows, source_records)
        ws_name = ws.title
        shot_col = None
        for ci, h in enumerate(headers, 1):
            if h == '截图':
                shot_col = ci
            cell = ws.cell(row=1, column=ci, value=h)
            cell.font = header_font_white
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = thin_border
        for ri, row in enumerate(rows, 2):
            shot_row = None  # 该行截图在"截图附件"的行号 (None=无截图)
            for ci, val in enumerate(row, 1):
                if shot_col and ci == shot_col:
                    path = val if isinstance(val, str) and val else ''
                    label = shot_label_fn(row, ri - 2) if shot_label_fn else '截图'
                    # 修复126: 小截图可点击, 单击跳转到"截图附件"对应大图 (B{row}).
                    # 原生内部链接 (location 属性, 非公式, WPS/Excel 均可靠);
                    # 嵌入的缩略图图片本体由 _postprocess_xlsx_hyperlinks 加 hlinkClick.
                    shot_row = _embed_full_image(ws_name, ri - 2, path, label) if path else None
                    cell = ws.cell(row=ri, column=ci, value='截图' if shot_row else '')
                    if shot_row:
                        cell.hyperlink = Hyperlink(ref=cell.coordinate,
                                                   location="'截图附件'!B%d" % shot_row)
                        cell.font = link_font
                    # 直接嵌入缩略图到单元格 (无需跳转即可看到截图); embed_thumb=False 时仅保留超链接
                    if embed_thumb and path and os.path.exists(path):
                        try:
                            from PIL import Image as PILImage
                            from openpyxl.drawing.image import Image as XlImage
                            import io as _io
                            img = PILImage.open(path)
                            # 缩略图: 宽度 160px, 等比例缩放
                            thumb_w = 160
                            ratio = thumb_w / img.width if img.width > thumb_w else 1
                            thumb_h = int(img.height * ratio)
                            buf = _io.BytesIO()
                            img.resize((thumb_w, thumb_h)).save(buf, 'PNG')
                            buf.seek(0)
                            xl_thumb = XlImage(buf)
                            col_letter = get_column_letter(ci)
                            xl_thumb.anchor = '%s%d' % (col_letter, ri)
                            ws.add_image(xl_thumb)
                            if shot_row:
                                image_map.setdefault(ws_name, []).append("'截图附件'!B%d" % shot_row)
                            # 修复127: 行高 = 图片显示高 + 底部文本带 (~32pt), 让"截图"
                            # 链接文字在图片下方可见可点 (原行高仅容图, 文字被图片遮住点不到)
                            ws.row_dimensions[ri].height = thumb_h * 0.75 + 32
                        except Exception:
                            pass
                else:
                    cell = ws.cell(row=ri, column=ci, value=val)
                    if isinstance(val, str):
                        cell.data_type = 's'  # Record text is literal, never an Excel formula.
                cell.border = thin_border
                cell.alignment = center_align
                if shot_col and ci == shot_col and shot_row:
                    # 修复127: 链接文字沉底 → 显示在缩略图下方的留白带, 单击可跳转大图
                    cell.alignment = Alignment(horizontal='center', vertical='bottom')
        for ci in range(1, len(headers) + 1):
            if shot_col and ci == shot_col:
                ws.column_dimensions[get_column_letter(ci)].width = 24 if embed_thumb else 10  # 缩略图加宽; 仅超链接时窄列
            else:
                max_w = _char_width(headers[ci - 1])
                for ri in range(2, ws.max_row + 1):
                    val = ws.cell(row=ri, column=ci).value
                    if val is not None:
                        max_w = max(max_w, _char_width(str(val)))
                ws.column_dimensions[get_column_letter(ci)].width = min(max_w + 4, 50)

    # ---- 效率测试 ----
    ws1 = wb.create_sheet('效率测试')
    eff_has_pd = any(r.get('pd_v') is not None or is_pd_cc_off_no_load(r) for r in eff_records)
    eff_has_optional = has_power_quality(eff_records)
    eff_has_quality = has_quality(eff_records)
    eff_has_no_load = any(is_efficiency_no_load(r) for r in eff_records)
    eff_headers = ['#', 'AC电压(V)', 'AC频率(Hz)']
    if eff_has_pd: eff_headers.append('输出档位(V)')
    eff_headers.extend(['设定电流(A)', '输入功率(W)', '输出电压(V)', '输出电流(A)', '输出功率(W)', '效率(%)'])
    if eff_has_optional: eff_headers.extend(['THD(%)', 'PF'])
    eff_headers.append('时间')
    if eff_has_quality:
        eff_headers.extend(QUALITY_HEADERS)
    if eff_has_no_load:
        eff_headers.extend(NO_LOAD_HEADERS)
    eff_rows = []
    def _r3(v):
        """保留3位小数"""
        if isinstance(v, (int, float)) and not math.isfinite(v):
            return ''
        return round(v, 3) if v is not None and isinstance(v, (int, float)) else (v if v is not None else '')
    def _rint(v):
        """取整数"""
        if isinstance(v, (int, float)) and not math.isfinite(v):
            return ''
        return int(round(v)) if v is not None and isinstance(v, (int, float)) else (v if v is not None else '')
    def _eff_r3(value):
        number = efficiency_number(value)
        return round(number, 3) if number is not None else ''
    def _eff_actual(value):
        number = efficiency_number(value)
        return number if number is not None else ''
    for index, r in enumerate(eff_records, 1):
        r = efficiency_display_record(r)
        row = [index, r.get('ac_v', ''), r.get('ac_f', '')]
        if eff_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        current = efficiency_number(r.get('cur'))
        pin = efficiency_number(r.get('pin'))
        reading = _eff_actual if is_efficiency_no_load(r) else _eff_r3
        row.extend([current if current is not None else '',
                    (pin if pin is not None else '') if is_efficiency_no_load(r) else _eff_r3(pin),
                    reading(r.get('vout')), reading(r.get('iout')),
                    reading(r.get('pout')), _eff_r3(r.get('eff'))])
        if eff_has_optional:
            thd = efficiency_number(r.get('thd'))
            row.extend([int(round(thd)) if thd is not None else '', _eff_r3(r.get('pf'))])
        row.append(r.get('timestamp', ''))
        if eff_has_quality:
            row.extend(quality_cells(r))
        if eff_has_no_load:
            row.extend(no_load_cells(r))
        eff_rows.append(row)
    write_sheet(ws1, eff_headers, eff_rows, source_records=eff_records)
    if eff_has_no_load:
        pin_column = eff_headers.index('输入功率(W)') + 1
        for index, record in enumerate(eff_records, 2):
            if is_efficiency_no_load(record):
                ws1.cell(index, pin_column).number_format = '0.000000'

    # ---- 效率测试折线图 ----
    if eff_records:
        from openpyxl.chart import LineChart, Reference
        # 确定列索引 (1-based)
        col_ac_v = 2  # AC电压
        col_ac_f = 3  # AC频率
        col_pd_v = 4 if eff_has_pd else None
        col_cur = 5 if eff_has_pd else 4   # 设定电流
        col_eff = 10 if eff_has_pd else 9  # 效率
        data_end_row = len(eff_rows) + 1  # +1 for header

        # 构建隐藏图表数据 Sheet
        ws_cd = wb.create_sheet('_chart_data')
        _CHART_COLORS = ['4472C4', 'ED7D31', 'A5A5A5', 'FFC000', '5B9BD5', '70AD47']

        def _add_eff_chart(title_text, records_subset, anchor_cell, show_title=True):
            """为一组效率记录创建折线图, 每条 AC 组一条线"""
            # 按 AC组 分组
            ac_groups = {}  # (ac_v, ac_f) -> [(cur, eff), ...]
            for r in records_subset:
                key = (efficiency_number(r.get('ac_v')), efficiency_number(r.get('ac_f')))
                cur = efficiency_number(r.get('cur'))
                eff = efficiency_number(r.get('eff'))
                if (valid_efficiency(r) and cur is not None and cur >= 0
                        and all(value is not None for value in key)):
                    ac_groups.setdefault(key, []).append((cur, eff))
            if not ac_groups:
                return
            # 收集所有电流值 (X轴)
            all_curs = sorted(set(c for pts in ac_groups.values() for c, e in pts))
            if not all_curs:
                return
            # 写入隐藏数据区
            cd_start_row = ws_cd.max_row + 1 if ws_cd.max_row > 1 else 1
            # 表头: 电流 | AC组1效率 | AC组2效率 | ...
            sorted_keys = sorted(ac_groups.keys())
            ws_cd.cell(row=cd_start_row, column=1, value='电流(A)')
            for ki, key in enumerate(sorted_keys):
                ws_cd.cell(row=cd_start_row, column=2 + ki, value='%gV/%gHz' % (key[0], key[1]))
            # 数据行
            for ri, cur in enumerate(all_curs):
                ws_cd.cell(row=cd_start_row + 1 + ri, column=1, value=cur)
                for ki, key in enumerate(sorted_keys):
                    pts_dict = {c: e for c, e in ac_groups[key]}
                    eff_val = pts_dict.get(cur)
                    if eff_val is not None:
                        ws_cd.cell(row=cd_start_row + 1 + ri, column=2 + ki, value=round(eff_val, 3))
            cd_end_row = cd_start_row + len(all_curs)
            n_series = len(sorted_keys)
            # 创建折线图
            chart = LineChart()
            chart.style = 10
            chart.width = 18
            chart.height = 12
            chart.legend.position = 'b'  # 图例在下方
            # X轴: 电流, 从0开始, 自适应上限
            x_data = Reference(ws_cd, min_col=1, min_row=cd_start_row + 1, max_row=cd_end_row)
            chart.x_axis.title = '输出电流 (A)'
            chart.x_axis.scaling.min = 0
            chart.x_axis.majorGridlines = None
            chart.x_axis.delete = False
            # Y轴: 效率, 自适应上下限 (不从0开始)
            chart.y_axis.title = '效率 (%)'
            # Y轴自适应: 上限=min(100,ceil(max_eff+1)), 下限=floor(min_eff-1)
            _all_effs = [e for pts in ac_groups.values() for c, e in pts]
            if _all_effs:
                chart.y_axis.scaling.min = max(0, math.floor(min(_all_effs) - 1))
                chart.y_axis.scaling.max = min(100, math.ceil(max(_all_effs) + 1))
            else:
                chart.y_axis.scaling.min = None
                chart.y_axis.scaling.max = None
            chart.y_axis.delete = False
            # 添加每个 AC组 为一条折线
            for ki in range(n_series):
                y_data = Reference(ws_cd, min_col=2 + ki, min_row=cd_start_row, max_row=cd_end_row)
                chart.add_data(y_data, titles_from_data=True)
                chart.set_categories(x_data)
                s = chart.series[ki]
                s.graphicalProperties.line.width = 22000  # ~1.7pt
                s.graphicalProperties.line.solidFill = _CHART_COLORS[ki % len(_CHART_COLORS)]
                s.smooth = False  # 折线, 不平滑
            # 标题: 快充模式标电压档位, 适配器模式不标
            if show_title and title_text:
                chart.title = title_text
            else:
                chart.title = None
            ws1.add_chart(chart, anchor_cell)
            return chart

        if eff_has_pd:
            # 快充模式: 每个 PD 电压档位一个独立折线图
            pd_groups = {}
            for record in eff_records:
                if is_efficiency_no_load(record):
                    continue
                if record.get('pd_v') is None or isinstance(record.get('pd_v'), bool):
                    continue
                try:
                    voltage = float(record['pd_v'])
                except (TypeError, ValueError, OverflowError):
                    continue
                if math.isfinite(voltage) and voltage > 0:
                    pd_groups.setdefault(voltage, []).append(record)
            chart_row = data_end_row + 2
            for pdv, subset in sorted(pd_groups.items()):
                chart = _add_eff_chart('%gV' % pdv, subset, 'A%d' % chart_row, show_title=True)
                if chart is not None:
                    # Charts use cm, worksheet rows use points. Reserve the
                    # complete chart (including axes/legend) before the next one.
                    remaining = chart.height * 72 / 2.54 + 12
                    while remaining > 0:
                        row = ws1.row_dimensions.get(chart_row)
                        height = (row.height if row and row.height is not None
                                  else ws1.sheet_format.defaultRowHeight or 15)
                        # Excel may auto-fit unstyled blank rows to the local
                        # default font (13.5pt even when defaultRowHeight=15).
                        ws1.row_dimensions[chart_row].height = height
                        remaining -= height
                        chart_row += 1
        else:
            # 适配器模式: 一个折线图, 不标电压档位
            _add_eff_chart(None, eff_records, 'A%d' % (data_end_row + 2), show_title=False)

    # ---- 纹波测试 ----
    ws2 = wb.create_sheet('纹波测试')
    rip_has_pd = any(r.get('pd_v') is not None for r in ripple_records)
    rip_headers = ['#', 'AC电压(V)', 'AC频率(Hz)']
    if rip_has_pd: rip_headers.append('输出档位(V)')
    # Vrms/频率两列恒空 (修复122e 起纹波只读 vpp, 显示值路径只开 PKPK), 从导出表移除
    rip_headers.extend(['设定电流(A)', '输出电压(V)', 'Vpp(mV)', '负载电压(V)', '负载电流(A)', '截图', '时间'])
    rip_rows = []
    for index, r in enumerate(ripple_records, 1):
        row = [index, r.get('ac_v', ''), r.get('ac_f', '')]
        if rip_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        current = efficiency_number(r.get('cur'))
        row.extend([round(current, 2) if current is not None else '',
                     r.get('vout') if r.get('vout') is not None else '',
                     round(r.get('vpp', 0) * 1000, 1) if r.get('vpp') is not None else '',
                     r.get('v_load') if r.get('v_load') is not None else '',
                     r.get('i_load') if r.get('i_load') is not None else '',
                     r.get('screenshot') or '', r.get('timestamp', '')])
        rip_rows.append(row)
    write_sheet(ws2, rip_headers, rip_rows, shot_label_fn=lambda r, i: '纹波 #%d' % (i + 1), source_records=ripple_records)

    # ---- 动态响应测试 ----
    # 精简列: #、AC档、输出档位、电流对、Vout、Vpp、Vmax、Vmin、有效、截图、时间
    # (删除恒空的恢复时间/波形, 以及与Vmax/Vmin重复的过冲/欠冲delta列)
    ws3 = wb.create_sheet('动态响应')
    dyn_has_pd = any(r.get('pd_v') is not None for r in dynamic_records)
    dyn_headers = ['#', 'AC档']
    if dyn_has_pd: dyn_headers.append('输出档位(V)')
    dyn_headers.extend(['电流对(A)', 'Vout(V)', 'Vpp(V)', 'Vmax(V)', 'Vmin(V)', '有效', '截图', '时间'])
    dyn_rows = []
    for index, r in enumerate(dynamic_records, 1):
        row = [index, '%sV/%sHz' % (r.get('ac_v', ''), r.get('ac_f', ''))]
        if dyn_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        _cl = efficiency_number(r.get('cur_low')); _ch = efficiency_number(r.get('cur_high'))
        _pair = ('%.2f→%.2f' % (_cl, _ch)) if (_cl is not None and _ch is not None) else ''
        # 有效列: test_engine 动态循环的 valid 标志 (读数缺失/超范围/粗测失败→False);
        # 列头与自由组合 Sheet 同为'有效', 值取中文"有效/无效"字面; 历史记录无该字段
        # (key 缺失)时按有效处理 (向后兼容), 故仅显式 False 判为无效。
        row.extend([_pair,
                     round(r.get('vout'), 3) if r.get('vout') is not None else '',
                     round(r.get('vpp'), 4) if r.get('vpp') is not None else '',
                     round(r.get('vmax'), 4) if r.get('vmax') is not None else '',
                     round(r.get('vmin'), 4) if r.get('vmin') is not None else '',
                     '无效' if r.get('valid') is False else '有效',
                     r.get('screenshot') or '', r.get('timestamp', '')])
        dyn_rows.append(row)
    # 截图列内嵌缩略图+超链接, 完整图在'截图附件'Sheet (与纹波导出一致)
    write_sheet(ws3, dyn_headers, dyn_rows, shot_label_fn=lambda r, i: '动态 #%d' % (i + 1), source_records=dynamic_records)

    # ---- 过流点测试 ----
    ws4 = wb.create_sheet('过流点')
    ocp_has_pd = any(r.get('pd_v') is not None for r in ocp_records)
    ocp_headers = ['#', 'AC电压(V)', 'AC频率(Hz)']
    if ocp_has_pd: ocp_headers.append('输出档位(V)')
    ocp_headers.extend(['起始电流(A)', '步进(A)', '最大电流(A)', 'OCP电流(A)', 'OCP电压(V)', '跳变(s)', '基准电压(V)', '截图', '时间'])
    # Keep existing measurements and screenshot columns in place. A scan can
    # retain its candidate current even when independent confirmation failed.
    ocp_headers.extend(['有效', '确认状态', '失败原因'])
    ocp_rows = []
    for index, r in enumerate(ocp_records, 1):
        row = [index, r.get('ac_v', ''), r.get('ac_f', '')]
        if ocp_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([r.get('start_current', ''), r.get('step_current', ''), r.get('max_current', ''),
                     r.get('ocp_current') if r.get('ocp_current') is not None else '',
                     r.get('ocp_voltage') if r.get('ocp_voltage') is not None else '',
                     r.get('trip_time') if r.get('trip_time') is not None else '',
                     r.get('v_baseline') if r.get('v_baseline') is not None else '',
                     r.get('screenshot') or '', r.get('timestamp', '')])
        reason = next((str(r[key]) for key in ('failure_reason', 'quality_reason', 'error_reason') if r.get(key)), '')
        row.extend(['有效' if r.get('valid') is True else '无效' if r.get('valid') is False else '未标记',
                    '已确认' if r.get('confirmed') is True else '候选，未确认',
                    reason])
        ocp_rows.append(row)
    write_sheet(ws4, ocp_headers, ocp_rows, shot_label_fn=lambda r, i: '过流点 #%d' % (i + 1), source_records=ocp_records)

    # ---- 短路保护 ----
    ws5 = wb.create_sheet('短路保护')
    srt_has_pd = any(r.get('pd_v') is not None for r in short_records)
    srt_headers = ['#', '模式', 'AC电压(V)', 'AC频率(Hz)']
    if srt_has_pd: srt_headers.append('输出档位(V)')
    srt_headers.extend(['类型', '预设电流(A)', '基准Vout(V)', '跌落Vout(V)', '保护生效', '恢复时间(s)', '截图', '时间'])
    srt_rows = []
    for index, r in enumerate(short_records, 1):
        row = [index, protocol_label(r) or r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', '')]
        if srt_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([r.get('type', ''), r.get('pre_current', ''),
                     r.get('v_base') if r.get('v_base') is not None else '',
                     r.get('v_drop') if r.get('v_drop') is not None else '',
                     '是' if r.get('protected') else '否',
                     r.get('recovery_time') if r.get('recovery_time') is not None else '',
                     r.get('screenshot') or '', r.get('timestamp', '')])
        srt_rows.append(row)
    write_sheet(ws5, srt_headers, srt_rows, shot_label_fn=lambda r, i: '短路 #%d' % (i + 1), source_records=short_records)

    # ---- 原边 Vds (用户指定精简列; 截图仅超链接, 完整图在'截图附件'Sheet) ----
    ws6 = wb.create_sheet('原边Vds')
    pvds_headers = ['#', 'AC档', '类型', '负载电流(A)', 'Vds(V)', '预扫描(V)', '触发', '截图', '时间']
    pvds_rows = []
    for index, r in enumerate(pvds_records, 1):
        row = [index,
               '%sV/%sHz' % (r.get('ac_v', ''), r.get('ac_f', '')),
               r.get('type', ''),
               r.get('load_current', ''),
               r.get('vmax') if r.get('vmax') is not None else '',
               r.get('vmax_pre') if r.get('vmax_pre') is not None else '',
               '是' if r.get('triggered') else '否',
               r.get('screenshot') or '', r.get('timestamp', '')]
        pvds_rows.append(row)
    # 截图列仅超链接(完整图在'截图附件'Sheet), 不内嵌缩略图
    write_sheet(ws6, pvds_headers, pvds_rows, shot_label_fn=lambda r, i: '原边Vds #%d' % (i + 1), embed_thumb=False, source_records=pvds_records)

    # ---- 副边 Vds (对标原边: 精简列 + 截图仅超链接, 完整图在'截图附件'Sheet) ----
    ws7 = wb.create_sheet('副边Vds')
    svds_headers = ['#', 'AC档', '类型', '负载电流(A)', 'Vds(V)', '预扫描(V)', '触发', '截图', '时间']
    svds_rows = []
    for index, r in enumerate(svds_records, 1):
        row = [index,
               '%sV/%sHz' % (r.get('ac_v', ''), r.get('ac_f', '')),
               r.get('type', ''),
               r.get('load_current', ''),
               r.get('vmax') if r.get('vmax') is not None else '',
               r.get('vmax_pre') if r.get('vmax_pre') is not None else '',
               '是' if r.get('triggered') else '否',
               r.get('screenshot') or '', r.get('timestamp', '')]
        svds_rows.append(row)
    # 截图列仅超链接(完整图在'截图附件'Sheet), 不内嵌缩略图
    write_sheet(ws7, svds_headers, svds_rows, shot_label_fn=lambda r, i: '副边Vds #%d' % (i + 1), embed_thumb=False, source_records=svds_records)

    # ---- ZVS 波形 ----
    ws8 = wb.create_sheet('ZVS波形')
    zvs_has_pd = any(r.get('pd_v') is not None for r in zvs_records)
    zvs_headers = ['#', '模式', 'AC电压(V)', 'AC频率(Hz)', '备注']
    if zvs_has_pd: zvs_headers.append('输出档位(V)')
    zvs_headers.extend(['类型', '负载电流(A)', '原边Vds MAX(V)', '副边整流Vds MAX(V)', '副边整流Vgs MAX(V)', '截图', '时间'])
    zvs_rows = []
    for index, r in enumerate(zvs_records, 1):
        row = [index, protocol_label(r) or r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', ''), r.get('note', '')]
        if zvs_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([r.get('type', ''), r.get('load_current', ''),
                     r.get('ch1_vmax') if r.get('ch1_vmax') is not None else '',
                     r.get('ch2_vmax') if r.get('ch2_vmax') is not None else '',
                     r.get('ch3_vmax') if r.get('ch3_vmax') is not None else '',
                     r.get('screenshot') or '', r.get('timestamp', '')])
        zvs_rows.append(row)
    write_sheet(ws8, zvs_headers, zvs_rows, shot_label_fn=lambda r, i: 'ZVS #%d' % (i + 1), source_records=zvs_records)

    # ---- CS 波形 ----
    ws9 = wb.create_sheet('CS波形')
    cs_has_pd = any(r.get('pd_v') is not None for r in cs_records)
    cs_headers = ['#', '模式', 'AC电压(V)', 'AC频率(Hz)']
    if cs_has_pd: cs_headers.append('输出档位(V)')
    cs_headers.extend(['类型', '负载电流(A)', '档位(V/div)', 'MAX(V)', '截图', '时间'])
    cs_rows = []
    for index, r in enumerate(cs_records, 1):
        row = [index, protocol_label(r) or r.get('mode', ''), r.get('ac_v', ''), r.get('ac_f', '')]
        if cs_has_pd: row.append(r.get('pd_v') if r.get('pd_v') is not None else '')
        row.extend([r.get('type', ''), r.get('load_current', ''),
                     r.get('scale', ''),
                     r.get('vmax') if r.get('vmax') is not None else '',
                     r.get('screenshot') or '', r.get('timestamp', '')])
        cs_rows.append(row)
    write_sheet(ws9, cs_headers, cs_rows, shot_label_fn=lambda r, i: 'CS #%d' % (i + 1), source_records=cs_records)

    # ---- 自由组合测试 ----
    def _fmt_kv(d):
        if not isinstance(d, dict) or not d:
            return ''
        parts = []
        for k, v in d.items():
            if isinstance(v, float):
                parts.append('%s=%.4g' % (k, v))
            elif v is None:
                parts.append('%s=-' % k)
            else:
                parts.append('%s=%s' % (k, v))
        return ', '.join(parts)
    ws10 = wb.create_sheet('自由组合')
    fc_headers = ['#', '步骤', '标签', '仪器', '动作', '参数', '读数', '有效', '截图', '时间']
    fc_identity_keys = ('case_type', 'case_id', 'canonical_n')
    fc_has_identity = any(any(key in r for key in fc_identity_keys) for r in freecombo_records)
    if fc_has_identity:
        fc_headers.extend(['用例类型', '用例ID', '原始编号'])
    fc_rows = []
    for index, r in enumerate(freecombo_records, 1):
        row = [
            index, r.get('case_index', r.get('step_idx', '')),
            r.get('case_label', r.get('label', '')),
            r.get('instrument', ''), r.get('action', ''),
            _fmt_kv(r.get('params')), _fmt_kv(r.get('readings')),
            '是' if r.get('valid') else '否',
            r.get('screenshot') or '', r.get('timestamp', ''),
        ]
        if fc_has_identity:
            row.extend(r.get(key, '') for key in fc_identity_keys)
        fc_rows.append(row)
    write_sheet(ws10, fc_headers, fc_rows, shot_label_fn=lambda r, i: '自由组合 #%d' % (i + 1), embed_thumb=False)

    ws_cp = wb.create_sheet('恒功率扫描')
    cp_headers = ['#', 'AC电压(V)', 'AC频率(Hz)', '设定电流(A)',
                  '输出电压(V)', '输出电流(A)', '输出功率(W)', '掉电', '时间']
    cp_rows = [[index, r.get('ac_v'), r.get('ac_f'), r.get('cur'),
                r.get('vout'), r.get('iout'), r.get('power'),
                '是' if r.get('dropout') else '否', r.get('timestamp', '')]
               for index, r in enumerate(cpscan_records, 1)]
    write_sheet(ws_cp, cp_headers, cp_rows)

    ws_aging = wb.create_sheet('老化温度曲线')
    channel_count = max((len(r.get('temps') or []) for r in aging_records), default=8)
    names = next((r.get('names') for r in aging_records if r.get('names')), [])
    age_headers = ['#', '时间', '累计时间(s)', '阶段', '工况', 'AC电压(V)',
                   'AC频率(Hz)', '输出电压(V)', '输出电流(A)']
    age_headers += [(names[i] if i < len(names) else 'CH%d' % (i + 1)) + '(°C)'
                    for i in range(channel_count)]
    age_rows = []
    for index, r in enumerate(aging_records, 1):
        temperatures = list(r.get('temps') or [])
        age_rows.append([index, r.get('ts', r.get('timestamp', '')), r.get('elapsed'),
                         r.get('stage'), r.get('point'), r.get('ac_v'), r.get('ac_f'),
                         r.get('vout'), r.get('iout')]
                        + temperatures + [None] * (channel_count - len(temperatures)))
    write_sheet(ws_aging, age_headers, age_rows)

    # Protection records retain unknown values rather than inventing zeroes.
    def protection_sheet(title, kind, fields):
        sheet = wb.create_sheet(title)
        source = records.get(kind, [])
        boolean_fields = {'protected', 'recovered', 'passed', 'valid',
                          'brown_in_pass', 'brown_out_pass'}
        rows = []
        for index, record in enumerate(source, 1):
            row = [index]
            for key, _ in fields:
                value = record.get(key)
                if key in boolean_fields:
                    value = '是' if value is True else '否' if value is False else None
                row.append(value)
            rows.append(row)
        def shot_label(_row, index):
            record = source[index]
            return '%s V / %s Hz · %s' % (record.get('ac_v'), record.get('ac_f'),
                                           record.get('pre_short_load') or '输出短路')

        write_sheet(sheet, ['#'] + [label for _, label in fields], rows,
                    shot_label_fn=shot_label if kind == 'short_power' else None)
        sheet.freeze_panes = 'B2'
        sheet.auto_filter.ref = sheet.dimensions
        sheet.row_dimensions[1].height = 42
        for index, record in enumerate(source, 2):
            if record.get('n') is not None:
                sheet.cell(index, 1).comment = Comment('原记录号：%s' % record['n'], 'PowerTest')
            reason = str(record.get('quality_reason') or '')
            dimension = sheet.row_dimensions[index]
            dimension.height = max(dimension.height or 0, 30, 15 * (len(reason) // 30 + 1))
            for cell in sheet[index]:
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            for column, (key, _) in enumerate(fields, 2):
                if key in ('brown_in_v', 'brown_out_v'):
                    sheet.cell(index, column).number_format = '0.0'
        return sheet

    common = [('protocol', '协议'), ('rated_voltage', '额定电压(V)'),
              ('rated_current', '额定电流(A)'), ('rated_power_w', '额定功率(W)')]
    ending = [('passed', '通过'), ('valid', '有效'), ('quality_reason', '错误/质量原因'),
              ('duration', '耗时(s)'), ('timestamp', '时间'), ('timestamp_epoch', '时间戳')]
    protection_sheet('输出短路测试', 'short_power', common + [
        ('ac_v', 'AC电压(V)'), ('ac_f', 'AC频率(Hz)'), ('pin_avg_w', '平均输入功率(W)'),
        ('integration_s', '积分时间(s)'), ('protected', '保护生效'), ('recovered', '已恢复'),
        ('pre_short_load', '工况'), ('vds_peak_v', '原边Vds峰值(V)'), ('screenshot', '截图')
    ] + ending)
    protection_sheet('输入欠压保护', 'brown', common + [
        ('brown_in_v', 'Brown-in(V)'), ('brown_out_v', 'Brown-out(V)'),
        ('brown_in_pass', 'Brown-in通过'), ('brown_out_pass', 'Brown-out通过'),
        ('bus_voltage_v', 'PFC母线模型(V)'), ('capacitance_uf', '模型电容(μF)'),
        ('load_ratio', '负载比例')
    ] + ending)
    if test_type == 'harmonics' or 'harmonics' in records:
        harmonics_records = ordered_test_records(records.get('harmonics', []), 'harmonics')
        fields = HARMONICS_SETTINGS + HARMONICS_METRICS
        settings = {key for key, _ in HARMONICS_SETTINGS}
        summaries = []
        detail = []
        for index, record in enumerate(harmonics_records, 1):
            valid = record.get('valid')
            values = [record.get(key) if key in settings or valid is True else None
                      for key, _ in fields]
            validity = '有效' if valid is True else '无效' if valid is False else '未标记'
            summaries.append([index, record.get('n'), *values, validity, record.get('quality_reason'),
                              record.get('timestamp'), record.get('timestamp_epoch')])
            detail.extend((index, *harmonic) for harmonic in spectrum_rows(record))

        summary_sheet = wb.create_sheet(_TYPE_SHEET_MAP['harmonics'])
        write_sheet(summary_sheet, ['序号', '原记录号', *[label for _, label in fields],
                                    '质量', '质量原因', '时间', '时间戳'], summaries)
        summary_sheet.freeze_panes = 'C2'
        summary_sheet.auto_filter.ref = summary_sheet.dimensions
        detail_sheet = wb.create_sheet(HARMONICS_DETAIL_TITLE)
        write_sheet(detail_sheet, ['测点序号', *HARMONICS_DETAIL_HEADERS], detail)
        detail_sheet.freeze_panes = 'C2'
        detail_sheet.auto_filter.ref = detail_sheet.dimensions

    trace_rows = []
    for index, record in enumerate(records.get('brown', []), 1):
        for step in record.get('trace') or []:
            trace_rows.append([index, record.get('n')] + [step.get(key) for key in
                ('phase', 'ac_set_v', 'ac_measured_v', 'vout', 'wait_s')])
    if trace_rows:
        trace_sheet = wb.create_sheet('欠压扫描明细')
        write_sheet(trace_sheet, ['主表行号', '原记录号', '阶段', 'AC设定(V)',
                                 'AC实测(V)', '输出电压(V)', '等待(s)'], trace_rows)
        trace_sheet.freeze_panes = 'C2'

    # Visible numbers describe the sorted row position. Keep the immutable
    # snapshot identity available for report references without adding a column.
    for sheet, source_rows in ((ws1, eff_records), (ws2, ripple_records),
                               (ws3, dynamic_records), (ws4, ocp_records),
                               (ws5, short_records), (ws6, pvds_records),
                               (ws7, svds_records), (ws8, zvs_records),
                               (ws9, cs_records), (ws10, freecombo_records),
                               (ws_cp, cpscan_records), (ws_aging, aging_records)):
        for index, record in enumerate(source_rows, 2):
            if record.get('n') is not None:
                sheet.cell(index, 1).comment = Comment('原记录号：%s' % record['n'], 'PowerTest')

    # 注意: 不能设为 hidden — Excel 的 HYPERLINK 公式无法跳转到隐藏 Sheet,
    # 会报"引用无效"。保持可见即可。
    # 把"截图附件"移到工作簿最后, 不影响前面 9 个数据 Sheet 的浏览。
    wb.move_sheet(ws_shots, offset=len(wb._sheets) - 1 - wb._sheets.index(ws_shots))

    # 单类型导出: 移除非目标数据 Sheet (截图附件保留)。
    # 修复161: 效率图表的数据源 '_chart_data' 必须保留 — 此前被一并删除,
    # LineChart 的 Reference 悬空, Excel/WPS 打开时图表不渲染 (用户看到"有效据无图")。
    # 仅目标为效率且图表存在时保留; 其它类型单类型导出不误保留。
    if test_type and _single_keep:
        _keep_sheets = {_single_keep, '截图附件'}
        if test_type == 'brown':
            _keep_sheets.add('欠压扫描明细')
        if test_type == 'harmonics':
            _keep_sheets.add(HARMONICS_DETAIL_TITLE)
        if _single_keep == '效率测试' and ws1._charts:
            _keep_sheets.add('_chart_data')
        for ws in list(wb.worksheets):
            if ws.title not in _keep_sheets:
                wb.remove(ws)
    return wb, image_map

