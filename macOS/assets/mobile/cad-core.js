/* Local drawing adapter and native Altium property edits. No network or native calls. */
(function (root) {
  'use strict';
  // System WebViews can lag the OS. Only add missing standard array methods.
  function method(proto, name, fn) {
    if (!proto[name]) Object.defineProperty(proto, name, { value: fn, configurable: true, writable: true });
  }
  method(Array.prototype, 'toSorted', function (compare) { return Array.from(this).sort(compare); });
  method(Array.prototype, 'findLast', function (predicate, thisArg) {
    for (var i = this.length - 1; i >= 0; i--) if (predicate.call(thisArg, this[i], i, this)) return this[i];
  });
  method(Array.prototype, 'findLastIndex', function (predicate, thisArg) {
    for (var i = this.length - 1; i >= 0; i--) if (predicate.call(thisArg, this[i], i, this)) return i;
    return -1;
  });
  function at(index) {
    var n = Math.trunc(Number(index)) || 0;
    if (n < 0) n += this.length;
    return n < 0 || n >= this.length ? undefined : this[n];
  }
  method(Array.prototype, 'at', at);
  method(Uint8Array.prototype, 'at', at);
  var documents = new WeakMap();
  var LIMIT = 256 * 1024 * 1024;
  var DRAWING_LIMIT = 128 * 1024 * 1024;
  var CACHE_LIMIT = 8 * 1024 * 1024, CACHE_ENTRIES = 6;
  var workerBase = typeof document === 'object' && document.currentScript ? document.currentScript.src : null;
  var WORKER_CONTEXT = root.__POWERTEST_CAD_WORKER__ === true;
  var COLORS = { TOP: '#ef4444', BOTTOM: '#3b82f6', TOPOVERLAY: '#f8fafc', BOTTOMOVERLAY: '#fde68a', TOPSOLDER: '#4ade80', BOTTOMSOLDER: '#22c55e', MULTILAYER: '#22c55e', KEEPOUT: '#a855f7', TOPPASTE: '#cbd5e1', BOTTOMPASTE: '#94a3b8' };
  var NAMES = { TOP: '顶层铜箔', BOTTOM: '底层铜箔', TOPOVERLAY: '顶层丝印', BOTTOMOVERLAY: '底层丝印', TOPSOLDER: '顶层阻焊', BOTTOMSOLDER: '底层阻焊', TOPPASTE: '顶层锡膏', BOTTOMPASTE: '底层锡膏', MULTILAYER: '通孔 / 多层', KEEPOUT: '禁止布线层' };

  function api() {
    if (!root.PowerTestAltium) throw new Error('离线图纸解析器未加载');
    return root.PowerTestAltium;
  }
  function drawingApi() {
    if (!root.PowerTestDrawing) throw new Error('离线 CAD 解析器未加载');
    return root.PowerTestDrawing;
  }
  function isDrawingFile(source, filename) {
    if (/\.(?:dwg|dxf)$/i.test(String(filename || ''))) return true;
    var bytes = source instanceof ArrayBuffer ? new Uint8Array(source) : ArrayBuffer.isView(source) ? new Uint8Array(source.buffer, source.byteOffset, source.byteLength) : null;
    if (!bytes || bytes.length < 6) return false;
    return bytes[0] === 65 && bytes[1] === 67 && bytes[2] === 49 && bytes[3] === 48 && bytes[4] >= 48 && bytes[4] <= 57 && bytes[5] >= 48 && bytes[5] <= 57;
  }
  function field(record, key) { return record && record.getDecoded(key) || ''; }
  function pcbText(record) {
    var wide = field(record, 'WIDESTRING');
    return /^\d+(?:,\d+)*$/.test(wide) ? wide.split(',').map(function (n) { return String.fromCharCode(Number(n)); }).join('') : field(record, 'TEXT');
  }
  function rect(bounds) {
    if (!bounds) return null;
    var r = { x: bounds.minX, y: bounds.minY, width: bounds.maxX - bounds.minX, height: bounds.maxY - bounds.minY };
    return Object.values(r).every(Number.isFinite) && r.width >= 0 && r.height >= 0 ? r : null;
  }
  function pcbFootprintBounds(A, document, index) {
    var bounds = document.getRecordsOwnedByComponent(index).filter(function (record) {
      return record.recordKind !== 'Text';
    }).map(function (record) { return rect(A.getPcbRecordBounds(record)); });
    return union(bounds);
  }
  function around(points) {
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    points.forEach(function (p) {
      if (!p || !Number.isFinite(p.x) || !Number.isFinite(p.y)) return;
      minX = Math.min(minX, p.x); minY = Math.min(minY, p.y); maxX = Math.max(maxX, p.x); maxY = Math.max(maxY, p.y);
    });
    return minX === Infinity ? null : rect({ minX: minX, minY: minY, maxX: maxX, maxY: maxY });
  }
  function padded(r, fraction, minimum) {
    var pad = Math.max(minimum || 0, Math.max(r.width, r.height) * fraction);
    return { x: r.x - pad, y: r.y - pad, width: Math.max(1, r.width + 2 * pad), height: Math.max(1, r.height + 2 * pad) };
  }
  function union(rects) {
    return around(rects.filter(Boolean).flatMap(function (r) { return [{ x: r.x, y: r.y }, { x: r.x + r.width, y: r.y + r.height }]; }));
  }
  function measure(record, key, fallback) {
    var value = record.getAltiumMeasurement(key);
    return value ? value.toMils() : fallback;
  }
  function fields(record) {
    var values = {};
    record.fields.forEach(function (f) { values[f.key] = f.value; });
    return values;
  }
  function visiblePcbRecord(document, record) {
    if (record.recordKind !== 'Text') return true;
    var owner = document.getComponentForRecord(record);
    return !owner || !(record.getBoolean('DESIGNATOR') && owner.getBoolean('NAMEON') === false) && !(record.getBoolean('COMMENT') && owner.getBoolean('COMMENTON') === false);
  }
  function pcbContentBounds(document) {
    var A = api(), all = [rect(document.boardGeometry.outline.bounds)];
    document.records.forEach(function (record) {
      if (!visiblePcbRecord(document, record)) return;
      var bounds = rect(A.getPcbRecordBounds(record));
      if (record.recordKind === 'Text') {
        var text = pcbText(record), x = measure(record, 'X', null), y = measure(record, 'Y', null), height = measure(record, 'HEIGHT', 30);
        if (!text || x === null || y === null) return;
        // Include glyph extents in the actual justification/rotation, rather than
        // an enormous symmetric circle around a long off-board annotation.
        var lines = text.split('\n'), ttArial = (record.getBoolean('USETTFONTS') || record.getNumber('FONTTYPE') === 1) && (field(record, 'FONTNAME') || 'Arial').toLowerCase() === 'arial';
        var em = ttArial ? height * 2048 / (1854 + 434) : height;
        var width = Math.max.apply(null, lines.map(function (line) { return Array.from(line).reduce(function (sum, char) { return sum + (char.charCodeAt(0) > 255 || /[MW@]/.test(char) ? 1 : /[ilI1.,:; ]/.test(char) ? 0.4 : 0.8); }, 0); })) * em;
        var justification = record.getBoolean('JUSTIFICATIONVALID') === false ? 3 : record.getNumber('JUSTIFICATION') || 3;
        var column = Math.floor((justification - 1) / 3), row = (justification - 1) % 3;
        var nativeString = record.getBoolean('ISFRAME') === false && record.getBoolean('JUSTIFICATIONVALID') !== undefined;
        var left = ttArial && nativeString ? 0 : column === 1 ? -width / 2 : column === 2 ? -width : 0;
        var top = row === 1 ? -em / 2 : row === 0 ? 0 : -em;
        if (ttArial && nativeString) top = -em;
        var bottom = top + em + (lines.length - 1) * em * 1.2, angle = -(record.getNumber('ROTATION') || 0) * Math.PI / 180, mirror = record.getBoolean('MIRROR') ? -1 : 1;
        bounds = around([{ x: left, y: top }, { x: left + width, y: top }, { x: left, y: bottom }, { x: left + width, y: bottom }].map(function (point) {
          var px = point.x * mirror;
          return { x: x + px * Math.cos(angle) - point.y * Math.sin(angle), y: y - px * Math.sin(angle) - point.y * Math.cos(angle) };
        }));
        bounds = padded(bounds, 0, em * 0.25);
      }
      if (bounds) all.push(bounds);
    });
    return union(all);
  }
  // Some projects retain a separate template rectangle, with all pads
  // and copper entirely outside that rectangle. Do not clip the actual
  // circuit away or present an empty template as a real physical board.
  function displacedCircuit(d, board) {
    if (!board || !(d.pads && d.pads.length)) return null;
    var A = api(), ink = [], overlap = false;
    function add(record) {
      var b = rect(A.getPcbRecordBounds(record));
      if (!b) return;
      ink.push(b);
      if (b.x <= board.x + board.width && b.y <= board.y + board.height &&
          b.x + b.width >= board.x && b.y + b.height >= board.y) overlap = true;
    }
    for (var pad of d.pads) {
      add(pad);
      if (overlap) return null;
    }
    if (!ink.length) return null;
    for (var family of [d.tracks,d.vias,d.arcs,d.fills,d.regions,d.polygons]) {
      for (var record of family || []) {
        if (!/^(?:TOP|BOTTOM|MULTILAYER|MID-?LAYER\d+|INTERNALPLANE\d+)$/i.test(field(record, 'LAYER'))) continue;
        add(record);
        if (overlap) return null;
      }
    }
    var box = union(ink);
    if (!box || box.width <= 0 || box.height <= 0) return null;
    if (box.x <= board.x + board.width && box.y <= board.y + board.height &&
        box.x + box.width >= board.x && box.y + box.height >= board.y) return null;
    return padded(box, 0.04, 5);
  }
  function optionKey(options) {
    var out = {}, opts = options || {};
    ['componentIds', 'dimOpacity', 'fit', 'focusLayer', 'layers', 'netIds', 'showText', 'side', 'viewBox'].forEach(function (key) {
      if (opts[key] !== undefined) out[key] = opts[key];
    });
    return JSON.stringify(out);
  }
  function initialRenderOptions(model, visibleLayers) {
    if (visibleLayers && model.kind === 'pcb' && model.layers.length) {
      return { layers: model.layers.filter(function (layer) { return layer.visible !== false; })
        .map(function (layer) { return layer.id; }) };
    }
  }
  function rememberPreview(state, model) {
    state.previewKey = optionKey(initialRenderOptions(model, state.initialVisibleLayers));
    // The projection already retains this string, even if it exceeds the variant-cache budget.
    state.previewSvg = model.svg;
  }
  function cachedSvg(state, key) {
    var svg = state.cache && state.cache.get(key) || (key === state.previewKey && state.previewSvg);
    if (svg) state.cacheHits = (state.cacheHits || 0) + 1;
    return svg;
  }
  function cachePut(state, key, value) {
    if (!state.cache) { state.cache = new Map(); state.cacheBytes = 0; }
    if (state.cache.has(key)) state.cacheBytes -= state.cache.get(key).length * 2;
    state.cache.delete(key); state.cache.set(key, value); state.cacheBytes += value.length * 2;
    while (state.cache.size > CACHE_ENTRIES || state.cacheBytes > CACHE_LIMIT) {
      var first = state.cache.keys().next().value;
      state.cacheBytes -= state.cache.get(first).length * 2; state.cache.delete(first);
    }
    return value;
  }
  function layerFocus(svg, layer, opacity) {
    return svg.replace(/<([a-z][\w:-]*)(\s[^<>]*\bdata-layer="([^"]+)"[^<>]*)>/gi, function (tag, name, attributes, id) {
      var active = id.toUpperCase() === layer || id.toUpperCase() === 'MULTILAYER' && (layer === 'TOP' || layer === 'BOTTOM' || /^MID|^INTERNALPLANE/.test(layer));
      var old = /\sopacity="([^"]+)"/.exec(attributes), originalOpacity = old ? Number(old[1]) : 1;
      var selfClosing = /\/\s*$/.test(attributes);
      attributes = attributes.replace(/\/\s*$/, '').replace(/\sopacity="[^"]*"/, '');
      return '<' + name + attributes + ' opacity="' + (active ? originalOpacity : originalOpacity * opacity) + '" data-cad-focus="' + (active ? 'active' : 'dimmed') + '"' + (selfClosing ? '/>' : '>');
    });
  }
  function ownedTree(document, component) {
    var found = new Set([component]), queue = [component];
    while (queue.length) document.getOwnedRecords(queue.shift()).forEach(function (r) {
      if (!found.has(r)) { found.add(r); queue.push(r); }
    });
    return Array.from(found);
  }
  function schematicBounds(records) {
    var A = api(), points = [];
    records.forEach(function (record) {
      points.push.apply(points, A.getSchematicRecordPoints(record));
      var p = A.getSchematicPoint(record, { xKey: 'LOCATION.X', yKey: 'LOCATION.Y' });
      if (p) {
        points.push(p);
        var radius = Math.max(record.getNumber('RADIUS') || 0, record.getNumber('SECONDARYRADIUS') || 0);
        if (radius) points.push({ x: p.x - radius, y: p.y - radius }, { x: p.x + radius, y: p.y + radius });
        if (record.recordKind === '2') {
          const length = Math.max(0, record.pinLengthSchematicUnits ?? 10);
          const dir = (record.getNumber('PINCONGLOMERATE') ?? record.getNumber('ORIENTATION') ?? 0) & 3;
          points.push({x: p.x + [1,0,-1,0][dir] * length, y: p.y + [0,1,0,-1][dir] * length});
        }
      }
      points.push(A.getSchematicPoint(record, { xKey: 'CORNER.X', yKey: 'CORNER.Y' }));
    });
    return around(points);
  }
  function svgBounds(svg) {
    var match = /\bviewBox="([^"]+)"/.exec(svg), n = match && match[1].trim().split(/\s+/).map(Number);
    if (!n || n.length !== 4 || !n.every(Number.isFinite)) throw new Error('图纸未生成有效视口');
    return { x: n[0], y: n[1], width: n[2], height: n[3] };
  }
  function selected(ids, entries, label) {
    if (ids === undefined) return undefined;
    if (!Array.isArray(ids) || !ids.length) throw new Error('请选择' + label);
    return ids.map(function (id) {
      var index = entries.findIndex(function (item) { return item.id === String(id); });
      if (index < 0) throw new Error(label + '不存在');
      return index;
    });
  }
  // Preserve the schematic's original paper and ink. Other drawings retain
  // the dark backdrop without changing PCB pad/hole and copper colors.
  function darkDrawingSvg(svg, kind) {
    if (kind === 'sch') return svg;
    return svg.replace(/(<rect\b[^>]*\bwidth="100%"[^>]*\bheight="100%"[^>]*\bfill=")[^"]+("[^>]*\/?>)/i, '$1#000000$2');
  }
  function render(model, options) {
    var state = documents.get(model), opts = options || {};
    if (!state || state.disposed) throw new Error('图纸已关闭，请重新打开');
    var key = optionKey(opts);
    var cached = cachedSvg(state, key);
    if (cached) return cached;
    if (state.remote) { var asyncError = new Error('请使用异步图纸渲染'); asyncError.code = 'CAD_ASYNC_REQUIRED'; throw asyncError; }
    if (state.adapter) return cachePut(state, key, drawingApi().render(model, JSON.parse(key)));
    var A = api();
    if (model.kind === 'pcb' && opts.focusLayer != null) {
      var focus = String(opts.focusLayer).toUpperCase();
      if (!model.layers.some(function (layer) { return layer.id === focus; })) throw new Error('图层不存在');
      var opacity = opts.dimOpacity === undefined ? 0.15 : Number(opts.dimOpacity);
      if (!Number.isFinite(opacity) || opacity < 0 || opacity > 0.5) throw new Error('非选中图层透明度须为0至0.5');
      var baseOptions = Object.assign({}, opts); delete baseOptions.focusLayer; delete baseOptions.dimOpacity;
      var focused = layerFocus(render(model, baseOptions), focus, opacity);
      state.focusTransforms = (state.focusTransforms || 0) + 1;
      return cachePut(state, key, focused);
    }
    var d = state.document, common = { width: 1200, title: model.filename, showText: opts.showText !== false, showHoles: true };
    var ci = selected(opts.componentIds, model.components, '元件'), ni = selected(opts.netIds, model.nets, '网络');
    var svg;
    if (model.kind === 'pcb') {
      if (opts.layers !== undefined && !Array.isArray(opts.layers)) throw new Error('图层选择无效');
      var layers = opts.layers && opts.layers.map(function (id) {
        if (!model.layers.some(function (layer) { return layer.id === id; })) throw new Error('图层不存在');
        return id;
      });
      var bounds = ci ? union(ci.map(function (i) { return model.components[i].sourceBounds; })) : opts.fit === 'board' ? model.boardBounds : model.contentBounds;
      var viewBox = opts.viewBox || (bounds && padded(bounds, ci ? 0.15 : 0.035, ci ? 25 : 0));
      svg = A.serializeAltiumPcbToSvg(d, Object.assign(common, {
        viewBox: viewBox, fitToContent: opts.fit === 'all', layers: layers && (layers.length ? layers : ['__NONE__']),
        componentIndices: ci, netIndices: ni, showBoardOutline: true,
        viewSide: opts.side === 'bottom' ? 'bottom' : 'top', currentLayer: opts.side === 'bottom' ? 'BOTTOM' : 'TOP',
      }));
      // The upstream side option changes painting order. Physical bottom view also mirrors X.
      if (opts.side === 'bottom') {
        var width = svgBounds(svg).width;
        svg = svg.replace(/(<svg\b[^>]*>)/, '$1<g transform="translate(' + width + ' 0) scale(-1 1)">').replace(/<\/svg>\s*$/, '</g></svg>');
      }
    } else {
      var records = new Set(), selectedBounds;
      if (ci) ci.forEach(function (i) { state.owned[i].forEach(function (r) { records.add(r.nodeId); }); });
      if (ni) ni.forEach(function (i) { state.nets[i].records.forEach(function (r) { records.add(r.nodeId); }); });
      if (ci) selectedBounds = union(ci.map(function (i) { return model.components[i].sourceBounds; }));
      if (ni && !selectedBounds) selectedBounds = schematicBounds(ni.flatMap(function (i) { return state.nets[i].records; }));
      svg = A.serializeAltiumSheetToSvg(d, Object.assign(common, {
        documentName: model.filename, showBorder: !ci && !ni,
        viewBox: opts.viewBox || (selectedBounds ? padded(selectedBounds, 0.15, 20) : undefined),
        recordNodeIds: ci || ni ? records : undefined,
      }));
    }
    svg = darkDrawingSvg(svg, model.kind);
    state.renderBuilds = (state.renderBuilds || 0) + 1;
    return cachePut(state, key, svg);
  }
  async function parseLocal(arrayBuffer, filename, options) {
    var bytes;
    if (arrayBuffer instanceof ArrayBuffer) bytes = new Uint8Array(arrayBuffer);
    else if (ArrayBuffer.isView(arrayBuffer)) bytes = new Uint8Array(arrayBuffer.buffer, arrayBuffer.byteOffset, arrayBuffer.byteLength);
    else throw new Error('图纸文件内容无效');
    var drawing = isDrawingFile(bytes, filename), limit = drawing ? DRAWING_LIMIT : LIMIT;
    if (!bytes.length || bytes.length > limit) throw new Error('图纸超出离线读取限制');
    if (drawing) {
      if (!WORKER_CONTEXT && !(options && options.offThread === false)) throw new Error('CAD 图纸需要后台工作线程，请重新打开');
      var adapted = await drawingApi().parse(bytes, filename, { offThread: false });
      adapted.coverage = Object.assign({}, adapted.coverage, { execution: WORKER_CONTEXT ? 'worker' : 'main', readOnly: true });
      documents.set(adapted, { adapter: true, model: adapted, cache: new Map(), cacheBytes: 0 });
      return adapted;
    }
    var A = api();
    var compat = root.PowerTestEDA ? await root.PowerTestEDA.prepare(bytes,filename) : null;
    var input = compat && compat.bytes || bytes;
    var diagnostics = [], parsed;
    try { parsed = A.parseAltiumFile(input, { maxFileSize: LIMIT, maxDirectoryEntries: 65536, maxChainLength: 131072, onDiagnostic: function (d) { diagnostics.push(d); } }); }
    catch (error) {
      let recovered = null;
      if (input[0] === 0xd0 && input[1] === 0xcf && root.PowerTestEDA && !compat) {
        try { recovered = root.PowerTestEDA.oldPCB(bytes); } catch (_) {}
      }
      if (!recovered) throw new Error('无法读取此图纸：' + (error.message || '文件格式无效'));
      compat = recovered; diagnostics = [];
      parsed = A.parseAltiumFile(compat.bytes,{maxFileSize:LIMIT,maxDirectoryEntries:65536,maxChainLength:131072,onDiagnostic:function(d){diagnostics.push(d);}});
    }
    var d = parsed.document, pcb = d instanceof A.AltiumBinaryPcbDoc || d instanceof A.AltiumPcbDoc;
    if (!pcb && !(d instanceof A.AltiumSchDoc)) throw new Error('请选择 Altium PCB 或 SCH 图纸');
    // ASCII AltiumPcbDoc exposes primitive families through getRecordsByKind.
    // Match the binary API without changing any records or original bytes.
    if (pcb && !d.texts) {
      ['Text','Pad','Via','Track','Arc','Fill','Model','Region','Dimension'].forEach(function(key) {
        var name = key.toLowerCase() + 's';
        if (!d[name]) Object.defineProperty(d, name, {value:d.getRecordsByKind(key)});
      });
    }
    // Full ownership-graph validation is an audit operation, not an opening gate:
    // its quadratic traversal can stall large schematic sheets. The bounded
    // binary parser still rejects malformed containers, records and lengths.
    var model = { kind: pcb ? 'pcb' : 'sch', filename: String(filename || (pcb ? '图纸.PcbDoc' : '图纸.SchDoc')).split(/[\\/]/).pop(),
      format: pcb ? 'Altium PCB ' + (field(d.board, 'VERSION') || '') : 'Altium Schematic 5.0',
      sourceFormat: parsed.detection.container, svg: '', bounds: null, boardBounds: pcb ? rect(d.boardGeometry.outline.bounds) : null,
      contentBounds: pcb ? pcbContentBounds(d) : null, sourceViewBox: null,
      layers: [], components: [], nets: [], counts: { records: d.records.length }, warnings: diagnostics.map(function (v) { return v.message; }).filter(function (msg) { return !/^Preserved record without a RECORD field at line 1$/.test(msg); }),
      coverage: { dimension: '2d', readOnly: true, supports3d: Boolean(pcb && d.embeddedModels && d.embeddedModels.length > 0), unknownRecordsPreserved: true, exactAltiumAppearanceVerified: false, netIndex: pcb, validation: 'bounded-parser', execution: WORKER_CONTEXT ? 'worker' : 'main' },
    };
    if (!compat && parsed.detection.container === 'ascii') {
      // The native property writers require actual compound documents.
      compat={format:pcb?'Altium PCB 文本':'Altium 原理图文本',readOnly:true};
    }
    if (!compat && root.PowerTestEDA?.hasANSI(d.records)) {
      compat={format:pcb?'Altium PCB · 中文兼容':'Altium SCH · 中文兼容',readOnly:true};
    }
    if (compat) {
      model.format = compat.format || model.format;
      model.compatReadOnly = !!compat.readOnly;
      model.compatNotes = compat.warnings || [];
      model.compatPreview = compat.preview || null;
      model.warnings = model.compatNotes.concat(model.warnings);
      model.coverage.unknownRecordsPreserved = !model.compatReadOnly;
    }
    if (model.compatReadOnly && !d.records.length) throw new Error('没有可预览的记录');
    var owned = pcb ? [] : d.components.map(function (c) { return ownedTree(d, c); });
    var currentDesignators = new Map(), currentComments = new Map();
    if (pcb) d.texts.forEach(function (r) {
      var index = r.getNumber('COMPONENT');
      if (r.getBoolean('DESIGNATOR')) currentDesignators.set(index, pcbText(r));
      if (r.getBoolean('COMMENT')) currentComments.set(index, pcbText(r));
    });
    model.components = d.components.map(function (c, i) {
      var records = owned[i] || [], designator = c.designator || '', comment = c.comment || '';
      if (pcb) {
        designator = currentDesignators.get(i) || designator;
        comment = currentComments.get(i) || comment;
      } else records.forEach(function (r) {
        if (r.recordKind === '34' || field(r, 'NAME').toLowerCase() === 'designator') designator = field(r, 'TEXT') || designator;
        if (field(r, 'NAME').toLowerCase() === 'comment') comment = field(r, 'TEXT') || comment;
      });
      let symbolBounds = null;
      if (!pcb) {
        const placed = root.PowerTestEDA ? root.PowerTestEDA.visibleComponentRecords(d,c,records) : records;
        symbolBounds = schematicBounds(placed);
        if (symbolBounds && (!symbolBounds.width || !symbolBounds.height)) symbolBounds=padded(symbolBounds,0,5);
      }
      var component = { id: 'c' + i, designator: designator, comment: comment, footprint: pcb ? c.footprint || '' : c.libraryReference || '',
        position: c.position || null, sourceBounds: pcb ? rect(d.getComponentBounds(i)) : symbolBounds, bounds: null, side: pcb ? c.side : undefined };
      if (pcb) {
        component.footprintBounds = pcbFootprintBounds(A, d, i);
        component.description = field(c, 'DESCRIPTION');
        component.libraryReference = c.sourceLibraryReference || '';
      } else {
        component.libraryReference = c.libraryReference || field(c,'LIBREFERENCE');
        component.description = field(c,'COMPONENTDESCRIPTION');
        component.footprint = field(c,'FOOTPRINT') || component.footprint;
        for (const r of records) {
          const k=field(r,'NAME').toUpperCase();
          if(k==='FOOTPRINT' && field(r,'TEXT'))component.footprint=field(r,'TEXT');
          if(r.recordKind==='45' && /^PCBLIB$/i.test(field(r,'MODELTYPE')) && field(r,'MODELNAME'))
            component.footprint=field(r,'MODELNAME');
        }
      }
      return component;
    });
    // Schematic connectivity is expensive and is not needed to display a sheet.
    // Keep it explicit/lazy so opening the document never waits for graph indexing.
    var nets = pcb ? d.nets : [];
    model.nets = nets.map(function (n, i) { return { id: 'n' + i, name: pcb ? field(n, 'NAME') : n.names.join(' / ') || 'Net ' + (i + 1) }; });
    if (pcb) {
      ['pads', 'tracks', 'arcs', 'vias', 'fills', 'regions', 'polygons', 'texts', 'models'].forEach(function (key) { model.counts[key] = d[key] ? d[key].length : 0; });
      model.layers = Array.from(new Set(d.records.map(function (r) { return field(r, 'LAYER').toUpperCase(); }).filter(function (v) { return v && v !== 'UNKNOWN'; }))).map(function (id) {
        return { id: id, name: NAMES[id] || id.replace(/^MECHANICAL/, '机械层 '), color: COLORS[id] || (id.indexOf('MECHANICAL') === 0 ? '#ec4899' : '#f97316') };
      });
      var circuit = displacedCircuit(d, model.boardBounds);
      if (circuit) {
        model.detachedOutline = true;
        model.boardBounds = null;
        model.compatPreview = null;
        model.coverage.supports3d = false;
        var note = '板框与电路分离，已对准电路，仅显示二维图纸';
        model.warnings.unshift(note);
        model.compatNotes = [note].concat(model.compatNotes || []);
      }
      model.dimensionsMm = model.boardBounds && { width: model.boardBounds.width * 0.0254, height: model.boardBounds.height * 0.0254 };
    } else {
      ['pins', 'wires', 'labels', 'netLabels', 'ports', 'powerPorts', 'embeddedImages'].forEach(function (key) { model.counts[key] = d[key].length; });
    }
    model.counts.components = model.components.length; model.counts.nets = pcb ? model.nets.length : null;
    var visibleLayers = !!(options && options.initialVisibleLayers === true);
    var state = { document: d, owned: owned, nets: nets, initialVisibleLayers: visibleLayers,
      originalBytes: WORKER_CONTEXT && arrayBuffer instanceof ArrayBuffer ? bytes : bytes.slice() };
    documents.set(model, state);
    try {
      model.svg = render(model, initialRenderOptions(model, visibleLayers));
      if (!pcb && root.PowerTestEDA) {
        const page = root.PowerTestEDA.sheetLayout(d);
        if (page) model.sheetFrame = page;
        const image = root.PowerTestEDA.sheetImageNotice(d);
        for (const issue of [page,image]) {
          if (!issue || !issue.note) continue;
          if (issue.readOnly) {
            model.compatReadOnly = true;
            model.coverage.unknownRecordsPreserved = false;
          }
          model.compatNotes = [issue.note].concat(model.compatNotes || []);
          model.warnings.unshift(issue.note);
        }
      }
      rememberPreview(state, model);
      model.bounds = svgBounds(model.svg);
      model.coverage.unresolvedParameters = Array.from(new Set((model.svg.match(/>(=[^<]+)<\/text>/g) || []).map(function (v) { return v.slice(1, -7); })));
      var sourceView = pcb && model.contentBounds ? padded(model.contentBounds, 0.035, 0) : null;
      // Schematic serializer's default margin is 3.5% of the longer paper side.
      var margin = sourceView ? 0 : Math.max(model.bounds.width, model.bounds.height) / 1.07 * 0.035;
      if (!sourceView && model.sheetFrame) {
        const {x,y,width,height}=model.sheetFrame;
        sourceView={x,y,width,height};
      }
      if (!sourceView) sourceView = { x: 0, y: 0, width: model.bounds.width - 2 * margin, height: model.bounds.height - 2 * margin };
      model.sourceViewBox = Object.assign({}, sourceView);
      if (!model.contentBounds) model.contentBounds = Object.assign({}, sourceView);
      // Camera bounds use the default SVG's top-view, Y-down coordinate space.
      // Render the full content once; fitting the board changes only the camera.
      function toSvgBounds(b) { return b && { x: b.x - sourceView.x + margin, y: sourceView.y + sourceView.height - b.y - b.height + margin, width: b.width, height: b.height }; }
      model.boardViewBounds = toSvgBounds(circuit || model.boardBounds);
      model.contentViewBounds = toSvgBounds(model.contentBounds);
      model.components.forEach(function (c) {
        var b = c.sourceBounds;
        if (b) c.bounds = toSvgBounds(b);
      });
    }
    catch (error) { documents.delete(model); throw new Error('图纸无法显示：' + error.message); }
    return model;
  }
  function closedError() { var error = new Error('图纸已关闭'); error.code = 'CAD_DISPOSED'; return error; }
  function abortError() { var error = new Error('图纸操作已取消'); error.name = 'AbortError'; error.code = 'CAD_ABORTED'; return error; }
  function releaseState(state, error) {
    if (!state || state.disposed) return;
    state.disposed = true;
    if (state.worker) state.worker.terminate();
    if (state.timer) root.clearTimeout(state.timer);
    if (state.readyReject) state.readyReject(error || closedError());
    if (state.requests) { state.requests.forEach(function (request) { request.reject(error || closedError()); }); state.requests.clear(); }
    if (state.signal && state.onAbort) state.signal.removeEventListener('abort', state.onAbort);
    if (state.cache) state.cache.clear();
    state.previewSvg = null;
    if (state.editSession) state.editSession.dispose();
    if (state.model) documents.delete(state.model);
    state.document = null; state.nets = null; state.owned = null; state.originalBytes = null;
  }
  // Per-operation cancellation releases only this request. The document Worker
  // also serves the live 2D view, so abandoning a 3D warmup must not terminate it.
  function rpc(state, type, args, transfers, signal) {
    if (state.disposed) return Promise.reject(closedError());
    if (signal && signal.aborted) return Promise.reject(abortError());
    return new Promise(function (resolve, reject) {
      var id = ++state.sequence, settled = false;
      function finish(callback, value) {
        if (settled) return;
        settled = true;
        if (signal) signal.removeEventListener('abort', cancel);
        callback(value);
      }
      var request = { resolve: function (value) { finish(resolve, value); }, reject: function (error) { finish(reject, error); } };
      function cancel() {
        if (state.requests.get(id) !== request) return;
        state.requests.delete(id);
        request.reject(abortError());
      }
      state.requests.set(id, request);
      if (signal) {
        signal.addEventListener('abort', cancel, { once: true });
        if (signal.aborted) { cancel(); return; }
      }
      try { state.worker.postMessage({ id: id, type: type, args: args || {} }, transfers || []); }
      catch (error) { state.requests.delete(id); request.reject(error); }
    });
  }
  function waitForOperation(promise, signal) {
    if (!signal) return promise;
    return new Promise(function (resolve, reject) {
      var settled = false;
      function finish(callback, value) {
        if (settled) return;
        settled = true; signal.removeEventListener('abort', cancel); callback(value);
      }
      function cancel() { finish(reject, abortError()); }
      signal.addEventListener('abort', cancel, { once: true });
      Promise.resolve(promise).then(function (value) { finish(resolve, value); }, function (error) { finish(reject, error); });
      if (signal.aborted) cancel();
    });
  }
  async function parse(arrayBuffer, filename, options) {
    var opts = options || {}, signal = opts.signal;
    if (signal && signal.aborted) throw abortError();
    if (WORKER_CONTEXT || opts.offThread === false || typeof root.Worker !== 'function' || !workerBase || typeof root.URL !== 'function') {
      return parseLocal(arrayBuffer, filename, opts);
    }
    var state = { remote: true, requests: new Map(), sequence: 0, signal: signal, cache: new Map(), cacheBytes: 0,
      disposed: false, initialVisibleLayers: opts.initialVisibleLayers === true };
    try {
      state.worker = new root.Worker(new root.URL('cad-worker.js', workerBase).href);
      var ready = new Promise(function (resolve, reject) { state.readyResolve = resolve; state.readyReject = reject; });
      state.worker.onmessage = function (event) {
        var message = event.data || {};
        if (message.type === 'ready') { root.clearTimeout(state.timer); state.started = true; state.readyResolve(); return; }
        var request = state.requests.get(message.id);
        if (!request) return;
        state.requests.delete(message.id);
        if (message.ok) request.resolve(message.value);
        else { var error = new Error(message.error && message.error.message || '图纸后台处理失败'); error.code = message.error && message.error.code; request.reject(error); }
      };
      state.worker.onerror = function (event) {
        var error = new Error(event.message || '离线工作线程不可用'); error.code = state.started ? 'CAD_WORKER_ERROR' : 'CAD_WORKER_BOOT';
        releaseState(state, error);
      };
      // Cold WebViews can need well over10s to load the packaged parser. Keep
      // waiting off the renderer thread; cancellation still terminates promptly.
      state.timer = root.setTimeout(function () { var error = new Error('后台图纸解析器启动超时，请重试'); error.code = 'CAD_WORKER_BOOT'; releaseState(state, error); }, 120000);
      if (signal) {
        state.onAbort = function () { releaseState(state, abortError()); };
        signal.addEventListener('abort', state.onAbort, { once: true });
      }
      await ready;
      var source = arrayBuffer instanceof ArrayBuffer ? new Uint8Array(arrayBuffer) : ArrayBuffer.isView(arrayBuffer) ? new Uint8Array(arrayBuffer.buffer, arrayBuffer.byteOffset, arrayBuffer.byteLength) : null;
      if (!source || !source.byteLength || source.byteLength > (isDrawingFile(source, filename) ? DRAWING_LIMIT : LIMIT)) throw new Error('图纸超出离线读取限制');
      // Transfer a private copy: keep the caller's original buffer usable and immutable.
      var bytes = source.slice().buffer;
      var model = await rpc(state, 'parse',
        { bytes: bytes, filename: filename, initialVisibleLayers: state.initialVisibleLayers }, [bytes]);
      if (signal && signal.aborted) throw abortError();
      state.model = model; documents.set(model, state);
      rememberPreview(state, model);
      cachePut(state, state.previewKey, model.svg);
      return model;
    } catch (error) {
      releaseState(state, error);
      // A failed Worker must not turn a user action into synchronous main-thread
      // parsing. Report the real failure so the viewer remains usable for retry.
      throw error;
    }
  }
  async function renderAsync(model, options) {
    var state = documents.get(model), key = optionKey(options);
    if (!state || state.disposed) throw closedError();
    var cached = cachedSvg(state, key);
    if (cached) return cached;
    if (!state.remote) return render(model, options);
    if (!state.rendering) state.rendering = new Map();
    if (state.rendering.has(key)) return state.rendering.get(key);
    // Send only canonical render data; UI AbortSignals stay on the caller side.
    var generation = state.renderGeneration || 0;
    var promise = rpc(state, 'render', { options: JSON.parse(key) }).then(function (svg) {
      if (state.disposed) throw closedError();
      return generation === (state.renderGeneration || 0) ? cachePut(state, key, svg) : svg;
    }).finally(function () { if (state.rendering.get(key) === promise) state.rendering.delete(key); });
    state.rendering.set(key, promise); return promise;
  }
  async function indexNets(model) {
    var state = documents.get(model); if (!state || state.disposed) throw closedError();
    if (state.remote) {
      var nets = await rpc(state, 'indexNets'); model.nets = nets; model.counts.nets = nets.length; model.coverage.netIndex = true; return nets;
    }
    if (state.adapter) return [];
    if (!model.coverage.netIndex) {
      state.nets = state.document.netGraph.nets;
      model.nets = state.nets.map(function (n, i) { return { id: 'n' + i, name: n.names.join(' / ') || 'Net ' + (i + 1) }; });
      model.counts.nets = model.nets.length; model.coverage.netIndex = true;
    }
    return model.nets;
  }
  /* Independently written adapter metadata helpers. No parser or user file mutation.
   * Paste inside cad-core closure (A, d, output), or require() for audit checks.
   * Deliberate Altium scope subset: All, IsPad, IsVia, False / None only.
   * Unsupported expressions remain unknown; they never fall through to a lower
   * priority match that they might override. No eval or manual-cache-as-rule.
   */
  function extendPcb3DMetadata(A, d, output) {
    function raw(r, key) { return r.getCaseInsensitive(key); }
    function values(r) { var out = {}; r.fields.forEach(function (v) { out[v.key] = v.value; }); return out; }
    function bool(r, key) { var value = r.getBoolean(key); return typeof value === 'boolean' ? value : null; }
    function mil(r, key) {
      var value = r.getAltiumMeasurement(key), number = value ? value.toMils() : null;
      return Number.isFinite(number) ? number : null;
    }
    function points(contour) { return (contour && contour.points || []).map(function (p) { return { x: p.x, y: p.y }; }); }
    function copperLayerName(value) {
      var text = String(value || '').toUpperCase().replace(/[\s_-]+/g, '');
      if (text === 'TOP' || text === 'TOPLAYER') return 'TOP';
      if (text === 'BOTTOM' || text === 'BOTTOMLAYER') return 'BOTTOM';
      var middle = /^(?:MID|MIDLAYER)([1-9]\d*)$/.exec(text);
      if (middle && Number(middle[1]) <= 30) return 'MID' + Number(middle[1]);
      return null;
    }
    function physicalCopperLayers() {
      var stack = new Map(), found = [];
      (d.board && d.board.fields || []).forEach(function (f) {
        var match = /^V9_STACK_LAYER(\d+)_(LAYERID|COPTHICK)$/i.exec(f.key);
        if (!match) return;
        var index = Number(match[1]), entry = stack.get(index) || {};
        entry[match[2].toUpperCase()] = f.value;
        stack.set(index, entry);
      });
      Array.from(stack.keys()).sort(function (a, b) { return a - b; }).forEach(function (index) {
        var entry = stack.get(index), id = Number(entry.LAYERID), name = null;
        // Only actual copper entries, identified by their stored copper thickness
        // and Altium V9 signal-layer identifier, participate. Display names may
        // be user labels such as GND / SIGNAL and are not canonical layer names.
        if (!Object.prototype.hasOwnProperty.call(entry, 'COPTHICK') || !Number.isSafeInteger(id)) return;
        if (id === 0x01000001) name = 'TOP';
        else if (id === 0x0100ffff) name = 'BOTTOM';
        else if (id > 0x01000001 && id <= 0x0100001f) name = 'MID' + (id - 0x01000001);
        if (name && found.indexOf(name) < 0) found.push(name);
      });
      if (found.length) return found;
      // Older formats may omit V9 stack metadata. Only observed canonical copper
      // layers from the document index are used; no fixed two/four-layer template.
      if (d.index && d.index.byLayer && typeof d.index.byLayer.keys === 'function') {
        Array.from(d.index.byLayer.keys()).forEach(function (layer) {
          var name = copperLayerName(layer);
          if (name && found.indexOf(name) < 0) found.push(name);
        });
      }
      return found;
    }
    var copperLayers = physicalCopperLayers();
    function scope(expression, record) {
      var text = String(expression || '').trim().toUpperCase();
      if (text === 'ALL') return true;
      if (text === 'ISPAD') return record.recordKind === 'Pad';
      if (text === 'ISVIA') return record.recordKind === 'Via';
      if (text === 'FALSE' || text === 'NONE') return false;
      return null;
    }
    var maskRules = (d.rules || []).map(function (record, index) {
      return { record: record, index: index, priority: record.getNumber('PRIORITY') };
    }).filter(function (rule) { return String(raw(rule.record, 'RULEKIND')).toUpperCase() === 'SOLDERMASKEXPANSION'; });
    function resolveRule(record) {
      var candidates = [], unknown = [];
      maskRules.forEach(function (rule) {
        var enabled = bool(rule.record, 'ENABLED');
        if (enabled === false) return;
        var one = scope(raw(rule.record, 'SCOPE1EXPRESSION'), record), two = scope(raw(rule.record, 'SCOPE2EXPRESSION'), record);
        if (one === false || two === false) return;
        if (enabled !== true || one !== true || two !== true || !Number.isFinite(rule.priority) || rule.priority < 1) unknown.push(rule);
        else candidates.push(rule);
      });
      candidates.sort(function (a, b) { return a.priority - b.priority; });
      var chosen = candidates[0];
      if (!chosen) return null;
      // Unknown/equal priority can change Altium's result. Report unresolved.
      if (unknown.some(function (r) { return !Number.isFinite(r.priority) || r.priority <= chosen.priority; }) || candidates.some(function (r) { return r !== chosen && r.priority === chosen.priority; })) return null;
      return chosen;
    }
    function solderMask(record) {
      var mode = String(raw(record, 'SOLDERMASKEXPANSIONMODE') || '').trim().toUpperCase();
      var expansion = null, source = 'unresolved', rule = null;
      if (mode === 'MANUAL') { expansion = mil(record, 'SOLDERMASKEXPANSION_MANUAL'); if (expansion !== null) source = 'manual'; }
      else if (mode === 'RULE' || (!mode && record.recordKind === 'Via')) {
        rule = resolveRule(record);
        if (rule) { expansion = mil(rule.record, 'EXPANSION'); if (expansion !== null) source = 'rule'; }
      }
      function side(name) {
        var tented = bool(record, 'TENTED' + name);
        if (tented === null) tented = bool(record, 'TENTING' + name);
        if (tented === null && rule) tented = bool(rule.record, 'ISTENTING' + name);
        return { tented: tented, expansionMil: expansion, source: source,
          ruleIndex: source === 'rule' ? rule.index : null,
          ruleName: source === 'rule' ? String(raw(rule.record, 'NAME') || '') : null };
      }
      return { top: side('TOP'), bottom: side('BOTTOM') };
    }
    function padGeometry(record, layer) {
      var rawLayer = String(record.layer || '').toUpperCase().replace(/[\s_-]+/g, '');
      var recordLayer = copperLayerName(record.layer);
      if (rawLayer !== 'MULTILAYER' && recordLayer !== layer) return null;
      // The requestedLayers + useRequestedLayerGeometry arguments are essential:
      // the parser default geometry is the top pad, even for bottom-only queries.
      return A.getAltiumPcbPadGeometry({ record: record, requestedLayers: [layer], useRequestedLayerGeometry: true });
    }
    output.rules = (d.rules || []).map(function (r, index) {
      return { index: index, fields: values(r), fieldEntries: r.fields.map(function (f) { return { key: f.key, value: f.value }; }) };
    });
    (d.pads || []).forEach(function (r, i) {
      output.pads[i].geometryByLayer = {};
      copperLayers.forEach(function (layer) { output.pads[i].geometryByLayer[layer] = padGeometry(r, layer); });
      output.pads[i].solderMask = solderMask(r);
    });
    (d.vias || []).forEach(function (r, i) { output.vias[i].solderMask = solderMask(r); });
    (d.regions || []).forEach(function (r, i) {
      var geometry = r.geometry, index = r.polygonIndex;
      output.regions[i].outline = points(geometry.outline);
      output.regions[i].holes = geometry.holes.map(points);
      output.regions[i].polygonIndex = Number.isSafeInteger(index) && index >= 0 && index < d.polygons.length ? index : null;
      output.regions[i].regionKind = r.regionKind || null;
      output.regions[i].isBoardCutout = r.isBoardCutout === true;
      output.regions[i].isPolygonCutout = r.isPolygonCutout === true;
      // Some binary files expose poured regions as recordKind Region, not
      // RegionFill, so isGeneratedPour alone does not identify generated copper.
      output.regions[i].isGeneratedPour = r.isGeneratedPour === true;
    });
    output.polygons = (d.polygons || []).map(function (r, index) {
      return { index: index, fields: values(r), outline: A.getPcbVertexPoints(r).map(function (p) { return { x: p.x, y: p.y }; }),
        boundaryOnly: true, shelved: r.shelved === true };
    });
    return output;
  }
  async function get3DSource(model) {
    var state = documents.get(model); if (!state || state.disposed) throw closedError();
    if (state.remote) return rpc(state, 'get3DSource');
    if (model.kind !== 'pcb') throw new Error('3D仅适用于PCB图纸');
    var A = api(), d = state.document, models = [], total = 0, warnings = [];
    var modelRecords = d.models || [];
    for (var i = 0; i < modelRecords.length; i++) {
      var record = modelRecords[i], embedded = (d.embeddedModels || []).find(function (item) { return item.record === record; });
      var item = { index: i, id: record.id || field(record, 'ID'), fields: fields(record), bytes: null, error: null };
      try {
        if (!embedded) throw new Error('原图纸未嵌入此模型');
        var bytes = await embedded.getDecompressedBytes({ maximumOutputSize: Math.min(16 * 1024 * 1024, 64 * 1024 * 1024 - total) });
        if (bytes.byteLength > 16 * 1024 * 1024 || total + bytes.byteLength > 64 * 1024 * 1024) throw new Error('嵌入模型超出离线内存限制');
        item.bytes = bytes.slice(); total += item.bytes.byteLength;
      } catch (error) { item.error = error.message; warnings.push('模型' + i + ': ' + error.message); }
      models.push(item);
    }
    return build3DSource(model, state, models, warnings);
  }
  // The physical projection is shared with the legacy complete source. It must
  // retain per-layer pad/mask/pour metadata and native (non-STEP) body records.
  function build3DSource(model, state, models, warnings) {
    var A = api(), d = state.document, modelRecords = d.models || [];
    var thickness = null;
    ['BOARDTHICKNESS', 'THICKNESS', 'TOTALTHICKNESS'].some(function (key) { var value = measure(d.board, key, null); if (value !== null && value > 0) { thickness = value; return true; } return false; });
    var output = { units: 'mil', outline: model.detachedOutline ? [] : model.compatPreview ? model.compatPreview.outline : d.boardGeometry.outline.points.map(function (p) { return { x: p.x, y: p.y }; }),
      cutouts: d.boardGeometry.cutouts.map(function (region) { return { outline: region.outline.points.map(function (p) { return { x: p.x, y: p.y }; }), holes: region.holes.map(function (hole) { return hole.points.map(function (p) { return { x: p.x, y: p.y }; }); }) }; }),
      thicknessMil: thickness, boardFields: fields(d.board), models: models, warnings: warnings,
      components: d.components.map(function (c, index) { return { index: index, id: 'c' + index, designator: model.components[index].designator, position: c.position, rotation: c.rotation, side: c.side, fields: fields(c) }; }),
      bodies: (d.componentBodies || []).map(function (body, index) {
        var linked = d.getModelForComponentBody(body), embedded = d.getEmbeddedModelForComponentBody(body), component = d.getComponentForRecord(body), componentIndex = component ? d.components.indexOf(component) : null;
        return { index: index, componentIndex: componentIndex, side: component && component.side, modelIndex: embedded ? modelRecords.indexOf(embedded.record) : linked ? modelRecords.indexOf(linked) : null,
          position: body.modelPosition, rotation2d: body.modelRotation2d, rotation3d: body.modelRotation3d, standoffMil: body.standoffHeightMils, heightMil: body.overallHeightMils,
          outline: A.getPcbVertexPoints(body).map(function (p) { return { x: p.x, y: p.y }; }), fields: fields(body) };
      }),
    };
    ['pads', 'tracks', 'arcs', 'vias', 'fills', 'regions'].forEach(function (family) { output[family] = (d[family] || []).map(function (r) {
      var value = { fields: fields(r) };
      if (family === 'pads') { try { value.geometry = A.getAltiumPcbPadGeometry({ record: r }); } catch (_) { } }
      if (family === 'regions') value.outline = A.getPcbVertexPoints(r).map(function (p) { return { x: p.x, y: p.y }; });
      return value;
    }); });
    return extendPcb3DMetadata(A, d, output);
  }
  function pcb3DState(model, signal) {
    if (signal && signal.aborted) throw abortError();
    var state = documents.get(model);
    if (!state || state.disposed) throw closedError();
    if (model.kind !== 'pcb') throw new Error('3D仅适用于PCB图纸');
    return state;
  }
  async function get3DBoardSource(model, options) {
    var signal = options && options.signal, state = pcb3DState(model, signal);
    if (state.remote) return rpc(state, 'get3DBoardSource', {}, undefined, signal);
    var d = state.document, embedded = d.embeddedModels || [];
    var models = (d.models || []).map(function (record, index) {
      var available = embedded.some(function (item) { return item.record === record; });
      return { index: index, id: record.id || field(record, 'ID'), fields: fields(record), bytes: null,
        error: available ? null : '原图纸未嵌入此模型', embedded: available };
    });
    var result = build3DSource(model, state, models, []);
    pcb3DState(model, signal);
    return result;
  }
  async function get3DModelBytes(model, index, options) {
    var opts = options || {}, state = pcb3DState(model, opts.signal);
    if (!Number.isSafeInteger(index) || index < 0) throw new RangeError('嵌入模型索引无效');
    // Callers pass the remaining 64MiB session budget; a single inflate never
    // exceeds 16MiB. Zero/invalid remaining budgets fail before decompression.
    var budget = opts.maximumOutputSize === undefined ? 16 * 1024 * 1024 : opts.maximumOutputSize;
    if (!Number.isSafeInteger(budget) || budget <= 0 || budget > 64 * 1024 * 1024) throw new RangeError('嵌入模型剩余内存预算无效');
    var maximum = Math.min(16 * 1024 * 1024, budget);
    if (state.remote) return rpc(state, 'get3DModelBytes', { index: index, maximumOutputSize: maximum }, undefined, opts.signal);
    var d = state.document, record = (d.models || [])[index];
    if (!record) throw new RangeError('嵌入模型索引无效');
    var embedded = (d.embeddedModels || []).find(function (item) { return item.record === record; });
    if (!embedded) throw new Error('原图纸未嵌入此模型');
    var bytes = await waitForOperation(embedded.getDecompressedBytes({ maximumOutputSize: maximum }), opts.signal);
    pcb3DState(model, opts.signal);
    if (!(bytes instanceof Uint8Array) || !bytes.byteLength || bytes.byteLength > maximum) throw new Error('嵌入模型超出离线内存限制');
    // Transfer only a private copy, never parser/source/cache-owned storage.
    return bytes.slice();
  }
  async function exportDxf(model) {
    var state = documents.get(model); if (!state || state.disposed) throw closedError();
    if (model.kind !== 'dwg' && model.kind !== 'dxf') throw new Error('此图纸不支持转为 DXF');
    if (state.remote) return rpc(state, 'exportDxf');
    return drawingApi().exportDxf(model);
  }
  function editStateFor(model) {
    var state = documents.get(model); if (!state || state.disposed) throw closedError();
    return state;
  }
  function resetEditCache(state, model) {
    state.renderGeneration = (state.renderGeneration || 0) + 1;
    if (state.cache) state.cache.clear(); state.cacheBytes = 0;
    if (state.rendering) state.rendering.clear();
    rememberPreview(state, model);
    cachePut(state, state.previewKey, model.svg);
  }
  function receiveEdit(model, state, result) {
    if (state.disposed) throw closedError();
    if (!result || !result.editState) throw new Error('后台编辑结果无效');
    if (result.model) { Object.assign(model, result.model); resetEditCache(state, model); }
    state.editProjection = JSON.parse(JSON.stringify(result.editState));
    return JSON.parse(JSON.stringify(state.editProjection));
  }
  async function beginEdit(model) {
    if (model.compatReadOnly) { var e = new Error('兼容预览不支持回写'); e.code='CAD_EDIT_UNSUPPORTED'; throw e; }
    var state = editStateFor(model);
    if (state.editSession) return state.editSession.getState();
    if (state.editProjection) return JSON.parse(JSON.stringify(state.editProjection));
    if (state.editOpening) return state.editOpening;
    state.editOpening = (async function () {
      if (state.remote) return receiveEdit(model, state, await rpc(state, 'beginEdit'));
      if (state.adapter || (model.kind !== 'sch' && model.kind !== 'pcb')) { var unsupported = new Error('当前图纸不支持原生属性编辑'); unsupported.code = 'CAD_EDIT_UNSUPPORTED'; throw unsupported; }
      var writer = model.kind === 'sch' ? root.PowerTestSchWriter : root.PowerTestPcbWriter;
      var inspect = writer && (writer.describe || writer.inspect);
      if (!writer || !inspect || !root.PowerTestCadEditSession) { var unavailable = new Error('原生图纸编辑模块未加载'); unavailable.code = 'CAD_EDIT_UNAVAILABLE'; throw unavailable; }
      var deps = { cfb: root.CFB || root.PowerTestCFB };
      state.editSession = root.PowerTestCadEditSession.create({ bytes: state.originalBytes, filename: model.filename, kind: model.kind,
        inspect: function (bytes) { return inspect(bytes, deps); },
        write: function (bytes, commands) { return writer.write(bytes, commands, deps); },
        parse: async function (bytes) {
          var prepared = await parseLocal(bytes, model.filename,
            { offThread: false, initialVisibleLayers: state.initialVisibleLayers });
          // Property edits do not remove connectivity. Retain an existing net
          // selection by rebuilding an index the viewer had already requested.
          if (model.coverage.netIndex && !prepared.coverage.netIndex) await indexNets(prepared);
          return prepared;
        },
        commit: function (prepared) {
          if (state.disposed) { documents.delete(prepared); throw closedError(); }
          var parsed = documents.get(prepared);
          state.document = parsed.document; state.owned = parsed.owned; state.nets = parsed.nets;
          Object.assign(model, prepared); model.coverage.readOnly = !state.editSession.getState().editable;
          documents.delete(prepared); resetEditCache(state, model);
        }
      });
      var projection = state.editSession.getState();
      model.coverage.readOnly = !projection.editable;
      return projection;
    })();
    try { return await state.editOpening; } finally { state.editOpening = null; }
  }
  function getEditState(model) {
    var state = editStateFor(model);
    return state.editSession ? state.editSession.getState() : state.editProjection ? JSON.parse(JSON.stringify(state.editProjection)) : null;
  }
  async function changeEdit(model, operation, request) {
    var state = editStateFor(model);
    if (!state.editSession && !state.editProjection) await beginEdit(model);
    if (state.remote) return receiveEdit(model, state, await rpc(state, operation, { request: request }));
    return state.editSession[operation === 'applyEdit' ? 'apply' : operation === 'undoEdit' ? 'undo' : 'redo'](request);
  }
  async function exportEdited(model) {
    var state = editStateFor(model);
    if (!state.editSession && !state.editProjection) await beginEdit(model);
    return state.remote ? rpc(state, 'exportEdited') : state.editSession.export();
  }
  async function markEditSaved(model, request) {
    var state = editStateFor(model);
    if (!state.editSession && !state.editProjection) await beginEdit(model);
    if (state.remote) return receiveEdit(model, state, await rpc(state, 'markEditSaved', { request: request }));
    return state.editSession.markSaved(request);
  }
  async function debugStats(model) {
    var state = documents.get(model); if (!state || state.disposed) throw closedError();
    if (state.remote) return Object.assign(await rpc(state, 'stats'), { mainCacheHits: state.cacheHits || 0, mainCacheEntries: state.cache.size });
    if (state.adapter) return Object.assign({}, await drawingApi().debugStats(model), { execution: WORKER_CONTEXT ? 'worker' : 'main' });
    return { execution: WORKER_CONTEXT ? 'worker' : 'main', renderBuilds: state.renderBuilds || 0, cacheHits: state.cacheHits || 0, focusTransforms: state.focusTransforms || 0, cacheEntries: state.cache ? state.cache.size : 0, cacheBytes: state.cacheBytes || 0 };
  }
  root.PowerTestCad = Object.freeze({ parse: parse, render: render, renderAsync: renderAsync, bounds: svgBounds,
    locate: function (model, selection) { if (!documents.has(model)) throw new Error('图纸已关闭'); var c = model.components.find(function (v) { return v.id === selection.componentId; }); if (!c || !c.bounds) throw new Error('元件没有可定位的图形'); return Object.assign({}, c.bounds); },
    fitBounds: function (model, options) { if (!documents.has(model)) throw closedError(); var fit = options && options.fit || 'board'; if (fit !== 'board' && fit !== 'all' && fit !== 'content') throw new Error('图纸适配范围无效'); return Object.assign({}, fit === 'board' && model.boardViewBounds || model.bounds); },
    indexNets: indexNets, get3DSource: get3DSource, get3DBoardSource: get3DBoardSource, get3DModelBytes: get3DModelBytes, exportDxf: exportDxf, debugStats: debugStats,
    beginEdit: beginEdit, getEditState: getEditState,
    applyEdit: function (model, request) { return changeEdit(model, 'applyEdit', request); },
    undoEdit: function (model, request) { return changeEdit(model, 'undoEdit', request); },
    redoEdit: function (model, request) { return changeEdit(model, 'redoEdit', request); },
    exportEdited: exportEdited, markEditSaved: markEditSaved,
    dispose: function (model) { var state = documents.get(model); if (state && state.adapter) drawingApi().dispose(model); releaseState(state); documents.delete(model); }, version: 'powertest-drawings-4', maxFileBytes: DRAWING_LIMIT });
})(typeof window === 'object' ? window : globalThis);
