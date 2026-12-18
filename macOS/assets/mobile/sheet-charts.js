/* Offline OOXML chart preview. Saved values only; never evaluates workbook formulas. */
(function (root) {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg';
  const PALETTE = ['#4472C4', '#ED7D31', '#A5A5A5', '#FFC000', '#5B9BD5', '#70AD47', '#8064A2', '#4BACC6'];
  const SUPPORTED = ['lineChart', 'barChart', 'scatterChart', 'pieChart', 'doughnutChart', 'areaChart'];
  const MAX_POINTS = 10000, MAX_SERIES = 64;
  const child = (n, name) => n && (n.children || []).find(c => c.name === name);
  const children = (n, name) => n ? (n.children || []).filter(c => c.name === name) : [];
  const attr = (n, name) => {
    if (!n) return undefined;
    const k = Object.keys(n.attrs || {}).find(k => k === name || k.split(':').pop() === name);
    return k === undefined ? undefined : n.attrs[k];
  };
  function all(n, name, out) { out = out || []; if (n) for (const c of n.children || []) { if (c.name === name) out.push(c); all(c, name, out); } return out; }
  function first(n, name) { if (!n) return null; for (const c of n.children || []) { if (c.name === name) return c; const q = first(c, name); if (q) return q; } return null; }
  const val = (n, name, fallback) => { const a = attr(child(n, name), 'val'); return a === undefined ? fallback : a; };
  const finite = v => typeof v === 'number' && Number.isFinite(v);
  const on = v => v === '1' || v === 'true';
  function number(v) { if (v === null || v === undefined || typeof v === 'boolean' || String(v).trim() === '') return null; const n = Number(v); return Number.isFinite(n) ? n : null; }
  const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
  const text = n => n ? (n.text || '') + (n.children || []).map(text).join('') : '';
  const warn = (ctx, s) => { if (typeof ctx.warn === 'function') ctx.warn(s); else if (ctx.warnings && !ctx.warnings.includes(s)) ctx.warnings.push(s); };
  function chartColor(n, ctx, fallback) {
    if (!n) return fallback;
    const solid = n.name === 'solidFill' ? n : child(n, 'solidFill');
    if (!solid) return fallback;
    const c = (solid.children || [])[0]; if (!c) return fallback;
    let hex;
    if (c.name === 'srgbClr') hex = attr(c, 'val');
    else if (c.name === 'sysClr') hex = attr(c, 'lastClr');
    else if (c.name === 'schemeClr') {
      const names = ['lt1','dk1','lt2','dk2','accent1','accent2','accent3','accent4','accent5','accent6','hlink','folHlink'];
      hex = (ctx.theme || [])[names.indexOf(attr(c, 'val'))];
      if (!hex && /^accent[1-6]$/.test(attr(c, 'val') || '')) hex = PALETTE[Number(attr(c, 'val').slice(-1)) - 1];
      if (!hex && ['tx1', 'dk1'].includes(attr(c, 'val'))) hex = '20242B';
      if (!hex && ['bg1', 'lt1'].includes(attr(c, 'val'))) hex = 'FFFFFF';
    }
    hex = String(hex || '').replace(/^#/, ''); if (!/^[a-f0-9]{6}$/i.test(hex)) return fallback;
    let rgb = [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
    for (const mod of c.children || []) {
      const v = clamp((number(attr(mod, 'val')) || 0) / 100000, 0, 1);
      if (mod.name === 'tint') rgb = rgb.map(q => q * (1 - v) + 255 * v);
      if (mod.name === 'shade' || mod.name === 'lumMod') rgb = rgb.map(q => q * v);
      if (mod.name === 'lumOff') rgb = rgb.map(q => q + 255 * v);
    }
    return '#' + rgb.map(q => Math.round(clamp(q, 0, 255)).toString(16).padStart(2, '0')).join('').toUpperCase();
  }
  function rangeValues(formula, ctx) {
    // A saved reference is data addressing, not a formula interpreter. No external books, unions or functions.
    const f = String(formula || '').trim().replace(/^=/, '');
    const m = /^(?:'((?:[^']|'')+)'|([^'!\[\]\(\),]+))!\$?([A-Za-z]{1,3})\$?([1-9]\d*)(?::\$?([A-Za-z]{1,3})\$?([1-9]\d*))?$/.exec(f);
    if (!m || typeof ctx.getCell !== 'function') { if (f) warn(ctx, '图表引用不是可读取的同工作簿单一区域，未执行公式'); return []; }
    const name = m[1] !== undefined ? m[1].replace(/''/g, "'") : m[2];
    if (/[\[\]\\/:?*]/.test(name)) { warn(ctx, '图表的外部或无效工作表引用未加载'); return []; }
    const col = s => Array.from(s.toUpperCase()).reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0);
    const label = c => { let s = ''; while (c > 0) { --c; s = String.fromCharCode(65 + c % 26) + s; c = Math.floor(c / 26); } return s; };
    const c1 = col(m[3]), c2 = col(m[5] || m[3]), r1 = Number(m[4]), r2 = Number(m[6] || m[4]);
    if (c1 > 16384 || c2 > 16384 || r1 > 1048576 || r2 > 1048576 || c2 < c1 || r2 < r1 || (c1 !== c2 && r1 !== r2) || (c2 - c1 + 1) * (r2 - r1 + 1) > MAX_POINTS) {
      warn(ctx, '图表数据区域超出单行/单列预览范围'); return [];
    }
    const out = [];
    for (let r = r1; r <= r2; ++r) for (let c = c1; c <= c2; ++c) {
      const v = ctx.getCell(name, label(c) + r); out.push(v === undefined ? null : v);
    }
    return out;
  }
  function data(source, ctx, numeric) {
    if (!source) return { values: [], format: '' };
    const cache = first(source, 'numCache') || first(source, 'strCache') || first(source, 'numLit') || first(source, 'strLit');
    let values = [], format = '';
    if (cache) {
      const points = children(cache, 'pt');
      const declared = number(attr(child(cache, 'ptCount'), 'val'));
      let length = declared === null ? 0 : Math.min(MAX_POINTS, Math.max(0, Math.floor(declared)));
      for (const p of points) { const idx = number(attr(p, 'idx')); if (idx !== null && idx >= 0 && idx < MAX_POINTS && Number.isInteger(idx)) length = Math.max(length, idx + 1); }
      values = new Array(length).fill(null);
      for (const p of points) { const idx = number(attr(p, 'idx')); if (idx !== null && idx >= 0 && idx < length && Number.isInteger(idx)) { const v = child(p, 'v'); values[idx] = v ? text(v) : null; } }
      format = text(child(cache, 'formatCode'));
      if ((declared || points.length) > MAX_POINTS) warn(ctx, '图表数据点超过预览上限，已截断');
    } else {
      const f = first(source, 'f'); if (f) values = rangeValues(text(f), ctx);
      else { const v = child(source, 'v'); if (v) values = [text(v)]; }
    }
    return { values: values.map(v => numeric ? number(v) : v === null || v === undefined ? null : String(v)), format };
  }
  function caption(n, ctx) {
    if (!n) return '';
    const rich = child(child(n, 'tx'), 'rich') || child(n, 'rich');
    if (rich) return children(rich, 'p').map(p => all(p, 't').map(text).join('')).join('\n').slice(0, 4000);
    const tx = child(n, 'tx') || (['tx', 'strRef', 'strLit'].includes(n.name) ? n : null);
    if (!tx) return '';
    const d = data(tx, ctx, false); if (d.values.length) return d.values.filter(v => v !== null).join(' ').slice(0, 4000);
    return all(tx, 't').map(text).join('').slice(0, 4000);
  }
  function axis(n, ctx) {
    const scaling = child(n, 'scaling'), log = number(val(scaling, 'logBase', null));
    const major = number(val(n, 'majorUnit', null));
    return { id: String(val(n, 'axId', '')), kind: n.name, position: val(n, 'axPos', n.name === 'valAx' ? 'l' : 'b'),
      reverse: val(scaling, 'orientation', 'minMax') === 'maxMin', min: number(val(scaling, 'min', null)), max: number(val(scaling, 'max', null)),
      log: log !== null && log >= 2 && log <= 1000 ? log : null, major: major !== null && major > 0 ? major : null,
      hidden: on(val(n, 'delete', '0')), title: caption(child(n, 'title'), ctx), format: attr(child(n, 'numFmt'), 'formatCode') || '',
      grid: !!child(n, 'majorGridlines'), cross: String(val(n, 'crossAx', '')) };
  }
  function labels(n) {
    return { value: on(val(n, 'showVal', '0')), category: on(val(n, 'showCatName', '0')),
      series: on(val(n, 'showSerName', '0')), percent: on(val(n, 'showPercent', '0')),
      position: val(n, 'dLblPos', ''), format: attr(child(n, 'numFmt'), 'formatCode') || '', separator: text(child(n, 'separator')) || '\n' };
  }
  function pointLabels(n, inherited) {
    const out = { ...inherited }, flags = { showVal: 'value', showCatName: 'category', showSerName: 'series', showPercent: 'percent' };
    for (const k of Object.keys(flags)) if (child(n, k)) out[flags[k]] = on(val(n, k, '0'));
    if (child(n, 'dLblPos')) out.position = val(n, 'dLblPos', '');
    if (child(n, 'numFmt')) out.format = attr(child(n, 'numFmt'), 'formatCode') || '';
    if (child(n, 'separator')) out.separator = text(child(n, 'separator'));
    return out;
  }
  function parse(chartRoot, ctx) {
    ctx = ctx || {};
    const transform = child(ctx.drawingNode, 'xfrm'), rotation = number(attr(transform, 'rot')) || 0;
    if (rotation % 21600000 !== 0 || on(attr(transform, 'flipH')) || on(attr(transform, 'flipV'))) { warn(ctx, '旋转或翻转的图表框暂不支持预览'); return null; }
    const chart = chartRoot && chartRoot.name === 'chart' ? chartRoot : first(chartRoot, 'chart');
    const plot = child(chart, 'plotArea'); if (!chart || !plot) { warn(ctx, '此图表格式暂不支持预览'); return null; }
    const width = clamp(number(ctx.frame && ctx.frame.width) || 480, 1, 20000), height = clamp(number(ctx.frame && ctx.frame.height) || 280, 1, 20000);
    const scene = { kind: 'chart', width, height, bounds: { x: 0, y: 0, width, height }, title: caption(child(chart, 'title'), ctx),
      background: chartColor(child(chartRoot, 'spPr'), ctx, '#FFFFFF'), axes: [], series: [], groups: [], legend: null,
      missing: val(chart, 'dispBlanksAs', 'gap'), warnings: [] };
    const legend = child(chart, 'legend'); if (legend) scene.legend = { position: val(legend, 'legendPos', 'r') };
    for (const n of plot.children || []) {
      if (['catAx', 'valAx', 'dateAx'].includes(n.name)) { scene.axes.push(axis(n, ctx)); continue; }
      if (!/Chart$/.test(n.name)) continue;
      if (!SUPPORTED.includes(n.name)) { warn(ctx, '暂不支持图表类型：' + n.name); continue; }
      const group = { id: scene.groups.length, type: n.name.replace('Chart', ''), horizontal: val(n, 'barDir', 'col') === 'bar',
        grouping: val(n, 'grouping', 'standard'), axisIds: children(n, 'axId').map(a => String(attr(a, 'val'))),
        scatterStyle: val(n, 'scatterStyle', 'lineMarker'), hole: clamp(number(val(n, 'holeSize', 50)) || 50, 10, 90),
        angle: clamp(number(val(n, 'firstSliceAng', 0)) || 0, 0, 360), gap: clamp(number(val(n, 'gapWidth', 150)) || 0, 0, 500) };
      scene.groups.push(group);
      const ordered = children(n, 'ser').map((s, index) => ({ s, index, order: number(val(s, 'order', index)) }));
      ordered.sort((a, b) => (a.order === null ? a.index : a.order) - (b.order === null ? b.index : b.order) || a.index - b.index);
      for (const { s } of ordered) {
        if (scene.series.length >= MAX_SERIES) { warn(ctx, '图表系列超过预览上限，已截断'); break; }
        const values = data(child(s, group.type === 'scatter' ? 'yVal' : 'val'), ctx, true);
        const cats = data(child(s, group.type === 'scatter' ? 'xVal' : 'cat'), ctx, group.type === 'scatter');
        const sp = child(s, 'spPr'), line = child(sp, 'ln'), marker = child(s, 'marker');
        const fillColor = chartColor(sp, ctx, PALETTE[scene.series.length % PALETTE.length]), lineColor = chartColor(line, ctx, fillColor);
        const c = ['bar', 'area', 'pie', 'doughnut'].includes(group.type) ? fillColor : lineColor;
        const ownLabels = child(s, 'dLbls'), groupLabels = child(n, 'dLbls'), dLbls = ownLabels || groupLabels;
        const series = { group: group.id, name: caption(s, ctx) || '系列 ' + (scene.series.length + 1), values: values.values, categories: cats.values,
          format: values.format, color: c, fillColor, lineColor, fillVisible: !child(sp, 'noFill'), borderVisible: !!line && !child(line, 'noFill'), lineWidth: clamp((number(attr(line, 'w')) || 19050) / 9525, .5, 12),
          lineVisible: !child(line, 'noFill'), marker: val(marker, 'symbol', group.type === 'scatter' ? 'circle' : 'none'),
          markerSize: clamp(number(val(marker, 'size', 5)) || 5, 2, 72), points: {}, labels: ownLabels ? pointLabels(ownLabels, labels(groupLabels)) : labels(groupLabels), pointLabels: {}, smooth: on(val(s, 'smooth', '0')) };
        if (first(s, 'trendline') || first(s, 'errBars')) warn(ctx, '图表趋势线或误差线暂未预览');
        if (series.smooth || /^smooth/.test(group.scatterStyle)) warn(ctx, '图表平滑曲线以原始数据折线预览');
        for (const p of children(s, 'dPt')) { const i = number(val(p, 'idx', null)); if (i !== null && i >= 0 && i < MAX_POINTS) series.points[i] = chartColor(child(p, 'spPr'), ctx, c); }
        for (const p of children(dLbls, 'dLbl')) { const i = number(val(p, 'idx', null)); if (i !== null && i >= 0 && i < MAX_POINTS) series.pointLabels[i] = { ...pointLabels(p, series.labels), hidden: on(val(p, 'delete', '0')), custom: caption(p, ctx) }; }
        if (first(s, 'multiLvlStrRef')) warn(ctx, '图表多层分类标签暂未完整预览');
        scene.series.push(series);
      }
    }
    if (!scene.series.length) return null;
    if (scene.axes.some(a => a.kind === 'dateAx')) { warn(ctx, '日期时间轴图表暂不支持预览，未改成等距分类轴'); return null; }
    if (scene.axes.some(a => (a.min !== null && a.max !== null && a.min >= a.max) || (a.log && ((a.min !== null && a.min <= 0) || (a.max !== null && a.max <= 0))))) { warn(ctx, '图表保存的数值轴范围无效，未猜测替代范围'); return null; }
    const cart = scene.groups.filter(g => !['pie', 'doughnut'].includes(g.type)), round = scene.groups.filter(g => ['pie', 'doughnut'].includes(g.type));
    if ((cart.length && round.length) || (cart.some(g => g.type === 'scatter') && cart.some(g => g.type !== 'scatter')) ||
        (cart.some(g => g.horizontal) && cart.some(g => !g.horizontal))) { warn(ctx, '此组合图的轴类型暂不支持，未替换成其他图形'); return null; }
    if (round.length && (round.length !== 1 || scene.series.length !== 1)) { warn(ctx, '多系列饼图/圆环图暂不支持预览'); return null; }
    if (round.length && scene.series[0].values.some(v => v !== null && v < 0)) { warn(ctx, '包含负值的饼图/圆环图暂不支持预览'); return null; }
    const xAxes = new Set(cart.filter(g => g.type === 'scatter').map(g => g.axisIds.find(id => scene.axes.some(a => a.id === id && ['b', 't'].includes(a.position))) || 'default'));
    if (xAxes.size > 1) { warn(ctx, '绑定多个独立 X 轴的散点组合图暂不支持预览'); return null; }
    if (cart.some(g => ['stacked', 'percentStacked'].includes(g.grouping) && g.axisIds.some(id => scene.axes.some(a => a.id === id && a.log)))) { warn(ctx, '对数轴堆叠图暂不支持预览'); return null; }
    if (scene.axes.some(a => a.log) && scene.series.some(s => s.values.some(v => finite(v) && v <= 0))) warn(ctx, '对数轴无法显示非正数，原始数值仍保留');
    if (!scene.series.some(s => s.values.some(finite))) warn(ctx, '图表没有已保存的数值，需在 Excel 中计算并保存后预览');
    return scene;
  }
  function format(n, code) {
    if (!finite(n)) return '';
    const clean = String(code || '').split(';')[0].replace(/\[[^\]]*\]|"[^"]*"|\\./g, '');
    const pct = clean.includes('%'), scaled = pct ? n * 100 : n;
    const decimals = /\.([0#]+)/.exec(clean), digits = decimals ? Math.min(8, decimals[1].length) : /[0#]/.test(clean) ? 0 : null;
    if (/E[+-]/i.test(clean)) return scaled.toExponential(digits === null ? 2 : digits) + (pct ? '%' : '');
    let s = digits !== null ? scaled.toFixed(digits) : Math.abs(scaled) >= 1e7 || (Math.abs(scaled) > 0 && Math.abs(scaled) < 1e-4) ? scaled.toExponential(2) : String(Number(scaled.toPrecision(7)));
    if (decimals && decimals[1].includes('#') && !/e/i.test(s)) { const required = decimals[1].lastIndexOf('0') + 1; while (s.includes('.') && s.split('.')[1].length > required && s.endsWith('0')) s = s.slice(0, -1); s = s.replace(/\.$/, ''); }
    if (clean.includes(',') && !/e/i.test(s)) { const parts = s.split('.'); parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ','); s = parts.join('.'); }
    return s + (pct ? '%' : '');
  }
  function numericRange(values, a, baseline) {
    let list = values.filter(finite); if (a && a.log) list = list.filter(v => v > 0);
    let lo = list.length ? list.reduce((a, v) => Math.min(a, v), Infinity) : 0, hi = list.length ? list.reduce((a, v) => Math.max(a, v), -Infinity) : 1;
    if (baseline && !(a && a.log)) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
    if (a && a.min !== null) lo = a.min; if (a && a.max !== null) hi = a.max;
    if (a && a.log) { if (lo <= 0) lo = .1; if (hi <= lo) hi = lo * a.log; }
    else if (hi <= lo) { const delta = Math.abs(lo) * .05 || 1; if (!(a && a.min !== null)) lo -= delta; if (!(a && a.max !== null)) hi += delta; if (hi <= lo) hi = lo + delta; }
    return { min: lo, max: hi, reverse: !!(a && a.reverse), log: a && a.log, major: a && a.major };
  }
  function fraction(v, range) {
    if (!finite(v) || (range.log && v <= 0)) return null;
    const f = range.log ? Math.log(v / range.min) / Math.log(range.max / range.min) : (v - range.min) / (range.max - range.min);
    return range.reverse ? 1 - f : f;
  }
  function ticks(range) {
    if (range.log) { const out = [], base = range.log; for (let i = Math.ceil(Math.log(range.min) / Math.log(base)); i <= Math.floor(Math.log(range.max) / Math.log(base)) && out.length < 32; ++i) out.push(Math.pow(base, i)); return out.length ? out : [range.min, range.max]; }
    if (range.major) { const out = []; for (let n = Math.ceil(range.min / range.major) * range.major; n <= range.max + range.major * 1e-8 && out.length < 32; n += range.major) out.push(n); return out; }
    const span = range.max - range.min, power = Math.pow(10, Math.floor(Math.log10(span / 5))), raw = span / 5 / power;
    const step = (raw <= 1 ? 1 : raw <= 2 ? 2 : raw <= 5 ? 5 : 10) * power, out = [];
    for (let n = Math.ceil(range.min / step) * step; n <= range.max + step * 1e-8 && out.length < 16; n += step) out.push(Number(n.toPrecision(12)));
    return out;
  }
  function render(scene, document) {
    if (!scene || !document || typeof document.createElementNS !== 'function') return null;
    const W = scene.width, H = scene.height, svg = document.createElementNS(NS, 'svg');
    const add = (tag, attrs, content, parent) => { const e = document.createElementNS(NS, tag); for (const k of Object.keys(attrs || {})) if (attrs[k] !== null && attrs[k] !== undefined) e.setAttribute(k, String(attrs[k])); if (content !== undefined) e.textContent = String(content); (parent || svg).appendChild(e); return e; };
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('width', W); svg.setAttribute('height', H);
    svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', scene.title || '工作表图表');
    svg.setAttribute('style', 'display:block;overflow:hidden;font-family:Arial,"Noto Sans SC",sans-serif;background:' + scene.background);
    add('title', {}, scene.title || '工作表图表'); add('rect', { x: 0, y: 0, width: W, height: H, fill: scene.background });
    const font = clamp(Math.min(W / 36, H / 22), 9, 14), lineHeight = font * 1.35, titleHeight = scene.title ? lineHeight * Math.min(3, scene.title.split('\n').length) + 12 : 8;
    if (scene.title) scene.title.split('\n').slice(0, 3).forEach((s, i) => add('text', { x: W / 2, y: 8 + lineHeight * (i + .8), 'text-anchor': 'middle', fill: '#20242B', 'font-size': font * 1.15, 'font-weight': 600 }, s));
    const round = scene.groups.some(g => ['pie', 'doughnut'].includes(g.type));
    const legendItems = round ? scene.series[0].values.map((v, i) => ({ name: scene.series[0].categories[i] === null || scene.series[0].categories[i] === undefined ? String(i + 1) : scene.series[0].categories[i], color: scene.series[0].points[i] || PALETTE[i % PALETTE.length] })) : scene.series.map(s => ({ name: s.name, color: s.color }));
    const lp = scene.legend && scene.legend.position, verticalLegend = ['r', 'l', 'tr'].includes(lp);
    const legendW = scene.legend && verticalLegend ? Math.min(W * .28, Math.max(65, ...legendItems.map(s => String(s.name).length * font * .55 + 26))) : 0;
    const legendH = scene.legend && !verticalLegend ? lineHeight * Math.max(1, Math.ceil(legendItems.reduce((n, s) => n + Math.min(W * .7, String(s.name).length * font * .55 + 35), 0) / Math.max(1, W - 24))) + 7 : 0;
    const topLegend = lp === 't', leftLegend = lp === 'l';
    const top = titleHeight + (topLegend ? legendH : 0), bottom = H - (!topLegend ? legendH : 0);
    if (scene.legend) {
      let x = verticalLegend ? (leftLegend ? 9 : W - legendW + 5) : 12, y = verticalLegend ? top + font : (topLegend ? titleHeight + font : H - legendH + font);
      for (const item of legendItems.slice(0, 100)) {
        const len = Math.min(W * .7, String(item.name).length * font * .55 + 35);
        if (!verticalLegend && x + len > W - 8 && x > 12) { x = 12; y += lineHeight; }
        if (y > H - 3) break;
        add('rect', { x, y: y - font * .7, width: 11, height: 8, fill: item.color });
        add('text', { x: x + 16, y, 'font-size': font, fill: '#404650' }, String(item.name).slice(0, verticalLegend ? Math.max(4, Math.floor((legendW - 23) / (font * .55))) : 100));
        if (verticalLegend) y += lineHeight; else x += len;
      }
    }
    function dataLabel(s, i, x, y, percent) {
      const l = s.pointLabels[i] || s.labels; if (!l || l.hidden) return;
      const parts = []; if (l.custom) parts.push(l.custom); else {
        if (l.series) parts.push(s.name); if (l.category) parts.push(s.categories[i] === null || s.categories[i] === undefined ? String(i + 1) : String(s.categories[i]));
        if (l.value) parts.push(format(s.values[i], l.format || s.format)); if (l.percent && finite(percent)) parts.push(format(percent, '0%'));
      }
      if (!parts.length) return;
      const t = add('text', { x, y: y - 5, 'text-anchor': 'middle', 'font-size': font * .85, fill: '#303640', 'paint-order': 'stroke', stroke: '#FFFFFF', 'stroke-width': 2.5, 'stroke-linejoin': 'round' });
      parts.join(l.separator).split('\n').slice(0, 5).forEach((v, j) => add('tspan', { x, dy: j ? font : 0 }, v, t));
    }
    if (round) {
      const g = scene.groups[0], s = scene.series[0], total = s.values.reduce((n, v) => n + (finite(v) && v > 0 ? v : 0), 0);
      const x0 = leftLegend ? legendW : 0, x1 = W - (!leftLegend ? legendW : 0), cx = (x0 + x1) / 2, cy = (top + bottom) / 2;
      const r = Math.max(1, Math.min(x1 - x0 - 24, bottom - top - 20) / 2), inner = g.type === 'doughnut' ? r * g.hole / 100 : 0;
      let angle = (g.angle - 90) * Math.PI / 180;
      s.values.forEach((v, i) => {
        if (!finite(v) || v <= 0 || !total) return;
        const span = v / total * Math.PI * 2, end = angle + Math.min(span, Math.PI * 2 - .000001), large = span > Math.PI ? 1 : 0;
        const xy = (radius, a) => [cx + radius * Math.cos(a), cy + radius * Math.sin(a)];
        const p = xy(r, angle), q = xy(r, end), a = xy(inner, angle), b = xy(inner, end);
        const d = inner ? `M ${p} A ${r} ${r} 0 ${large} 1 ${q} L ${b} A ${inner} ${inner} 0 ${large} 0 ${a} Z` : `M ${cx} ${cy} L ${p} A ${r} ${r} 0 ${large} 1 ${q} Z`;
        add('path', { d, fill: s.points[i] || PALETTE[i % PALETTE.length], stroke: '#FFFFFF', 'stroke-width': .75 });
        const labelR = inner ? (inner + r) / 2 : r * .68, mid = angle + span / 2; dataLabel(s, i, cx + Math.cos(mid) * labelR, cy + Math.sin(mid) * labelR + font / 2, v / total); angle += span;
      });
      if (!total) add('text', { x: cx, y: cy, 'text-anchor': 'middle', 'font-size': font, fill: '#69717D' }, '无已保存数值');
      return svg;
    }
    const horizontal = scene.groups[0].horizontal, scatter = scene.groups[0].type === 'scatter';
    const axes = new Map(scene.axes.map(a => [a.id, a]));
    const defaultValue = scene.axes.find(a => a.kind === 'valAx' && (horizontal ? ['b','t'].includes(a.position) : ['l','r'].includes(a.position))) || { id: 'value', position: horizontal ? 'b' : 'l', min: null, max: null };
    const defaultCat = scene.axes.find(a => a.kind !== 'valAx') || { id: 'category', position: horizontal ? 'l' : 'b' };
    const assignments = scene.groups.map(g => {
      const aa = g.axisIds.map(id => axes.get(id)).filter(Boolean), y = aa.find(a => a.kind === 'valAx' && (horizontal ? ['b','t'].includes(a.position) : ['l','r'].includes(a.position))) || defaultValue;
      return { value: y, category: aa.find(a => a.kind !== 'valAx') || defaultCat, x: scatter ? aa.find(a => a.kind === 'valAx' && ['b','t'].includes(a.position)) || { id: 'x', position: 'b', min: null, max: null } : null };
    });
    const valueAxes = Array.from(new Map(assignments.map(a => [a.value.id, a.value])).values());
    const secondary = valueAxes.length > 1;
    const primaryTitle = defaultValue.title, catTitle = defaultCat.title || (scatter && assignments[0].x.title);
    const p = { x: (leftLegend ? legendW : 0) + (horizontal ? 56 : 57) + (primaryTitle && !horizontal ? 14 : 0), y: top + 10,
      width: W - legendW - (horizontal ? 76 : 78) - (secondary && !horizontal ? 45 : 0) - (primaryTitle && !horizontal ? 14 : 0),
      height: bottom - top - 42 - (catTitle ? 17 : 0) - (secondary && horizontal ? 20 : 0) };
    p.width = Math.max(12, p.width); p.height = Math.max(12, p.height);
    const marks = add('svg', { x: p.x, y: p.y, width: p.width, height: p.height, viewBox: `${p.x} ${p.y} ${p.width} ${p.height}`, overflow: 'hidden' });
    const prepared = scene.series.map(s => ({ ...s, values: s.values.map(v => v === null && scene.missing === 'zero' ? 0 : v), base: s.values.map(() => 0) }));
    for (const g of scene.groups) if (['stacked', 'percentStacked'].includes(g.grouping)) {
      const ss = prepared.filter(s => s.group === g.id), count = Math.max(0, ...ss.map(s => s.values.length)), pos = new Array(count).fill(0), neg = new Array(count).fill(0);
      for (let i = 0; i < count; ++i) {
        const total = ss.reduce((n, s) => n + (finite(s.values[i]) ? Math.abs(s.values[i]) : 0), 0);
        for (const s of ss) if (finite(s.values[i])) { const v = g.grouping === 'percentStacked' ? (total ? s.values[i] / total : 0) : s.values[i], acc = v >= 0 ? pos : neg; s.base[i] = acc[i]; s.values[i] = acc[i] += v; }
      }
    }
    const ranges = new Map();
    for (const a of valueAxes) {
      const ss = prepared.filter(s => assignments[s.group].value.id === a.id), vals = ss.flatMap(s => s.values.concat(scene.groups[s.group].grouping === 'standard' ? [] : s.base));
      ranges.set(a.id, numericRange(vals, a, ss.some(s => ['bar', 'area'].includes(scene.groups[s.group].type))));
    }
    const xRange = scatter ? numericRange(prepared.flatMap(s => s.categories), assignments[0].x, false) : null;
    const count = Math.max(1, ...prepared.map(s => Math.max(s.values.length, s.categories.length))), hasBar = scene.groups.some(g => g.type === 'bar');
    const catReverse = !!assignments[0].category.reverse;
    const catFrac = i => { const q = hasBar || count === 1 ? (i + .5) / count : i / (count - 1); return catReverse ? 1 - q : q; };
    function valuePos(v, a) { const f = fraction(v, ranges.get(a.id)); return f === null ? null : horizontal ? p.x + f * p.width : p.y + (1 - f) * p.height; }
    function categoryPos(s, i) { const f = scatter ? fraction(s.categories[i], xRange) : catFrac(i); return f === null ? null : horizontal ? p.y + (1 - f) * p.height : p.x + f * p.width; }
    const tickAttrs = { 'font-size': font * .88, fill: '#525B68' };
    for (let ai = 0; ai < valueAxes.length; ++ai) {
      const a = valueAxes[ai]; if (a.hidden) continue;
      const range = ranges.get(a.id), other = horizontal ? a.position === 't' : a.position === 'r';
      for (const v of ticks(range)) {
        const z = valuePos(v, a); if (a.grid || (ai === 0 && !scene.axes.length)) add('line', horizontal ? { x1: z, x2: z, y1: p.y, y2: p.y + p.height, stroke: '#E3E6EA' } : { x1: p.x, x2: p.x + p.width, y1: z, y2: z, stroke: '#E3E6EA' });
        add('text', { ...tickAttrs, x: horizontal ? z : other ? p.x + p.width + 6 : p.x - 6, y: horizontal ? other ? p.y - 7 : p.y + p.height + lineHeight : z + font * .3,
          'text-anchor': horizontal ? 'middle' : other ? 'start' : 'end' }, format(v, a.format));
      }
      add('line', horizontal ? { x1: p.x, x2: p.x + p.width, y1: other ? p.y : p.y + p.height, y2: other ? p.y : p.y + p.height, stroke: '#929AA5' } : { y1: p.y, y2: p.y + p.height, x1: other ? p.x + p.width : p.x, x2: other ? p.x + p.width : p.x, stroke: '#929AA5' });
      if (a.title) {
        const x = horizontal ? p.x + p.width / 2 : other ? p.x + p.width + 41 : (leftLegend ? legendW : 0) + 13, y = horizontal ? other ? p.y - 22 : p.y + p.height + 36 : p.y + p.height / 2;
        add('text', { ...tickAttrs, x, y, 'text-anchor': 'middle', transform: horizontal ? null : `rotate(-90 ${x} ${y})` }, a.title);
      }
    }
    if (scatter) {
      const xa = assignments[0].x;
      for (const v of ticks(xRange)) { const x = p.x + fraction(v, xRange) * p.width; add('text', { ...tickAttrs, x, y: p.y + p.height + lineHeight, 'text-anchor': 'middle' }, format(v, xa.format)); if (xa.grid) add('line', { x1: x, x2: x, y1: p.y, y2: p.y + p.height, stroke: '#E3E6EA' }); }
    } else if (!defaultCat.hidden) {
      const s = scene.series.reduce((a, b) => b.categories.length > a.categories.length ? b : a, scene.series[0]);
      const stride = Math.max(1, Math.ceil(count / Math.max(2, (horizontal ? p.height : p.width) / (horizontal ? lineHeight : font * 5))));
      for (let i = 0; i < count; i += stride) { const z = categoryPos(s, i), label = s.categories[i] === null || s.categories[i] === undefined ? String(i + 1) : s.categories[i];
        add('text', { ...tickAttrs, x: horizontal ? p.x - 6 : z, y: horizontal ? z + font * .3 : p.y + p.height + lineHeight, 'text-anchor': horizontal ? 'end' : 'middle' }, String(label).slice(0, 80)); }
    }
    add('line', horizontal ? { x1: p.x, x2: p.x, y1: p.y, y2: p.y + p.height, stroke: '#929AA5' } : { x1: p.x, x2: p.x + p.width, y1: p.y + p.height, y2: p.y + p.height, stroke: '#929AA5' });
    if (catTitle) add('text', { ...tickAttrs, x: p.x + p.width / 2, y: p.y + p.height + 35, 'text-anchor': 'middle' }, catTitle);
    for (const s of prepared) {
      const original = scene.series[prepared.indexOf(s)], g = scene.groups[s.group], a = assignments[s.group].value;
      const ss = prepared.filter(q => q.group === s.group), si = ss.indexOf(s), stacked = ['stacked', 'percentStacked'].includes(g.grouping);
      const coords = s.values.map((v, i) => { if (v === null && scene.missing === 'zero') v = 0; const z = valuePos(v, a), c = categoryPos(s, i); return z === null || c === null ? null : horizontal ? { x: z, y: c, i } : { x: c, y: z, i }; });
      if (g.type === 'bar') {
        const slot = (horizontal ? p.height : p.width) / count, width = slot / (1 + g.gap / 100) / (stacked ? 1 : ss.length);
        coords.forEach((pt, i) => { if (!pt) return; const baseline = valuePos(stacked ? s.base[i] : a.log ? ranges.get(a.id).min : 0, a); if (baseline === null) return;
          const shift = stacked ? -width / 2 : (si - ss.length / 2) * width;
          const barStyle = { fill: s.fillVisible ? s.points[i] || s.fillColor : 'none', stroke: s.borderVisible ? s.lineColor : 'none', 'stroke-width': s.lineWidth };
          add('rect', horizontal ? { x: Math.min(baseline, pt.x), y: pt.y + shift, width: Math.abs(pt.x - baseline), height: width, ...barStyle } : { x: pt.x + shift, y: Math.min(baseline, pt.y), width, height: Math.abs(pt.y - baseline), ...barStyle }, undefined, marks);
          dataLabel(original, i, horizontal ? pt.x + 10 : pt.x + shift + width / 2, horizontal ? pt.y + font / 2 : pt.y, null);
        }); continue;
      }
      const segments = [], active = [];
      for (const pt of coords) { if (pt) active.push(pt); else if (scene.missing !== 'span' && active.length) { segments.push(active.splice(0)); } } if (active.length) segments.push(active);
      for (const seg of segments) {
        const d = seg.map((pt, i) => (i ? 'L ' : 'M ') + pt.x + ' ' + pt.y).join(' ');
        if (g.type === 'area') {
          const back = seg.slice().reverse().map(pt => ({ x: pt.x, y: valuePos(stacked ? s.base[pt.i] : a.log ? ranges.get(a.id).min : 0, a) }));
          if (s.fillVisible && back.every(pt => pt.y !== null)) add('path', { d: d + back.map(pt => ' L ' + pt.x + ' ' + pt.y).join('') + ' Z', fill: s.fillColor, 'fill-opacity': .65, stroke: 'none' }, undefined, marks);
        }
        const showLine = g.type !== 'scatter' || !['marker', 'none'].includes(g.scatterStyle);
        if (s.lineVisible && showLine) add('path', { d, fill: 'none', stroke: s.lineColor, 'stroke-width': s.lineWidth, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, undefined, marks);
      }
      const showMarker = s.marker !== 'none' && (g.type !== 'scatter' || !['line', 'smooth', 'none'].includes(g.scatterStyle));
      coords.forEach((pt, i) => { if (!pt) return; if (showMarker) {
        const r = s.markerSize / 2, fill = s.points[i] || s.color;
        if (s.marker === 'square') add('rect', { x: pt.x - r, y: pt.y - r, width: r * 2, height: r * 2, fill }, undefined, marks);
        else if (s.marker === 'diamond') add('path', { d: `M ${pt.x} ${pt.y-r} L ${pt.x+r} ${pt.y} L ${pt.x} ${pt.y+r} L ${pt.x-r} ${pt.y} Z`, fill }, undefined, marks);
        else add('circle', { cx: pt.x, cy: pt.y, r, fill, stroke: '#FFFFFF', 'stroke-width': .6 }, undefined, marks);
      } dataLabel(original, i, pt.x, pt.y, null); });
    }
    if (!scene.series.some(s => s.values.some(finite))) add('text', { x: p.x + p.width / 2, y: p.y + p.height / 2, 'text-anchor': 'middle', 'font-size': font, fill: '#69717D' }, '无已保存数值');
    return svg;
  }
  root.PowerTestSheetCharts = Object.freeze({ parse, render });
})(typeof self !== 'undefined' ? self : globalThis);
