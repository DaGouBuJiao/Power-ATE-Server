/* Offline read-only spreadsheet adapter. See vendor/SHEET-NOTICE.txt. */
(function (root) {
  'use strict';
  const LIMITS = Object.freeze({ bytes: 64 * 1024 * 1024, rows: 10000, cols: 512, cells: 300000, sheets: 64,
    inflatedBytes: 256 * 1024 * 1024, imageBytes: 16 * 1024 * 1024, allImageBytes: 32 * 1024 * 1024, drawings: 2000 });
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  function fail(message, code) { const e = new Error(message); e.code = code || 'SHEET_PARSE'; return e; }
  function aborted(signal) { if (signal && signal.aborted) throw fail('已取消打开表格', 'ABORTED'); }
  function asBytes(input) {
    if (input instanceof ArrayBuffer) return new Uint8Array(input);
    if (ArrayBuffer.isView(input)) return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
    throw fail('表格数据无效', 'SHEET_INPUT');
  }
  function textDecode(bytes) {
    if (bytes[0] === 255 && bytes[1] === 254) return new TextDecoder('utf-16le').decode(bytes.subarray(2));
    if (bytes[0] === 254 && bytes[1] === 255) return new TextDecoder('utf-16be').decode(bytes.subarray(2));
    try { return new TextDecoder('utf-8', { fatal: true }).decode(bytes).replace(/^\uFEFF/, ''); }
    catch (_) { return new TextDecoder('gb18030').decode(bytes); }
  }
  function warn(list, message) { if (!list.includes(message)) list.push(message); }
  function num(v, fallback) { const n = Number(v); return Number.isFinite(n) ? n : fallback; }
  function bounded(v, lo, hi, fallback) { return Math.max(lo, Math.min(hi, num(v, fallback))); }
  function decodeEntities(value) {
    return String(value).replace(/&(#x[0-9a-fA-F]+|#\d+|amp|lt|gt|quot|apos);/g, function (_, q) {
      if (q[0] === '#') {
        const n = q[1] === 'x' ? parseInt(q.slice(2), 16) : parseInt(q.slice(1), 10);
        return n > 0 && n <= 0x10ffff && !(n >= 0xd800 && n <= 0xdfff) ? String.fromCodePoint(n) : '\uFFFD';
      }
      return { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" }[q];
    });
  }
  function attrs(raw) {
    const out = Object.create(null), re = /([^\s=<>\/]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;
    let m; while ((m = re.exec(raw))) out[m[1]] = decodeEntities(m[2] === undefined ? m[3] : m[2]);
    return out;
  }
  function attr(node, name) {
    if (!node) return undefined;
    if (own(node.attrs, name)) return node.attrs[name];
    const key = Object.keys(node.attrs).find(k => k.split(':').pop() === name);
    return key === undefined ? undefined : node.attrs[key];
  }
  /* Small inert XML data reader: no DOM, DTD, entity expansion or external resources. */
  function xml(source) {
    if (/<!DOCTYPE|<!ENTITY/i.test(source)) throw fail('表格 XML 不支持文档类型或实体声明', 'SHEET_XML');
    const top = { name: '', attrs: {}, children: [], text: '' }, stack = [top];
    const re = /<!--[\s\S]*?-->|<\?[\s\S]*?\?>|<!\[CDATA\[[\s\S]*?\]\]>|<\/?(?:"[^"]*"|'[^']*'|[^'">])*>|[^<]+/g;
    let m, nodes = 0;
    while ((m = re.exec(source))) {
      const token = m[0], current = stack[stack.length - 1];
      if (token.startsWith('<!--') || token.startsWith('<?')) continue;
      if (token.startsWith('<![CDATA[')) { current.text += token.slice(9, -3); continue; }
      if (token.startsWith('</')) {
        if (stack.length === 1 || token.slice(2, -1).trim().split(':').pop() !== current.name) throw fail('表格 XML 结构错误', 'SHEET_XML');
        stack.pop(); continue;
      }
      if (token[0] === '<') {
        if (++nodes > 250000 || stack.length > 64 || token.startsWith('<!')) throw fail('表格 XML 结构过于复杂', 'SHEET_XML');
        const q = /^<([^\s\/>]+)/.exec(token); if (!q) throw fail('表格 XML 无效', 'SHEET_XML');
        const node = { name: q[1].split(':').pop(), attrs: attrs(token.slice(q[0].length)), children: [], text: '' };
        current.children.push(node); if (!/\/\s*>$/.test(token)) stack.push(node);
      } else current.text += decodeEntities(token);
    }
    if (stack.length !== 1) throw fail('表格 XML 未完整结束', 'SHEET_XML');
    return top;
  }
  function child(n, name) { return n && n.children.find(c => c.name === name); }
  function children(n, name) { return n ? n.children.filter(c => c.name === name) : []; }
  function all(n, name, out) { out = out || []; if (!n) return out; for (const c of n.children) { if (c.name === name) out.push(c); all(c, name, out); } return out; }
  function first(n, name) { if (!n) return undefined; for (const c of n.children) { if (c.name === name) return c; const x = first(c, name); if (x) return x; } }
  function resolve(base, target) {
    if (!target || /[\u0000-\u001f\\?#]|^[a-z][a-z0-9+.-]*:/i.test(target)) return null;
    const parts = target.startsWith('/') ? [] : base.split('/').slice(0, -1);
    for (const p of target.split('/')) { if (!p || p === '.') continue; if (p === '..') { if (!parts.length) return null; parts.pop(); } else parts.push(p); }
    return parts.join('/');
  }
  function fileBytes(wb, path) {
    const f = wb.files && wb.files[path]; if (!f) return null;
    const b = f.content || (typeof f.asUint8Array === 'function' && f.asUint8Array());
    return b ? asBytes(b) : null;
  }
  function fileText(wb, path) { const b = fileBytes(wb, path); return b ? textDecode(b) : ''; }
  function relationships(wb, owner) {
    const map = Object.create(null), path = owner.replace(/([^/]+)$/, '_rels/$1.rels'), source = fileText(wb, path);
    if (!source) return map;
    for (const r of all(xml(source), 'Relationship')) {
      if (attr(r, 'TargetMode') === 'External') continue;
      const p = resolve(owner, attr(r, 'Target')); if (p) map[attr(r, 'Id')] = p;
    }
    return map;
  }
  function zipPreflight(bytes) {
    if (bytes[0] !== 80 || bytes[1] !== 75) return;
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let end = -1; for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65557); --i) if (view.getUint32(i, true) === 0x06054b50) { end = i; break; }
    if (end < 0) throw fail('表格 ZIP 目录不完整', 'SHEET_ZIP');
    const count = view.getUint16(end + 10, true), offset = view.getUint32(end + 16, true);
    if (count === 65535 || count > 12000 || offset > bytes.length) throw fail('表格 ZIP 目录超出支持范围', 'SHEET_LIMIT');
    let pos = offset, total = 0;
    for (let i = 0; i < count; ++i) {
      if (pos + 46 > bytes.length || view.getUint32(pos, true) !== 0x02014b50) throw fail('表格 ZIP 目录错误', 'SHEET_ZIP');
      if (view.getUint16(pos + 8, true) & 1) throw fail('请先解除表格文件的密码保护', 'SHEET_ENCRYPTED');
      const size = view.getUint32(pos + 24, true); total += size;
      if (size === 0xffffffff || total > LIMITS.inflatedBytes) throw fail('表格解压后内容过大', 'SHEET_LIMIT');
      pos += 46 + view.getUint16(pos + 28, true) + view.getUint16(pos + 30, true) + view.getUint16(pos + 32, true);
    }
  }
  const palette = ['000000','FFFFFF','FF0000','00FF00','0000FF','FFFF00','FF00FF','00FFFF','000000','FFFFFF','FF0000','00FF00','0000FF','FFFF00','FF00FF','00FFFF','800000','008000','000080','808000','800080','008080','C0C0C0','808080','9999FF','993366','FFFFCC','CCFFFF','660066','FF8080','0066CC','CCCCCC','000080','FF00FF','FFFF00','00FFFF','800080','800000','008080','0000FF','00CCFF','CCFFFF','CCFFCC','FFFF99','99CCFF','FF99CC','CC99FF','FFCC99','3366FF','33CCCC','99CC00','FFCC00','FF9900','FF6600','666699','969696','003366','339966','003300','333300','993300','993366','333399','333333'];
  function color(node, theme) {
    if (!node) return undefined;
    let s = attr(node, 'rgb');
    if (!s && attr(node, 'indexed') !== undefined) s = palette[num(attr(node, 'indexed'), -1)];
    if (!s && attr(node, 'theme') !== undefined) s = theme[num(attr(node, 'theme'), -1)];
    if (!s && attr(node, 'auto') === '1') s = '000000';
    if (!s || !/^(?:[0-9a-f]{6}|[0-9a-f]{8})$/i.test(s)) return undefined;
    s = s.slice(-6); const tint = bounded(attr(node, 'tint'), -1, 1, 0);
    if (tint) s = [0, 2, 4].map(i => { const n = parseInt(s.slice(i, i + 2), 16); return Math.round(tint < 0 ? n * (1 + tint) : n * (1 - tint) + 255 * tint).toString(16).padStart(2, '0'); }).join('');
    return '#' + s.toUpperCase();
  }
  function themeTable(wb) {
    const themeRoot = xml(fileText(wb, 'xl/theme/theme1.xml'));
    const scheme = first(themeRoot, 'clrScheme'), byName = Object.create(null);
    if (scheme) for (const e of scheme.children) { const c = e.children[0]; byName[e.name] = c && (attr(c, 'lastClr') || attr(c, 'val')); }
    const names = ['lt1','dk1','lt2','dk2','accent1','accent2','accent3','accent4','accent5','accent6','hlink','folHlink'];
    const defaults = ['FFFFFF','000000','E7E6E6','44546A','4472C4','ED7D31','A5A5A5','FFC000','5B9BD5','70AD47','0563C1','954F72'];
    names.forEach((name, index) => { if (!byName[name]) byName[name] = defaults[index]; });
    return { colors: names.map(name => byName[name]), scheme: byName };
  }
  function styleTable(wb) {
    const raw = fileText(wb, 'xl/styles.xml'); if (!raw) return [];
    const tree = xml(raw), theme = themeTable(wb).colors;
    const fonts = children(first(tree, 'fonts'), 'font'), fills = children(first(tree, 'fills'), 'fill'), borders = children(first(tree, 'borders'), 'border');
    const bases = children(first(tree, 'cellStyleXfs'), 'xf');
    return children(first(tree, 'cellXfs'), 'xf').map(xf => {
      const base = bases[num(attr(xf, 'xfId'), 0)], s = {}, f = fonts[num(attr(xf, 'fontId'), num(attr(base, 'fontId'), 0))];
      if (f) {
        const b = child(f, 'b'), i = child(f, 'i'), c = color(child(f, 'color'), theme);
        if (b && attr(b, 'val') !== '0') s.bold = true;
        if (i && attr(i, 'val') !== '0') s.italic = true;
        if (c) s.color = c;
        const size = num(attr(child(f, 'sz'), 'val'), 0); if (size > 0) s.fontSize = bounded(size * 4 / 3, 8, 96, 16);
      }
      const fill = fills[num(attr(xf, 'fillId'), num(attr(base, 'fillId'), 0))], pattern = child(fill, 'patternFill');
      if (pattern && attr(pattern, 'patternType') === 'solid') { const c = color(child(pattern, 'fgColor'), theme); if (c) s.background = c; }
      const a = child(xf, 'alignment') || child(base, 'alignment');
      if (a) {
        const h = attr(a, 'horizontal'), v = attr(a, 'vertical');
        if (['left','right','center','justify'].includes(h)) s.align = h;
        if (['top','bottom','center'].includes(v)) s.verticalAlign = v === 'center' ? 'middle' : v;
        if (attr(a, 'wrapText') === '1') s.wrap = true;
      }
      const border = borders[num(attr(xf, 'borderId'), num(attr(base, 'borderId'), 0))], edges = {};
      if (border) for (const side of ['top','right','bottom','left']) {
        const e = child(border, side), kind = attr(e, 'style'); if (!kind || kind === 'none') continue;
        edges[side] = { style: /dot/i.test(kind) ? 'dotted' : /dash/i.test(kind) ? 'dashed' : 'solid', width: /medium|thick|double/i.test(kind) ? 2 : 1, color: color(child(e, 'color'), theme) || '#707070' };
      }
      if (Object.keys(edges).length) s.borders = edges;
      return s;
    });
  }
  function cellMetadata(source) {
    if (/<!DOCTYPE|<!ENTITY/i.test(source)) throw fail('表格 XML 包含不支持的声明', 'SHEET_XML');
    const indices = Object.create(null), formulaCache = Object.create(null);
    const re = /<(?:[\w.-]+:)?c\b((?:"[^"]*"|'[^']*'|[^'">])*)(?:\/>|>([\s\S]*?)<\/(?:[\w.-]+:)?c\s*>)/g; let m;
    while ((m = re.exec(source))) {
      const a = attrs(m[1]); if (!a.r) continue;
      if (a.s !== undefined) indices[a.r] = num(a.s, 0);
      if (m[2] && /<(?:\w+:)?f\b/.test(m[2])) formulaCache[a.r] = /<(?:\w+:)?v\b[^>]*>[\s\S]*?<\/(?:\w+:)?v\s*>|<(?:\w+:)?v\s*\/>/.test(m[2]);
    }
    return { indices, formulaCache };
  }
  function base64(bytes) {
    let s = ''; for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
    return btoa(s);
  }
  function imageMime(bytes) {
    if (bytes.length >= 24 && bytes[0] === 137 && bytes[1] === 80 && bytes[2] === 78 && bytes[3] === 71 && bytes[4] === 13 && bytes[5] === 10 && bytes[6] === 26 && bytes[7] === 10) return 'image/png';
    if (bytes.length >= 4 && bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255) return 'image/jpeg';
    return null;
  }
  function axisPosition(index, offset, values, fallback) { let p = offset; for (let i = 0; i < index; ++i) p += values[i] === undefined ? fallback : values[i]; return p; }
  function anchorPoint(node) {
    return { col: Math.max(0, Math.floor(num(child(node, 'col') && child(node, 'col').text, 0))), row: Math.max(0, Math.floor(num(child(node, 'row') && child(node, 'row').text, 0))),
      offsetX: num(child(node, 'colOff') && child(node, 'colOff').text, 0) / 9525, offsetY: num(child(node, 'rowOff') && child(node, 'rowOff').text, 0) / 9525 };
  }
  function sheetImages(wb, sheetPath, sheetSource, sheet, warnings, budget) {
    const rel = relationships(wb, sheetPath), drawing = /<(?:\w+:)?drawing\b([^>]*)\/?\s*>/.exec(sheetSource);
    const oleIds = new Set(), oleRe = /<(?:\w+:)?oleObject\b([^>]*)>/g; let ole;
    while ((ole = oleRe.exec(sheetSource))) { const a = attrs(ole[1]); oleIds.add(a.shapeId || a['r:id'] || JSON.stringify(a)); }
    const oleCount = oleIds.size;
    if (oleCount) warn(warnings, sheet.name + '：' + oleCount + ' 个 OLE/EMF 对象预览暂不显示，内嵌对象与控件不会运行');
    if (!drawing) return [];
    const a = attrs(drawing[1]), id = a['r:id'] || a.id, path = rel[id]; if (!path) return [];
    const source = fileText(wb, path); if (!source) return [];
    const tree = xml(source), media = relationships(wb, path), images = [];
    let omitted = 0;
    const anchors = root.PowerTestSheetDrawings.getAnchors(tree);
    for (let anchorIndex = 0; anchorIndex < anchors.length; ++anchorIndex) {
      const anchor = anchors[anchorIndex];
      const payload = root.PowerTestSheetDrawings.getPayloads(anchor).find(p => p.node.name === 'pic');
      const pic = payload && payload.node;
      if (!pic) continue;
      if (['1','true'].includes(attr(first(pic, 'cNvPr'), 'hidden'))) continue;
      const blip = first(pic, 'blip'), target = media[attr(blip, 'embed')], b = target && fileBytes(wb, target), mime = b && imageMime(b);
      if (!b || !mime || b.length > LIMITS.imageBytes || budget.bytes + b.length > LIMITS.allImageBytes) { ++omitted; continue; }
      const from = anchorPoint(child(anchor, 'from')), toNode = child(anchor, 'to'), to = toNode && anchorPoint(toNode);
      if (from.row >= LIMITS.rows || from.col >= LIMITS.cols || (to && (to.row >= LIMITS.rows || to.col >= LIMITS.cols))) { ++omitted; continue; }
      const pos = child(anchor, 'pos'), x0 = pos ? num(attr(pos, 'x'), 0) / 9525 : axisPosition(from.col, from.offsetX, sheet.colWidths, sheet.defaultColWidth);
      const y0 = pos ? num(attr(pos, 'y'), 0) / 9525 : axisPosition(from.row, from.offsetY, sheet.rowHeights, sheet.defaultRowHeight);
      const xf = first(pic, 'xfrm'), ext = child(xf, 'ext') || child(anchor, 'ext');
      const aw = to ? axisPosition(to.col, to.offsetX, sheet.colWidths, sheet.defaultColWidth) - x0 : num(attr(ext, 'cx'), 0) / 9525;
      const ah = to ? axisPosition(to.row, to.offsetY, sheet.rowHeights, sheet.defaultRowHeight) - y0 : num(attr(ext, 'cy'), 0) / 9525;
      const width = num(attr(ext, 'cx'), aw * 9525) / 9525, height = num(attr(ext, 'cy'), ah * 9525) / 9525;
      if (!(width > 0 && height > 0 && width <= 50000 && height <= 50000)) { ++omitted; continue; }
      const sr = first(pic, 'srcRect'), crop = { left: bounded(attr(sr, 'l'), 0, 99999, 0) / 100000, top: bounded(attr(sr, 't'), 0, 99999, 0) / 100000,
        right: bounded(attr(sr, 'r'), 0, 99999, 0) / 100000, bottom: bounded(attr(sr, 'b'), 0, 99999, 0) / 100000 };
      if (crop.left + crop.right >= 1 || crop.top + crop.bottom >= 1) { ++omitted; continue; }
      budget.bytes += b.length;
      images.push({ src: 'data:' + mime + ';base64,' + base64(b), row: from.row, col: from.col, offsetX: from.offsetX, offsetY: from.offsetY,
        x: x0 + (aw - width) / 2, y: y0 + (ah - height) / 2, width, height, rotation: num(attr(xf, 'rot'), 0) / 60000,
        flipH: ['1','true'].includes(attr(xf, 'flipH')), flipV: ['1','true'].includes(attr(xf, 'flipV')), crop,
        name: attr(first(pic, 'cNvPr'), 'name') || '图片', sourceAnchor: anchorIndex, z: anchorIndex * 1000 + payload.index });
      sheet.rowCount = Math.max(sheet.rowCount, (to ? to.row : from.row) + 1);
      sheet.colCount = Math.max(sheet.colCount, (to ? to.col : from.col) + 1);
    }
    if (omitted) warn(warnings, sheet.name + '：' + omitted + ' 张图片因格式或大小限制未显示（支持 PNG/JPEG）');
    return images;
  }
  function delimited(bytes, filename) {
    const source = textDecode(bytes), warnings = [], rows = []; let delimiter = /\.tsv$/i.test(filename) ? '\t' : ',';
    if (delimiter === ',') {
      let inQuotes = false, commas = 0, semicolons = 0;
      for (let i = 0; i < Math.min(source.length, 65536); ++i) {
        const c = source[i];
        if (c === '"') { if (inQuotes && source[i + 1] === '"') ++i; else inQuotes = !inQuotes; }
        else if (!inQuotes) { if (c === '\r' || c === '\n') break; if (c === ',') ++commas; if (c === ';') ++semicolons; }
      }
      if (semicolons > commas) delimiter = ';';
    }
    let row = [], value = '', quoted = false, afterQuote = false, count = 0, maxCols = 0, truncated = false, stopped = false;
    function putCell() { if (row.length < LIMITS.cols && count < LIMITS.cells) { row.push({ text: value, type: 's' }); ++count; } else truncated = true; value = ''; afterQuote = false; }
    function putRow() { putCell(); maxCols = Math.max(maxCols, row.length); rows.push(row); row = []; }
    for (let i = 0; i < source.length; ++i) {
      if (rows.length >= LIMITS.rows || count >= LIMITS.cells) { truncated = true; stopped = true; break; }
      const c = source[i];
      if (quoted) { if (c === '"') { if (source[i + 1] === '"') { value += '"'; ++i; } else { quoted = false; afterQuote = true; } } else value += c; }
      else if (c === '"' && value === '' && !afterQuote) quoted = true;
      else if (c === delimiter) putCell();
      else if (c === '\r' || c === '\n') { if (c === '\r' && source[i + 1] === '\n') ++i; putRow(); }
      else value += c;
    }
    if (stopped) { if (row.length && rows.length < LIMITS.rows) { maxCols = Math.max(maxCols, row.length); rows.push(row); } }
    else if (value.length || row.length || afterQuote || (source.length && !/[\r\n]$/.test(source))) putRow();
    if (quoted) warn(warnings, '文本表格存在未闭合引号，已按可读取内容显示');
    if (truncated) warn(warnings, '表格较大，预览最多显示 ' + LIMITS.rows + ' 行、' + LIMITS.cols + ' 列、' + LIMITS.cells + ' 个单元格');
    const sheet = { name: filename.replace(/\.[^.]+$/, '') || '表格', rows, colWidths: [], rowHeights: [], merges: [], images: [], drawings: [], hidden: false,
      defaultColWidth: 120, defaultRowHeight: 26, rowCount: Math.max(1, rows.length), colCount: Math.max(1, maxCols) };
    sheet.range = { r0: 0, c0: 0, r1: sheet.rowCount - 1, c1: sheet.colCount - 1 };
    return { sheets: [sheet], warnings, counts: { sheets: 1, cells: count, images: 0, formulas: 0, truncated }, format: 'text' };
  }
  function parseLocal(input, filename) {
    const bytes = asBytes(input), extension = (String(filename).match(/\.([^.]+)$/) || [,''])[1].toLowerCase();
    if (!bytes.length || bytes.length > LIMITS.bytes) throw fail('表格为空或超过 64 MB 预览限制', 'SHEET_LIMIT');
    if (!['xlsx','xlsm','xls','csv','tsv'].includes(extension)) throw fail('暂不支持此表格格式', 'SHEET_FORMAT');
    if (extension === 'csv' || extension === 'tsv') return delimited(bytes, filename);
    if (!root.XLSX || root.XLSX.version !== '0.20.3') throw fail('离线表格引擎尚未就绪', 'SHEET_ENGINE');
    if (!root.PowerTestSheetDrawings || !root.PowerTestSheetShapes || !root.PowerTestSheetCharts) throw fail('离线绘图组件尚未就绪', 'SHEET_ENGINE');
    zipPreflight(bytes);
    const wb = root.XLSX.read(bytes, { type: 'array', cellText: true, cellStyles: true, cellFormula: true, cellHTML: false,
      cellDates: false, bookVBA: false, bookFiles: true, sheetStubs: true, sheetRows: LIMITS.rows + 1, dense: false });
    if (!wb || !wb.SheetNames || !wb.SheetNames.length) throw fail('未找到可读取的工作表', 'SHEET_EMPTY');
    const warnings = [], styles = styleTable(wb), theme = themeTable(wb), sheets = [], budget = { bytes: 0 },
      counts = { sheets: 0, cells: 0, images: 0, drawings: 0, shapes: 0, charts: 0, formulas: 0, truncated: false };
    const wbSource = fileText(wb, 'xl/workbook.xml'), wbNodes = wbSource ? all(xml(wbSource), 'sheet') : [], wbRels = relationships(wb, 'xl/workbook.xml');
    const metadata = new Map(), sheetPaths = new Map();
    wb.SheetNames.forEach((name, index) => sheetPaths.set(name, wbRels[attr(wbNodes[index], 'id')] || 'xl/worksheets/sheet' + (index + 1) + '.xml'));
    function getMetadata(name, source) {
      if (!metadata.has(name)) metadata.set(name, cellMetadata(source === undefined ? fileText(wb, sheetPaths.get(name)) : source));
      return metadata.get(name);
    }
    function savedCell(name, address, display) {
      const actual = wb.SheetNames.find(value => value.toLowerCase() === String(name).toLowerCase());
      if (!actual || !/^\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}$/i.test(String(address))) return null;
      address = String(address).replace(/\$/g, '').toUpperCase();
      const cell = wb.Sheets[actual] && wb.Sheets[actual][address];
      if (!cell || cell.t === 'e' || !own(cell, 'v') || cell.v === undefined || cell.v === null) return null;
      const meta = getMetadata(actual);
      if (cell.f && own(meta.formulaCache, address) && !meta.formulaCache[address]) return null;
      return display && cell.w !== undefined ? String(cell.w) : cell.v;
    }
    if (wb.SheetNames.length > LIMITS.sheets) { counts.truncated = true; warn(warnings, '工作表较多，仅预览前 ' + LIMITS.sheets + ' 张'); }
    for (let si = 0; si < Math.min(wb.SheetNames.length, LIMITS.sheets); ++si) {
      const name = wb.SheetNames[si], ws = wb.Sheets[name] || {}, info = wbNodes[si], path = wbRels[attr(info, 'id')] || 'xl/worksheets/sheet' + (si + 1) + '.xml';
      const source = fileText(wb, path), meta = getMetadata(name, source), indices = meta.indices;
      let range = { s: { r: 0, c: 0 }, e: { r: 0, c: 0 } }; try { if (ws['!ref']) range = root.XLSX.utils.decode_range(ws['!ref']); } catch (_) { warn(warnings, name + '：工作表范围无效'); }
      const sheet = { name, rows: [], colWidths: [], rowHeights: [], merges: [], images: [], drawings: [],
        hidden: !!(wb.Workbook && wb.Workbook.Sheets && wb.Workbook.Sheets[si] && wb.Workbook.Sheets[si].Hidden),
        defaultColWidth: 80, defaultRowHeight: 20, rowCount: Math.min(LIMITS.rows, Math.max(1, range.e.r + 1)), colCount: Math.min(LIMITS.cols, Math.max(1, range.e.c + 1)) };
      if (range.e.r >= LIMITS.rows || range.e.c >= LIMITS.cols || ws['!fullref']) counts.truncated = true;
      const fmt = source && /<(?:\w+:)?sheetFormatPr\b([^>]*)>/.exec(source), format = fmt ? attrs(fmt[1]) : {};
      if (format.defaultColWidth) sheet.defaultColWidth = bounded(num(format.defaultColWidth, 10) * 7 + 5, 8, 1200, 80);
      if (format.defaultRowHeight) sheet.defaultRowHeight = bounded(num(format.defaultRowHeight, 15) * 4 / 3, 8, 1000, 20);
      (ws['!cols'] || []).slice(0, LIMITS.cols).forEach((c, i) => { if (c) sheet.colWidths[i] = c.hidden ? 0 : bounded(c.wpx === undefined ? num(c.wch, num(c.width, 10)) * 7 + 5 : c.wpx, 1, 1200, sheet.defaultColWidth); });
      (ws['!rows'] || []).slice(0, LIMITS.rows).forEach((r, i) => { if (r) sheet.rowHeights[i] = r.hidden ? 0 : bounded(r.hpx === undefined ? num(r.hpt, 15) * 4 / 3 : r.hpx, 1, 1000, sheet.defaultRowHeight); });
      if (source) {
        const rowRe = /<(?:\w+:)?row\b([^>]*)>/g; let match;
        while ((match = rowRe.exec(source))) {
          const a = attrs(match[1]), r = num(a.r, 0) - 1; if (r < 0 || r >= LIMITS.rows) continue;
          if (a.hidden === '1') sheet.rowHeights[r] = 0;
          else if (a.ht !== undefined) sheet.rowHeights[r] = bounded(num(a.ht, 15) * 4 / 3, 1, 1000, sheet.defaultRowHeight);
        }
      }
      for (const address of Object.keys(ws)) {
        if (address[0] === '!' || !/^[A-Z]+[1-9][0-9]*$/.test(address)) continue;
        const rc = root.XLSX.utils.decode_cell(address), c = ws[address];
        if (rc.r >= LIMITS.rows || rc.c >= LIMITS.cols || counts.cells >= LIMITS.cells) { counts.truncated = true; continue; }
        if (!c) continue;
        const cached = own(c, 'v') && c.v !== undefined && c.v !== null && !(c.f && own(meta.formulaCache, address) && !meta.formulaCache[address]);
        if (c.f) { ++counts.formulas; if (!cached) warn(warnings, '部分公式没有保存的计算结果，已留空；本机不会重新计算公式'); }
        const cell = { text: cached ? String(c.w === undefined ? c.v : c.w) : '', type: c.t || 'z' };
        if (styles[own(indices, address) ? indices[address] : 0]) cell.style = styles[own(indices, address) ? indices[address] : 0];
        else if (c.s && c.s.patternType === 'solid' && c.s.fgColor && /^[0-9A-Fa-f]{6,8}$/.test(c.s.fgColor.rgb || '')) cell.style = { background: '#' + c.s.fgColor.rgb.slice(-6) };
        if (!sheet.rows[rc.r]) sheet.rows[rc.r] = [];
        sheet.rows[rc.r][rc.c] = cell; ++counts.cells;
      }
      for (const m of ws['!merges'] || []) {
        if (m.s.r < 0 || m.s.c < 0 || m.e.r >= LIMITS.rows || m.e.c >= LIMITS.cols) { counts.truncated = true; continue; }
        sheet.merges.push({ r0: m.s.r, c0: m.s.c, r1: m.e.r, c1: m.e.c }); sheet.rowCount = Math.max(sheet.rowCount, m.e.r + 1); sheet.colCount = Math.max(sheet.colCount, m.e.c + 1);
      }
      sheet.images = source ? sheetImages(wb, path, source, sheet, warnings, budget) : [];
      if (source) {
        const drawing = root.PowerTestSheetDrawings.parse(path, source, sheet, {
          wb, xml, attr, child, children, first, all, num, bounded, color, fileText, fileBytes, relationships,
          theme: theme.colors, themeScheme: theme.scheme, limits: LIMITS, sheetName: name,
          getCell: (sheetName, address) => savedCell(sheetName, address, false),
          getCellText: (sheetName, address) => savedCell(sheetName, address, true),
          warnings, warn: message => warn(warnings, name + '：' + String(message))
        });
        sheet.drawings = drawing.drawings;
        sheet.drawingBounds = drawing.bounds;
        counts.drawings += sheet.drawings.length;
        counts.shapes += drawing.counts.shapes; counts.charts += drawing.counts.charts;
      }
      sheet.range = { r0: 0, c0: 0, r1: sheet.rowCount - 1, c1: sheet.colCount - 1 };
      counts.images += sheet.images.length; sheets.push(sheet);
    }
    counts.sheets = sheets.length;
    if (counts.formulas) warn(warnings, '公式显示文件保存时的结果，不重新计算');
    if ((wb.keys || []).some(k => /(?:^|\/)vbaProject\.bin$/i.test(k))) warn(warnings, '表格中的 VBA 宏不会运行');
    if ((wb.keys || []).some(k => /(?:^|\/)externalLinks\//i.test(k))) warn(warnings, '表格的外部数据链接不会连接或更新');
    if (extension === 'xls') warn(warnings, '旧版 XLS 显示保存的单元格值和基本布局；内嵌图片与完整字体样式暂不支持');
    if (counts.truncated) warn(warnings, '预览最多显示每张表 ' + LIMITS.rows + ' 行、' + LIMITS.cols + ' 列，整份文件 ' + LIMITS.cells + ' 个单元格');
    return { sheets, warnings, counts, format: extension };
  }
  function parse(input, filename, options) {
    options = options || {};
    let bytes;
    try { aborted(options.signal); bytes = asBytes(input); if (!bytes.length || bytes.length > LIMITS.bytes) throw fail('表格为空或超过 64 MB 预览限制', 'SHEET_LIMIT'); }
    catch (error) { return Promise.reject(error); }
    if (root.__POWERTEST_SHEET_WORKER__) return Promise.resolve().then(() => parseLocal(input, filename));
    return new Promise(function (resolvePromise, rejectPromise) {
      if (typeof Worker !== 'function') { rejectPromise(fail('当前环境无法启动离线表格解析，请重新打开应用', 'SHEET_WORKER_UNAVAILABLE')); return; }
      let worker, settled = false, bootTimer, parseTimer;
      const signal = options.signal;
      function cleanup() { clearTimeout(bootTimer); clearTimeout(parseTimer); if (worker) worker.terminate(); if (signal) signal.removeEventListener('abort', cancel); }
      function finish(error, value) { if (settled) return; settled = true; cleanup(); if (error) rejectPromise(error); else resolvePromise(value); }
      function cancel() { finish(fail('已取消打开表格', 'ABORTED')); }
      try {
        worker = new Worker('sheet-worker.js');
        bootTimer = setTimeout(() => finish(fail('离线表格引擎启动较慢，请稍后重试', 'SHEET_WORKER_TIMEOUT')), 120000);
        worker.onmessage = function (event) {
          const m = event.data || {};
          if (m.type === 'ready') {
            clearTimeout(bootTimer); parseTimer = setTimeout(() => finish(fail('表格解析超时，未改动原文件', 'SHEET_PARSE_TIMEOUT')), 120000);
            try { const copy = bytes.slice(); worker.postMessage({ type: 'parse', bytes: copy, filename: String(filename || '') }, [copy.buffer]); } catch (error) { finish(error); }
          } else if (m.ok) finish(null, m.value);
          else if (m.error) finish(fail(m.error.message || '表格解析失败', m.error.code));
        };
        worker.onerror = () => finish(fail('离线表格解析失败，请重新打开文件', 'SHEET_WORKER_ERROR'));
        if (signal) { signal.addEventListener('abort', cancel, { once: true }); if (signal.aborted) cancel(); }
      } catch (error) { finish(error); }
    });
  }
  root.PowerTestSheets = Object.freeze({ parse, limits: LIMITS, version: '2', _parseLocal: root.__POWERTEST_SHEET_WORKER__ ? parseLocal : undefined });
})(typeof self !== 'undefined' ? self : globalThis);
