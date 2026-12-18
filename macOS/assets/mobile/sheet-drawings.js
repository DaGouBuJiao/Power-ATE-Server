/* Inert OOXML drawing dispatch and worksheet coordinates. No network or Office execution. */
(function (root) {
  'use strict';
  const EMU = 9525;
  const ANCHORS = new Set(['twoCellAnchor', 'oneCellAnchor', 'absoluteAnchor']);
  const PAYLOADS = new Set(['pic', 'sp', 'cxnSp', 'grpSp', 'graphicFrame', 'contentPart', 'oleObject']);
  function children(node) { return node && Array.isArray(node.children) ? node.children : []; }
  function child(node, name) { return children(node).find(value => value.name === name); }
  function attr(node, name) {
    if (!node || !node.attrs) return undefined;
    if (Object.prototype.hasOwnProperty.call(node.attrs, name)) return node.attrs[name];
    const key = Object.keys(node.attrs).find(value => value.split(':').pop() === name);
    return key === undefined ? undefined : node.attrs[key];
  }
  function first(node, name) {
    for (const value of children(node)) { if (value.name === name) return value; const found = first(value, name); if (found) return found; }
    return undefined;
  }
  function number(value, fallback) { const n = Number(value); return Number.isFinite(n) ? n : fallback; }
  function supportedPayload(node) {
    if (['pic', 'sp', 'cxnSp', 'grpSp'].includes(node.name)) return true;
    if (node.name !== 'graphicFrame') return false;
    const data = first(node, 'graphicData'), uri = String(attr(data, 'uri') || '');
    return /\/chart$/.test(uri) && !!first(data, 'chart');
  }
  function usableBranch(node) {
    for (const value of children(node)) {
      if (PAYLOADS.has(value.name)) { if (supportedPayload(value)) return true; }
      else if (ANCHORS.has(value.name) || value.name === 'AlternateContent') { if (usableBranch(value)) return true; }
    }
    return false;
  }
  function alternate(node) {
    const branches = children(node);
    return branches.find(value => value.name === 'Choice' && usableBranch(value)) ||
      branches.find(value => value.name === 'Fallback') || branches.find(value => value.name === 'Choice');
  }
  function getAnchors(tree) {
    const result = [];
    function visit(node) {
      for (const value of children(node)) {
        if (ANCHORS.has(value.name)) result.push(value);
        else if (value.name === 'AlternateContent') { const branch = alternate(value); if (branch) visit(branch); }
        else if (value.name === 'wsDr' || value.name === '') visit(value);
      }
    }
    visit(tree); return result;
  }
  /* Preserve the original anchor child index even when selecting one mc branch. */
  function getPayloads(anchor) {
    const result = [];
    children(anchor).forEach((node, index) => {
      if (node.name !== 'AlternateContent') { if (PAYLOADS.has(node.name)) result.push({ node, index }); return; }
      const branch = alternate(node); if (!branch) return;
      children(branch).forEach(value => { if (PAYLOADS.has(value.name)) result.push({ node: value, index }); });
    });
    return result;
  }
  function point(node) {
    const value = name => number(child(node, name) && child(node, name).text, 0);
    return { col: Math.floor(value('col')), row: Math.floor(value('row')), offsetX: value('colOff') / EMU, offsetY: value('rowOff') / EMU };
  }
  function axis(index, offset, values, fallback) {
    const length = Math.min(index, values.length); let result = offset + Math.max(0, index - length) * fallback;
    for (let i = 0; i < length; ++i) result += values[i] === undefined ? fallback : values[i];
    return result;
  }
  function frame(anchor, payload, sheet, limits) {
    const fromNode = child(anchor, 'from'), toNode = child(anchor, 'to'), pos = child(anchor, 'pos');
    if ((anchor.name !== 'absoluteAnchor' && !fromNode) || (anchor.name === 'absoluteAnchor' && !pos)) return null;
    const from = point(fromNode), to = toNode && point(toNode);
    const valid = p => p.col >= 0 && p.row >= 0 && p.col < limits.cols && p.row < limits.rows;
    if ((fromNode && !valid(from)) || (to && !valid(to))) return null;
    const cols = sheet.colWidths || [], rows = sheet.rowHeights || [];
    const colWidth = number(sheet.defaultColWidth, 80), rowHeight = number(sheet.defaultRowHeight, 20);
    const x = pos ? number(attr(pos, 'x'), 0) / EMU : axis(from.col, from.offsetX, cols, colWidth);
    const y = pos ? number(attr(pos, 'y'), 0) / EMU : axis(from.row, from.offsetY, rows, rowHeight);
    const ext = child(anchor, 'ext') || child(first(payload, 'xfrm'), 'ext');
    const width = to ? axis(to.col, to.offsetX, cols, colWidth) - x : number(attr(ext, 'cx'), NaN) / EMU;
    const height = to ? axis(to.row, to.offsetY, rows, rowHeight) - y : number(attr(ext, 'cy'), NaN) / EMU;
    if (![x, y, width, height].every(Number.isFinite) || width < 0 || height < 0 || width > 50000 || height > 50000 || Math.abs(x) > 20000000 || Math.abs(y) > 20000000) return null;
    return { x, y, width, height, anchorType: anchor.name, from: fromNode ? from : null, to };
  }
  function parse(sheetPath, sheetSource, sheet, context) {
    const ctx = context || {}, drawings = [], counts = { shapes: 0, charts: 0, omitted: 0, degenerate: 0 };
    const bounds = { minX: 0, minY: 0, maxX: 0, maxY: 0 };
    const limits = ctx.limits || ctx.LIMITS || { rows: 10000, cols: 512 }, warning = message => { if (typeof ctx.warn === 'function') ctx.warn(message); };
    /* Only the drawing reference is needed here. Large cell worksheets must not
       be reparsed into a second XML tree (the cell engine has separate limits). */
    const reference = /<(?:[\w.-]+:)?drawing\b(?:"[^"]*"|'[^']*'|[^'">])*>/.exec(sheetSource);
    if (!reference) return { drawings, bounds, counts };
    const referenceTree = ctx.xml(reference[0].replace(/\/?\s*>$/, '/>'));
    const drawing = referenceTree.name === 'drawing' ? referenceTree : first(referenceTree, 'drawing');
    if (!drawing) return { drawings, bounds, counts };
    const rels = ctx.relationships(ctx.wb, sheetPath), drawingPath = rels[attr(drawing, 'id')];
    if (!drawingPath) { warning('绘图关系缺失或指向外部，未显示该绘图'); return { drawings, bounds, counts }; }
    const drawingSource = ctx.fileText(ctx.wb, drawingPath);
    if (!drawingSource) { warning('绘图内容缺失，未显示该绘图'); return { drawings, bounds, counts }; }
    const anchors = getAnchors(ctx.xml(drawingSource)), media = ctx.relationships(ctx.wb, drawingPath);
    const maxObjects = Math.max(1, Math.min(10000, number(limits.drawings, 2000))); let objects = 0;
    anchors.forEach((anchor, anchorIndex) => {
      getPayloads(anchor).forEach(({ node, index }) => {
        if (node.name === 'pic') return; // Existing verified PNG/JPEG path owns pictures.
        if (++objects > maxObjects) { ++counts.omitted; return; }
        const properties = first(node, 'cNvPr');
        if (['1', 'true'].includes(attr(properties, 'hidden'))) return;
        const localFrame = frame(anchor, node, sheet, limits);
        if (!localFrame) { ++counts.omitted; return; }
        if (!localFrame.width && !localFrame.height) { ++counts.degenerate; return; }
        const z = anchorIndex * 1000 + index, name = attr(properties, 'name') || (node.name === 'graphicFrame' ? '图表' : '形状');
        const local = Object.assign({}, ctx, { frame: localFrame, drawingPath, drawingNode: node, name, z });
        let scene = null, kind = 'shape';
        try { if (node.name === 'graphicFrame') {
          kind = 'chart';
          const data = first(node, 'graphicData'), uri = String(attr(data, 'uri') || ''), chart = first(data, 'chart');
          if (!/\/chart$/.test(uri) || !chart) { warning('含未支持的 ChartEx、SmartArt 或嵌入对象，未执行或显示该对象'); ++counts.omitted; return; }
          const chartPath = media[attr(chart, 'id')], chartSource = chartPath && ctx.fileText(ctx.wb, chartPath);
          if (!chartSource) { warning('图表关系缺失或指向外部，未显示该图表'); ++counts.omitted; return; }
          if (root.PowerTestSheetCharts && typeof root.PowerTestSheetCharts.parse === 'function') scene = root.PowerTestSheetCharts.parse(ctx.xml(chartSource), Object.assign(local, { chartPath }));
        } else if (['sp', 'cxnSp', 'grpSp'].includes(node.name) && root.PowerTestSheetShapes && typeof root.PowerTestSheetShapes.parse === 'function') scene = root.PowerTestSheetShapes.parse(node, local);
        } catch (_) { warning('部分绘图内容无法解析，已保留其余单元格和绘图'); ++counts.omitted; return; }
        if (!scene || typeof scene !== 'object') { ++counts.omitted; return; }
        const box = scene.bounds;
        if (!box || ![scene.width, scene.height, box.x, box.y, box.width, box.height].every(Number.isFinite) || scene.width < 0 || scene.height < 0 || box.width < 0 || box.height < 0) { ++counts.omitted; return; }
        drawings.push({ kind, scene, x: localFrame.x, y: localFrame.y, width: scene.width, height: scene.height,
          rotation: 0, flipH: false, flipV: false, name, z, sourceAnchor: anchorIndex, sourceIndex: index });
        ++counts[kind === 'chart' ? 'charts' : 'shapes'];
        bounds.minX = Math.min(bounds.minX, localFrame.x + box.x); bounds.minY = Math.min(bounds.minY, localFrame.y + box.y);
        bounds.maxX = Math.max(bounds.maxX, localFrame.x + box.x + box.width); bounds.maxY = Math.max(bounds.maxY, localFrame.y + box.y + box.height);
      });
    });
    if (counts.omitted) warning(counts.omitted + ' 个绘图对象因未支持的类型、关系或预览范围限制未显示');
    return { drawings, bounds, counts };
  }
  root.PowerTestSheetDrawings = Object.freeze({ parse, getAnchors, getPayloads, version: '1' });
})(typeof self !== 'undefined' ? self : globalThis);
