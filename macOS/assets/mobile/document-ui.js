(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const EXTERNAL = /^(archive|pdf|sheet|waveform)$/;
  const CAD = /^(pcb|sch|dwg|dxf)$/;
  const labels = {archive: 'ZIP', pdf: 'PDF', sheet: '表格', model3d:'3D', pcb: 'PCB', sch: 'SCH', dwg: 'DWG', dxf: 'DXF'};
  let api = {}, elements, documents = [], current = null, context = [], active = false;
  let ready = false, entered = false, revision = 0, abort = null, fullscreen = false;
  let archivePath = '', archiveData = null, archivePending = false, archiveOperation = '';
  let archiveOpenTarget = null;
  const abandonedEntries = new Map();
  let pdf = null, pdfPage = 0, pdfRequestedWidth = 0, pageRevision = 0;
  let workbook = null, sheetIndex = 0, sheetLayout = null, gridFrame = 0, resizeObserver = null;
  let gridWindow = '', gridHeaders = [];
  const sheetImageNodes = new Map();
  const sheetDrawingNodes = new Map();
  let view = {scale: 1, width: 1, height: 1, fit: false};
  const pointers = new Map();
  let drag = null;
  let releaseWaveform = null, waveformFrame = null;

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = String(text);
    return element;
  }
  function button(label, action, className) {
    const element = node('button', className || 'quiet-button', label);
    element.type = 'button'; element.dataset.documentAction = action;
    return element;
  }
  function finite(value, fallback) { const number = Number(value); return Number.isFinite(number) ? number : fallback; }
  function clamp(value, min, max) { return Math.max(min, Math.min(max, value)); }
  function parentPath(path) { const parts = String(path || '').split('/').filter(Boolean); parts.pop(); return parts.join('/'); }
  function formatSize(value) {
    const bytes = finite(value, 0);
    return bytes < 1024 ? bytes + ' B' : bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB';
  }
  function describe(kind) { return kind === 'archive' ? '压缩包' : kind === 'pdf' ? 'PDF' : kind === 'sheet' ? '表格' : kind === 'waveform' ? '示波器波形' : labels[kind] || '文件'; }
  function findDoc(id) { return documents.find((doc) => doc.id === String(id)) || null; }
  function request(action, payload) {
    return typeof api.request === 'function' ? api.request(action, payload) : Promise.reject(new Error('应用连接暂不可用'));
  }
  function init(options) {
    if (elements) return;
    api = options || {};
    const ids = ['document-viewer', 'document-name', 'document-meta', 'document-back', 'document-fullscreen',
      'document-breadcrumbs', 'document-archive', 'document-entries', 'document-status', 'document-error',
      'document-error-copy', 'document-retry', 'document-surface', 'document-sizer', 'document-content',
      'document-pdf-image', 'document-sheet-grid', 'document-sheet-tabs', 'document-page-controls',
      'document-page-input', 'document-page-count', 'document-page-previous', 'document-page-next',
      'document-fit', 'document-notice', 'document-notice-copy', 'document-fullscreen-exit'];
    elements = {}; ids.forEach((id) => { elements[id] = $(id); });
    elements['document-fit'].replaceChildren(icon('fit'));
    elements['document-viewer'].addEventListener('click', onClick);
    elements['document-page-input'].addEventListener('change', () => {
      const value = Number(elements['document-page-input'].value);
      if (pdf && Number.isInteger(value) && value >= 1 && value <= pdf.pages) loadPdfPage(value - 1);
      else updatePageControls();
    });
    const surface = elements['document-surface'];
    surface.addEventListener('scroll', queueGrid, {passive: true});
    surface.addEventListener('pointerdown', onPointerDown);
    surface.addEventListener('pointermove', onPointerMove);
    surface.addEventListener('pointerup', onPointerEnd);
    surface.addEventListener('pointercancel', onPointerEnd);
    surface.addEventListener('lostpointercapture', onPointerEnd);
    surface.addEventListener('dblclick', (event) => event.preventDefault());
    surface.addEventListener('wheel', (event) => {
      if (!event.ctrlKey || !current || !/^(pdf|sheet)$/.test(current.kind)) return;
      event.preventDefault(); const rect = surface.getBoundingClientRect();
      zoomAt(view.scale * Math.exp(-event.deltaY * .01), event.clientX - rect.left, event.clientY - rect.top);
    }, {passive: false});
    if (typeof ResizeObserver === 'function') {
      resizeObserver = new ResizeObserver(() => {
        if (!active || !entered) return;
        if (view.fit && current && current.kind === 'pdf') fit(); else updateSurface();
      });
      resizeObserver.observe(surface);
    }
  }
  function onClick(event) {
    const target = event.target.closest('[data-document-action]');
    if (!target || target.disabled) return;
    switch (target.dataset.documentAction) {
      case 'back': if (!back() && api.library) api.library(); break;
      case 'folder': openArchiveFolder(target.dataset.path || ''); break;
      case 'entry': openArchiveEntry(target.dataset.path || ''); break;
      case 'unsupported': if (api.toast) api.toast(target.dataset.reason || '暂不支持此文件格式'); break;
      case 'ancestor': openAncestor(Number(target.dataset.level)); break;
      case 'retry': if (current) open(current, {force: true}); break;
      case 'previous': if (pdf) loadPdfPage(pdfPage - 1); break;
      case 'next': if (pdf) loadPdfPage(pdfPage + 1); break;
      case 'sheet': selectSheet(Number(target.dataset.sheet)); break;
      case 'fullscreen': if (api.fullscreen) api.fullscreen(); break;
      case 'fit': fit(); break;
    }
  }
  function setDocuments(values) {
    documents = Array.isArray(values) ? values : [];
    context = context.filter((entry) => !!findDoc(entry.id));
  }
  function ensureContext(doc) {
    if (!doc || !doc.archive_parent) { context = []; return; }
    const parentId = String(doc.archive_parent);
    const at = context.findIndex((entry) => entry.id === parentId);
    if (at >= 0) { context = context.slice(0, at + 1); return; }
    const ancestors = [], seen = new Set([doc.id]);
    let child = doc;
    while (child && child.archive_parent && !seen.has(String(child.archive_parent))) {
      const parent = findDoc(child.archive_parent);
      if (!parent) break;
      seen.add(parent.id);
      ancestors.unshift({id: parent.id, name: parent.name, path: parentPath(child.archive_path)});
      child = parent;
    }
    context = ancestors;
  }
  function activateCad(doc) {
    ensureContext(doc); closeWork(); current = doc; active = false; ready = false;
    if (elements) { elements['document-viewer'].hidden = true; setFullscreen(false); }
  }
  function open(doc, options) {
    if (!elements || !doc || !EXTERNAL.test(doc.kind)) return;
    const same = current && current.id === doc.id;
    ensureContext(doc);
    active = true; current = doc;
    if (same && ready && !(options && options.force)) { show(); renderBreadcrumbs(); return; }
    closeWork(); current = doc; active = true; ready = false;
    const token = ++revision;
    elements['document-viewer'].classList.toggle('document-kind-waveform', doc.kind === 'waveform');
    elements['document-viewer'].classList.toggle('document-kind-sheet', doc.kind === 'sheet');
    elements['document-name'].textContent = doc.name;
    elements['document-meta'].textContent = describe(doc.kind);
    elements['document-error'].hidden = true;
    elements['document-notice'].hidden = true;
    elements['document-archive'].hidden = doc.kind !== 'archive';
    elements['document-surface'].hidden = doc.kind === 'archive' || doc.kind === 'waveform';
    elements['document-sheet-tabs'].hidden = true;
    elements['document-page-controls'].hidden = true;
    elements['document-fit'].hidden = doc.kind === 'archive' || doc.kind === 'waveform';
    elements['document-fullscreen'].hidden = fullscreen;
    elements['document-pdf-image'].hidden = doc.kind !== 'pdf';
    elements['document-sheet-grid'].hidden = doc.kind !== 'sheet';
    elements['document-fullscreen-exit'].hidden = !fullscreen;
    show(); renderBreadcrumbs(); setStatus('正在打开…');
    if (doc.kind === 'waveform') {
      openWaveform(doc, token);
    } else if (doc.kind === 'archive') {
      archivePath = options && options.archivePath != null ? String(options.archivePath) : same ? archivePath : '';
      openArchiveFolder(archivePath);
    } else if (doc.kind === 'pdf') {
      request('cad.pdf.info', {id: doc.id}).then((value) => {
        if (!valid(token)) return;
        if (!value || !Number.isInteger(Number(value.pages)) || Number(value.pages) < 1) throw new Error('PDF 没有可读取的页面');
        pdf = {pages: Number(value.pages), width: finite(value.width, 1), height: finite(value.height, 1)};
        elements['document-page-controls'].hidden = false;
        loadPdfPage(0);
      }).catch((error) => { if (valid(token)) fail(error); });
    } else {
      abort = typeof AbortController === 'function' ? new AbortController() : null;
      const signal = abort ? abort.signal : undefined;
      fetchDocument(doc, signal).then((bytes) => {
        if (!valid(token)) return null;
        if (!window.PowerTestSheets || typeof window.PowerTestSheets.parse !== 'function') throw new Error('表格组件未就绪');
        return window.PowerTestSheets.parse(bytes, doc.name, {signal: signal});
      }).then((value) => {
        if (!valid(token) || !value) return;
        if (!Array.isArray(value.sheets) || !value.sheets.length) throw new Error('表格没有可读取的工作表');
        workbook = value; sheetIndex = Math.max(0, value.sheets.findIndex((sheet) => !sheet.hidden));
        renderSheetTabs(); selectSheet(sheetIndex); ready = true; setStatus('');
        const warnings = Array.isArray(value.warnings) ? value.warnings.filter(Boolean).map(String) : [];
        showNotice(warnings);
        notifyReady();
      }).catch((error) => { if (valid(token) && !(error && error.name === 'AbortError')) fail(error); });
    }
  }
  function fetchDocument(doc, signal) {
    if (typeof api.readDocument === 'function') {
      return Promise.resolve().then(() => api.readDocument(doc, signal));
    }
    let url;
    try {
      url = new URL(doc.url || '/cad/' + encodeURIComponent(doc.id), location.href);
      if (url.origin !== location.origin || !/^\/cad\//.test(url.pathname)) throw new Error();
    } catch (_) { return Promise.reject(new Error('文件地址不可用')); }
    return fetch(url.href, {signal: signal, credentials: 'same-origin'}).then((response) => {
      if (!response.ok) throw new Error('文件读取失败（' + response.status + '）');
      return response.arrayBuffer();
    });
  }
  function openWaveform(doc, token) {
    const frame = node('iframe', 'document-waveform-frame');
    waveformFrame = frame;
    frame.title = '波形文件查看器';
    let bytes = null, frameReady = false, sent = false;
    const reject = error => {
      if (!valid(token)) return;
      closeWork();
      fail(error);
      notifyReady();
    };
    const readyTimeout = setTimeout(() => reject('波形查看器未能启动，请重试'), 10000);
    const theme = () => { if (frame.contentWindow) frame.contentWindow.postMessage({type: 'powertest.waveform.theme', dark: document.documentElement.classList.contains('dark-theme')}, location.origin); };
    const deliver = () => {
      if (!valid(token) || !bytes || !frameReady || sent) return;
      theme(); sent = true;
      frame.contentWindow.postMessage({type: 'powertest.waveform.file', name: doc.name, bytes: bytes}, location.origin, [bytes]);
      bytes = null;
    };
    const receive = (event) => {
      if (!valid(token) || event.source !== frame.contentWindow || event.origin !== location.origin) return;
      if (event.data && event.data.type === 'powertest.waveform.ready') { clearTimeout(readyTimeout); frameReady = true; syncWaveformFullscreen(); deliver(); }
      if (event.data && event.data.type === 'powertest.waveform.loaded') { ready = true; setStatus(''); notifyReady(); }
      if (event.data && event.data.type === 'powertest.waveform.error') reject(event.data.message || '波形文件读取失败');
      if (event.data && event.data.type === 'powertest.waveform.exitFullscreen' && fullscreen && api.fullscreen) api.fullscreen();
    };
    window.addEventListener('message', receive);
    const observer = typeof MutationObserver === 'function' ? new MutationObserver(theme) : null;
    if (observer) observer.observe(document.documentElement, {attributes: true, attributeFilter: ['class']});
    releaseWaveform = () => { clearTimeout(readyTimeout); window.removeEventListener('message', receive); if (observer) observer.disconnect(); waveformFrame = null; bytes = null; frame.remove(); };
    frame.src = new URL('waveform/waveform-viewer.html', location.href).href;
    elements['document-viewer'].append(frame);
    abort = new AbortController();
    fetchDocument(doc, abort.signal).then(value => { if (valid(token)) { bytes = value; deliver(); } }).catch(reject);
  }
  function syncWaveformFullscreen() {
    if (waveformFrame && waveformFrame.contentWindow) {
      waveformFrame.contentWindow.postMessage({type: 'powertest.waveform.fullscreen', enabled: fullscreen}, location.origin);
    }
  }
  function valid(token) { return active && token === revision; }
  function notifyReady() { if (api.ready) api.ready(); }
  function setStatus(copy) {
    elements['document-status'].hidden = !copy;
    elements['document-status'].textContent = copy || '';
    elements['document-viewer'].setAttribute('aria-busy', copy ? 'true' : 'false');
  }
  function fail(error) {
    ready = false; setStatus('');
    elements['document-error-copy'].textContent = error && error.message || String(error || '文件未能打开');
    elements['document-error'].hidden = false;
  }
  function showNotice(warnings) {
    const list = elements['document-notice-copy']; list.replaceChildren();
    warnings.forEach((copy) => list.append(node('p', '', copy)));
    elements['document-notice'].hidden = !warnings.length;
  }
  function openArchiveFolder(path) {
    if (!current || current.kind !== 'archive') return;
    cancelArchiveOpen(true);
    const id = current.id, token = ++revision;
    archivePending = true; archiveOperation = 'list'; ready = false; archivePath = String(path || '');
    elements['document-entries'].replaceChildren(); elements['document-error'].hidden = true;
    setStatus('正在读取目录…'); renderBreadcrumbs();
    request('cad.archive.list', {id: id, path: archivePath}).then((value) => {
      if (!valid(token) || !current || current.id !== id) return;
      archivePending = false; archiveOperation = ''; archiveData = value; archivePath = String(value.path || '');
      const list = elements['document-entries']; list.replaceChildren();
      const entries = Array.isArray(value.entries) ? value.entries : [];
      const suffix = current.name.split('.').pop().toLowerCase();
      const area = ({ddb:'Protel 设计数据库',intlib:'集成库',prjpcb:'PCB 工程',prjsch:'原理图工程',libpkg:'元件库工程',schlib:'原理图库',pcblib:'封装库',lib:'Protel 元件库'})[suffix];
      elements['document-meta'].textContent = (area ? area + ' · ' : '') + entries.length + ' 项';
      entries.forEach((entry) => {
        const row = button('', entry.directory ? 'folder' : entry.supported ? 'entry' : 'unsupported', 'document-entry');
        row.dataset.path = String(entry.path || '');
        if (!entry.directory && !entry.supported) {
          row.classList.add('unsupported'); row.setAttribute('aria-disabled', 'true');
          row.dataset.reason = String(entry.reason || '暂不支持此文件格式');
        }
        const badgeKind = entry.directory ? 'folder' : Object.prototype.hasOwnProperty.call(labels, entry.kind) ? entry.kind : 'file';
        const badge = node('span', 'document-entry-kind document-kind-' + badgeKind,
          entry.directory ? '' : entry.label || (entry.kind === 'archive' ? entry.name.split('.').pop().toUpperCase() : labels[entry.kind]) || (String(entry.name || '').match(/\.([^.]*)$/) || [])[1] || 'FILE');
        if (entry.directory) badge.append(icon('folder'));
        const copy = node('span', 'document-entry-copy');
        const title = ['封装','符号'].includes(entry.label) ? entry.name.replace(/\.(?:SchDoc|PcbDoc)$/i,'') : entry.name;
        copy.append(node('strong', '', title || '未命名文件'));
        if (!entry.directory) copy.append(node('span', 'document-entry-size', entry.reason || (entry.size ? formatSize(entry.size) : '点按预览')));
        row.append(badge, copy, icon('chevron')); list.append(row);
      });
      if (!entries.length) list.append(node('p', 'document-empty', '此文件夹为空'));
      list.dispatchEvent(new Event('directory-ready'));
      ready = true; setStatus(''); renderBreadcrumbs(); notifyReady();
    }).catch((error) => { if (valid(token)) { archivePending = false; archiveOperation = ''; fail(error); } });
  }
  function openArchiveEntry(path) {
    if (!current || current.kind !== 'archive' || archivePending) return;
    const parent = current, token = ++revision;
    archiveOpenTarget = {id: parent.id, path: path};
    abandonedEntries.delete(parent.id + ':' + path);
    archivePending = true; archiveOperation = 'open'; ready = false; setStatus('正在打开文件…');
    request('cad.archive.open', {id: parent.id, path: path}).then((value) => {
      if (!valid(token) && !(current && current.archive_parent === parent.id && current.archive_path === path)) return;
      if (!value || !value.id) throw new Error('文件未能打开');
      if (current && current.id === value.id) return;
      archivePending = false; archiveOperation = ''; archiveOpenTarget = null; setStatus('');
      const descriptor = Object.assign({}, value, {archive_parent: value.archive_parent || parent.id, archive_path: value.archive_path || path});
      if (!findDoc(descriptor.id)) documents.push(descriptor);
      if (api.open) api.open(descriptor);
    }).catch((error) => { if (valid(token) && current && current.id === parent.id) { archivePending = false; archiveOperation = ''; fail(error); } });
  }
  function renderBreadcrumbs() {
    const host = elements['document-breadcrumbs']; host.replaceChildren();
    if (!current) { host.hidden = true; return; }
    context.forEach((entry, index) => {
      const item = button(entry.name, 'ancestor', 'document-crumb'); item.dataset.level = String(index);
      host.append(item, node('span', 'document-crumb-separator', '›'));
    });
    if (current.kind === 'archive') {
      const root = button(current.name, 'folder', 'document-crumb'); root.dataset.path = '';
      host.append(root);
      let path = '';
      archivePath.split('/').filter(Boolean).forEach((part) => {
        path = path ? path + '/' + part : part;
        const item = button(part, 'folder', 'document-crumb'); item.dataset.path = path;
        host.append(node('span', 'document-crumb-separator', '›'), item);
      });
    }
    host.hidden = !host.childNodes.length;
    host.scrollLeft = host.scrollWidth;
  }
  function openAncestor(index) {
    const entry = context[index], parent = entry && findDoc(entry.id);
    if (!parent) return false;
    const path = entry.path;
    context = context.slice(0, index); archivePath = path;
    if (api.open) api.open(parent, {archivePath: path});
    return true;
  }
  function back() {
    if (!current) return false;
    if (active && current.kind === 'archive' && archivePath) { openArchiveFolder(parentPath(archivePath)); return true; }
    if (context.length) return openAncestor(context.length - 1);
    return false;
  }
  function setArchivePath(path) { archivePath = String(path || ''); }
  function loadPdfPage(index) {
    if (!pdf || !current || index < 0 || index >= pdf.pages) return;
    pdfPage = index; updatePageControls();
    ready = false;
    const token = ++pageRevision, docId = current.id;
    const surface = elements['document-surface'], image = elements['document-pdf-image'];
    const displayWidth = Math.max(surface.clientWidth - 24, 320);
    pdfRequestedWidth = clamp(Math.round(displayWidth * Math.min(window.devicePixelRatio || 1, 2)), 320, 2048);
    setStatus('正在读取第 ' + (index + 1) + ' 页…'); elements['document-error'].hidden = true;
    image.hidden = true;
    const onLoad = () => {
      if (!active || !current || current.id !== docId || token !== pageRevision) return;
      view.width = image.naturalWidth || pdf.width; view.height = image.naturalHeight || pdf.height;
      image.style.width = view.width + 'px'; image.style.height = view.height + 'px';
      image.hidden = false; ready = true; setStatus(''); fit(); notifyReady();
    };
    const onError = () => { if (token === pageRevision && active) fail(new Error('此页未能读取，请重试')); };
    if (typeof api.pdfPageURL === 'function') {
      image.onload = image.onerror = null;
      Promise.resolve().then(() => api.pdfPageURL(docId, index, pdfRequestedWidth)).then((url) => {
        if (!active || !current || current.id !== docId || token !== pageRevision) return;
        image.onload = onLoad; image.onerror = onError;
        image.src = url;
      }).catch((error) => {
        if (active && current && current.id === docId && token === pageRevision) fail(error);
      });
    } else {
      image.onload = onLoad; image.onerror = onError;
      image.src = '/preview/pdf/' + encodeURIComponent(docId) + '/' + index + '/' + pdfRequestedWidth + '.png';
    }
  }
  function updatePageControls() {
    elements['document-page-input'].value = String(pdfPage + 1);
    elements['document-page-input'].max = pdf ? String(pdf.pages) : '1';
    elements['document-page-count'].textContent = '/ ' + (pdf ? pdf.pages : '1');
    elements['document-page-previous'].disabled = !pdf || pdfPage <= 0;
    elements['document-page-next'].disabled = !pdf || pdfPage >= pdf.pages - 1;
  }
  function renderSheetTabs() {
    const host = elements['document-sheet-tabs']; host.replaceChildren();
    workbook.sheets.forEach((sheet, index) => {
      if (sheet.hidden) return;
      const tab = button(sheet.name || '工作表 ' + (index + 1), 'sheet', 'document-sheet-tab');
      tab.dataset.sheet = String(index); tab.setAttribute('role', 'tab');
      host.append(tab);
    });
    host.hidden = host.childNodes.length <= 1;
  }
  function cumulative(count, values, fallback, min, max) {
    const result = new Float64Array(count + 1);
    for (let index = 0; index < count; index++) result[index + 1] = result[index] + clamp(finite(values && values[index], fallback), min, max);
    return result;
  }
  function selectSheet(index) {
    if (!workbook || !workbook.sheets[index]) return;
    sheetIndex = index;
    gridWindow = ''; gridHeaders = []; sheetImageNodes.clear(); sheetDrawingNodes.clear();
    const sheet = workbook.sheets[index], rows = Array.isArray(sheet.rows) ? sheet.rows : [];
    let rowCount = Math.max(finite(sheet.rowCount, rows.length), rows.length), colCount = finite(sheet.colCount, 0);
    rows.forEach((row) => { if (Array.isArray(row)) colCount = Math.max(colCount, row.length); });
    const merges = Array.isArray(sheet.merges) ? sheet.merges : [];
    merges.forEach((merge) => { rowCount = Math.max(rowCount, merge.r1 + 1); colCount = Math.max(colCount, merge.c1 + 1); });
    rowCount = Math.max(1, rowCount); colCount = Math.max(1, colCount);
    sheetLayout = {sheet: sheet, rows: rows, rowCount: rowCount, colCount: colCount,
      x: cumulative(colCount, sheet.colWidths, finite(sheet.defaultColWidth, 96), 0, 1600),
      y: cumulative(rowCount, sheet.rowHeights, finite(sheet.defaultRowHeight, 28), 0, 1000), merges: merges};
    view.width = sheetLayout.x[colCount] + 44; view.height = sheetLayout.y[rowCount] + 28;
    (sheet.images || []).forEach((image) => {
      const rect = imageRect(image);
      view.width = Math.max(view.width, rect.boundX + rect.boundWidth + 44);
      view.height = Math.max(view.height, rect.boundY + rect.boundHeight + 28);
    });
    (sheet.drawings || []).forEach((drawing) => {
      const rect = drawingRect(drawing);
      view.width = Math.max(view.width, rect.boundX + rect.boundWidth + 44);
      view.height = Math.max(view.height, rect.boundY + rect.boundHeight + 28);
    });
    view.scale = 1; view.fit = false;
    const surface = elements['document-surface']; surface.scrollLeft = 0; surface.scrollTop = 0;
    elements['document-meta'].textContent = rowCount + ' 行 · ' + colCount + ' 列';
    elements['document-sheet-tabs'].querySelectorAll('button').forEach((tab) => {
      const selected = Number(tab.dataset.sheet) === index;
      tab.classList.toggle('selected', selected); tab.setAttribute('aria-selected', selected ? 'true' : 'false');
    });
    updateSurface(); renderGrid();
  }
  function lowerBound(values, target) {
    let low = 0, high = values.length - 1;
    while (low < high) { const middle = (low + high) >>> 1; if (values[middle + 1] <= target) low = middle + 1; else high = middle; }
    return low;
  }
  function columnName(index) {
    let copy = ''; do { copy = String.fromCharCode(65 + index % 26) + copy; index = Math.floor(index / 26) - 1; } while (index >= 0); return copy;
  }
  function queueGrid() {
    if (!active || !entered || !sheetLayout || gridFrame || !current || current.kind !== 'sheet') return;
    gridFrame = requestAnimationFrame(() => { gridFrame = 0; renderGrid(); });
  }
  function cellStyle(element, style) {
    if (!style || typeof style !== 'object') return;
    const safeColor = (value) => typeof value === 'string' && /^#[0-9a-f]{3,8}$/i.test(value);
    if (safeColor(style.color)) element.style.color = style.color;
    if (safeColor(style.background)) element.style.background = style.background;
    if (style.bold) element.style.fontWeight = '650';
    if (style.italic) element.style.fontStyle = 'italic';
    if (/^(left|center|right|justify)$/.test(style.align)) element.style.textAlign = style.align;
    if (style.verticalAlign === 'top') element.style.alignItems = 'flex-start';
    if (style.verticalAlign === 'bottom') element.style.alignItems = 'flex-end';
    if (finite(style.fontSize, 0)) element.style.fontSize = clamp(Number(style.fontSize), 8, 96) + 'px';
    if (style.wrap === false) element.style.whiteSpace = 'pre';
    if (style.borders && typeof style.borders === 'object') {
      ['top', 'right', 'bottom', 'left'].forEach((side) => {
        const edge = style.borders[side];
        if (!edge || !/^(solid|dashed|dotted)$/.test(edge.style) || !safeColor(edge.color)) return;
        element.style['border' + side[0].toUpperCase() + side.slice(1)] =
          clamp(finite(edge.width, 1), 1, 3) + 'px ' + edge.style + ' ' + edge.color;
      });
    }
  }
  function imageRect(image) {
    const layout = sheetLayout;
    const rect = {x: finite(image.x, (layout.x[clamp(finite(image.col, 0), 0, layout.colCount)] || 0) + finite(image.offsetX, 0)),
      y: finite(image.y, (layout.y[clamp(finite(image.row, 0), 0, layout.rowCount)] || 0) + finite(image.offsetY, 0)),
      width: Math.max(1, finite(image.width, 1)), height: Math.max(1, finite(image.height, 1))};
    const angle = finite(image.rotation, 0) * Math.PI / 180;
    rect.boundWidth = Math.abs(rect.width * Math.cos(angle)) + Math.abs(rect.height * Math.sin(angle));
    rect.boundHeight = Math.abs(rect.width * Math.sin(angle)) + Math.abs(rect.height * Math.cos(angle));
    rect.boundX = rect.x + (rect.width - rect.boundWidth) / 2;
    rect.boundY = rect.y + (rect.height - rect.boundHeight) / 2;
    return rect;
  }
  function drawingRect(drawing) {
    const bounds = drawing.scene.bounds;
    return {x: drawing.x, y: drawing.y, width: drawing.width, height: drawing.height,
      boundX: drawing.x + bounds.x, boundY: drawing.y + bounds.y,
      boundWidth: bounds.width, boundHeight: bounds.height};
  }
  function renderGrid() {
    if (!sheetLayout || !active || !current || current.kind !== 'sheet') return;
    const layout = sheetLayout, surface = elements['document-surface'];
    const left = Math.max(0, surface.scrollLeft / view.scale - 44), top = Math.max(0, surface.scrollTop / view.scale - 28);
    const right = left + surface.clientWidth / view.scale + 96, bottom = top + surface.clientHeight / view.scale + 56;
    const c0 = clamp(lowerBound(layout.x, left) - 1, 0, layout.colCount - 1), c1 = clamp(lowerBound(layout.x, right) + 1, c0, layout.colCount - 1);
    const r0 = clamp(lowerBound(layout.y, top) - 1, 0, layout.rowCount - 1), r1 = clamp(lowerBound(layout.y, bottom) + 1, r0, layout.rowCount - 1);
    const windowKey = [sheetIndex, r0, c0, r1, c1].join(':');
    const headerY = surface.scrollTop / view.scale, headerX = surface.scrollLeft / view.scale;
    if (windowKey === gridWindow) {
      gridHeaders.forEach((header) => {
        if (header.axis !== 'row') header.element.style.top = headerY + 'px';
        if (header.axis !== 'column') header.element.style.left = headerX + 'px';
      });
      return;
    }
    gridWindow = windowKey; gridHeaders = [];
    const fragment = document.createDocumentFragment(), merges = layout.merges.filter((merge) => merge.r0 <= r1 && merge.r1 >= r0 && merge.c0 <= c1 && merge.c1 >= c0);
    function appendCell(row, col, merge) {
      const value = layout.rows[row] && layout.rows[row][col];
      const cell = node('div', 'document-cell', value && value.text != null ? value.text : '');
      const endRow = merge ? merge.r1 + 1 : row + 1, endCol = merge ? merge.c1 + 1 : col + 1;
      if (layout.x[endCol] <= layout.x[col] || layout.y[endRow] <= layout.y[row]) return;
      cell.style.left = (44 + layout.x[col]) + 'px'; cell.style.top = (28 + layout.y[row]) + 'px';
      cell.style.width = (layout.x[endCol] - layout.x[col]) + 'px'; cell.style.height = (layout.y[endRow] - layout.y[row]) + 'px';
      if (value && /^(n|d|number|date)$/.test(value.type)) cell.classList.add('numeric');
      cellStyle(cell, value && value.style); cell.setAttribute('role', 'gridcell');
      cell.dataset.cell = columnName(col) + (row + 1); fragment.append(cell);
    }
    for (let row = r0; row <= r1; row++) {
      for (let col = c0; col <= c1; col++) {
        const merge = merges.find((value) => row >= value.r0 && row <= value.r1 && col >= value.c0 && col <= value.c1);
        if (!merge) appendCell(row, col, null);
      }
    }
    merges.forEach((merge) => appendCell(merge.r0, merge.c0, merge));
    const visibleImages = new Set(), overlays = [];
    const imageRight = c1 === layout.colCount - 1 ? view.width : layout.x[c1 + 1];
    const imageBottom = r1 === layout.rowCount - 1 ? view.height : layout.y[r1 + 1];
    (layout.sheet.images || []).forEach((image, index) => {
      if (!/^data:image\/(png|jpeg);base64,[a-z0-9+/=\r\n]+$/i.test(String(image.src || ''))) return;
      const rect = imageRect(image);
      if (rect.boundX + rect.boundWidth < layout.x[c0] || rect.boundX > imageRight ||
          rect.boundY + rect.boundHeight < layout.y[r0] || rect.boundY > imageBottom) return;
      visibleImages.add(index);
      let element = sheetImageNodes.get(index);
      if (element) { overlays.push({element: element, z: finite(image.z, index)}); return; }
      element = node('div', 'document-sheet-image');
      const bitmap = node('img', 'document-sheet-image-inner'); bitmap.alt = '';
      bitmap.src = image.src; bitmap.draggable = false;
      const crop = image.crop || {}, cropLeft = clamp(finite(crop.left, 0), 0, .99), cropRight = clamp(finite(crop.right, 0), 0, .99);
      const cropTop = clamp(finite(crop.top, 0), 0, .99), cropBottom = clamp(finite(crop.bottom, 0), 0, .99);
      const cropWidth = Math.max(.01, 1 - cropLeft - cropRight), cropHeight = Math.max(.01, 1 - cropTop - cropBottom);
      element.style.overflow = 'hidden';
      bitmap.style.width = (100 / cropWidth) + '%'; bitmap.style.height = (100 / cropHeight) + '%';
      bitmap.style.left = (-100 * cropLeft / cropWidth) + '%'; bitmap.style.top = (-100 * cropTop / cropHeight) + '%';
      element.append(bitmap);
      element.style.left = (44 + rect.x) + 'px'; element.style.top = (28 + rect.y) + 'px';
      element.style.width = rect.width + 'px'; element.style.height = rect.height + 'px';
      element.style.transform = 'rotate(' + finite(image.rotation, 0) + 'deg) scale(' + (image.flipH ? -1 : 1) + ',' + (image.flipV ? -1 : 1) + ')';
      sheetImageNodes.set(index, element);
      overlays.push({element: element, z: finite(image.z, index)});
    });
    sheetImageNodes.forEach((_, index) => { if (!visibleImages.has(index)) sheetImageNodes.delete(index); });
    const visibleDrawings = new Set();
    (layout.sheet.drawings || []).forEach((drawing, index) => {
      const rect = drawingRect(drawing);
      if (rect.boundX + rect.boundWidth < layout.x[c0] || rect.boundX > imageRight ||
          rect.boundY + rect.boundHeight < layout.y[r0] || rect.boundY > imageBottom) return;
      visibleDrawings.add(index);
      let element = sheetDrawingNodes.get(index);
      if (!element) {
        element = node('div', 'document-sheet-drawing');
        element.dataset.drawingKind = drawing.kind;
        element.setAttribute('role', 'img'); element.setAttribute('aria-label', drawing.name || '绘图');
        const renderer = drawing.kind === 'chart' ? window.PowerTestSheetCharts : window.PowerTestSheetShapes;
        const graphic = renderer.render(drawing.scene, document);
        // Keep chart clipping viewports at their scene size, outside icon sizing.
        graphic.querySelectorAll('svg').forEach((viewport) => {
          viewport.style.width = viewport.getAttribute('width') + 'px';
          viewport.style.height = viewport.getAttribute('height') + 'px';
        });
        element.append(graphic);
        element.style.left = (44 + rect.x) + 'px'; element.style.top = (28 + rect.y) + 'px';
        element.style.width = Math.max(1, rect.width) + 'px'; element.style.height = Math.max(1, rect.height) + 'px';
        sheetDrawingNodes.set(index, element);
      }
      overlays.push({element: element, z: finite(drawing.z, index)});
    });
    sheetDrawingNodes.forEach((_, index) => { if (!visibleDrawings.has(index)) sheetDrawingNodes.delete(index); });
    overlays.sort((a, b) => a.z - b.z).forEach((item) => fragment.append(item.element));
    for (let col = c0; col <= c1; col++) {
      if (layout.x[col + 1] <= layout.x[col]) continue;
      const header = node('div', 'document-grid-header column', columnName(col));
      header.style.left = (44 + layout.x[col]) + 'px'; header.style.top = headerY + 'px';
      header.style.width = (layout.x[col + 1] - layout.x[col]) + 'px'; fragment.append(header);
      gridHeaders.push({element: header, axis: 'column'});
    }
    for (let row = r0; row <= r1; row++) {
      if (layout.y[row + 1] <= layout.y[row]) continue;
      const header = node('div', 'document-grid-header row', row + 1);
      header.style.left = headerX + 'px'; header.style.top = (28 + layout.y[row]) + 'px';
      header.style.height = (layout.y[row + 1] - layout.y[row]) + 'px'; fragment.append(header);
      gridHeaders.push({element: header, axis: 'row'});
    }
    const corner = node('div', 'document-grid-header corner'); corner.style.left = headerX + 'px'; corner.style.top = headerY + 'px'; fragment.append(corner);
    gridHeaders.push({element: corner, axis: 'corner'});
    elements['document-sheet-grid'].replaceChildren(fragment);
    elements['document-sheet-grid'].setAttribute('aria-rowcount', String(layout.rowCount));
    elements['document-sheet-grid'].setAttribute('aria-colcount', String(layout.colCount));
  }
  function updateSurface() {
    const surface = elements['document-surface'], content = elements['document-content'], sizer = elements['document-sizer'];
    const scaledWidth = view.width * view.scale, scaledHeight = view.height * view.scale;
    sizer.style.width = Math.max(scaledWidth, surface.clientWidth) + 'px';
    sizer.style.height = Math.max(scaledHeight, surface.clientHeight) + 'px';
    content.style.width = view.width + 'px'; content.style.height = view.height + 'px';
    content.style.left = (current && current.kind === 'pdf' ? Math.max(0, (surface.clientWidth - scaledWidth) / 2) : 0) + 'px';
    content.style.top = (current && current.kind === 'pdf' ? Math.max(0, (surface.clientHeight - scaledHeight) / 2) : 0) + 'px';
    content.style.transform = 'scale(' + view.scale + ')';
    queueGrid();
  }
  function fit() {
    if (!current || current.kind === 'archive') return;
    const surface = elements['document-surface'];
    if (current.kind === 'pdf') {
      view.scale = clamp(Math.min((surface.clientWidth - 20) / view.width, (surface.clientHeight - 20) / view.height), .05, 4);
      view.fit = true;
    } else { view.scale = 1; view.fit = false; }
    updateSurface(); surface.scrollLeft = 0; surface.scrollTop = 0;
  }
  function zoomAt(scale, x, y) {
    const surface = elements['document-surface'];
    const localX = (surface.scrollLeft + x - finite(parseFloat(elements['document-content'].style.left), 0)) / view.scale;
    const localY = (surface.scrollTop + y - finite(parseFloat(elements['document-content'].style.top), 0)) / view.scale;
    view.scale = clamp(scale, current && current.kind === 'sheet' ? .25 : .05, 6); view.fit = false;
    updateSurface();
    surface.scrollLeft = localX * view.scale + finite(parseFloat(elements['document-content'].style.left), 0) - x;
    surface.scrollTop = localY * view.scale + finite(parseFloat(elements['document-content'].style.top), 0) - y;
    queueGrid();
  }
  function resetDrag() {
    const points = Array.from(pointers.values()), surface = elements['document-surface'];
    if (!points.length) { drag = null; surface.classList.remove('dragging'); return; }
    drag = {x: points[0].x, y: points[0].y, left: surface.scrollLeft, top: surface.scrollTop, scale: view.scale};
    if (points.length >= 2) {
      drag.distance = Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y);
      drag.center = {x: (points[0].x + points[1].x) / 2, y: (points[0].y + points[1].y) / 2};
    }
  }
  function onPointerDown(event) {
    if (!active || !ready || !current || !/^(pdf|sheet)$/.test(current.kind) || (event.pointerType === 'mouse' && event.button !== 0)) return;
    event.preventDefault(); pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    try { elements['document-surface'].setPointerCapture(event.pointerId); } catch (_) {}
    elements['document-surface'].classList.add('dragging'); resetDrag();
  }
  function onPointerMove(event) {
    if (!pointers.has(event.pointerId) || !drag) return;
    event.preventDefault(); pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    const points = Array.from(pointers.values()), surface = elements['document-surface'];
    if (points.length >= 2 && drag.distance > 0) {
      const rect = surface.getBoundingClientRect();
      const center = {x: (points[0].x + points[1].x) / 2, y: (points[0].y + points[1].y) / 2};
      const scale = drag.scale * Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y) / drag.distance;
      zoomAt(scale, drag.center.x - rect.left, drag.center.y - rect.top);
      surface.scrollLeft -= center.x - drag.center.x; surface.scrollTop -= center.y - drag.center.y;
      resetDrag();
    } else {
      surface.scrollLeft = drag.left + drag.x - points[0].x;
      surface.scrollTop = drag.top + drag.y - points[0].y;
    }
    queueGrid();
  }
  function onPointerEnd(event) {
    if (!pointers.has(event.pointerId)) return;
    pointers.delete(event.pointerId); resetDrag();
  }
  function closeWork(restoreSelection) {
    if (releaseWaveform) releaseWaveform(); releaseWaveform = null;
    cancelArchiveOpen(!!restoreSelection);
    ++revision; ++pageRevision; if (abort) abort.abort(); abort = null;
    if (gridFrame) cancelAnimationFrame(gridFrame); gridFrame = 0;
    pointers.clear(); drag = null; archivePending = false; archiveOperation = '';
    if (elements) {
      const image = elements['document-pdf-image']; image.onload = image.onerror = null; image.removeAttribute('src');
      elements['document-sheet-grid'].replaceChildren();
    }
    pdf = null; workbook = null; sheetLayout = null; ready = false;
    gridWindow = ''; gridHeaders = []; sheetImageNodes.clear(); sheetDrawingNodes.clear();
  }
  function cancelArchiveOpen(restoreSelection) {
    if (archivePending && archiveOperation === 'open' && api.send) {
      api.send('cad.archive.cancel', {});
      if (restoreSelection && archiveOpenTarget) {
        abandonedEntries.set(archiveOpenTarget.id + ':' + archiveOpenTarget.path, true);
        if (abandonedEntries.size > 32) abandonedEntries.delete(abandonedEntries.keys().next().value);
        api.send('cad.select', {id: archiveOpenTarget.id});
      }
    }
    archiveOpenTarget = null;
    archiveOperation = ''; archivePending = false;
  }
  function show() { if (elements) { active = !!(current && EXTERNAL.test(current.kind)); elements['document-viewer'].hidden = false; updateSurface(); } }
  function hide() { if (elements) elements['document-viewer'].hidden = true; }
  function clear() { closeWork(true); active = false; current = null; context = []; archivePath = ''; archiveData = null; setFullscreen(false); hide(); }
  function enter() { entered = true; if (active && ready) { updateSurface(); queueGrid(); } }
  function leave() {
    entered = false; pointers.clear(); drag = null;
    if (gridFrame) cancelAnimationFrame(gridFrame); gridFrame = 0;
    if (active && (!ready || archivePending)) closeWork(true);
  }
  function setFullscreen(value) {
    if (fullscreen === !!value) return;
    fullscreen = !!value;
    if (!elements) return;
    elements['document-viewer'].classList.toggle('document-fullscreen', fullscreen);
    const enterButton = elements['document-fullscreen'], exitButton = elements['document-fullscreen-exit'];
    const restoreFocus = document.activeElement === (fullscreen ? enterButton : exitButton);
    enterButton.hidden = fullscreen;
    exitButton.hidden = !fullscreen;
    if (restoreFocus && active) (fullscreen ? exitButton : enterButton).focus({preventScroll: true});
    syncWaveformFullscreen();
    requestAnimationFrame(() => { if (active && entered) { if (view.fit && current && current.kind === 'pdf') fit(); else updateSurface(); } });
  }
  function icon(name) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', name === 'fit' ? 'M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5M7 8h10v8H7z' :
      name === 'folder' ? 'M3 7V5h6l2 2h10v12H3z' : 'm9 6 6 6-6 6'); svg.append(path); return svg;
  }
  function getStats() {
    return {active: active, ready: ready, entered: entered, id: current && current.id, kind: current && current.kind,
      archivePath: archivePath, archiveContext: context.map((entry) => ({id: entry.id, path: entry.path})),
      entries: archiveData && archiveData.entries ? archiveData.entries.length : 0,
      page: pdf ? pdfPage + 1 : null, pages: pdf && pdf.pages,
      pdfImageLoaded: elements ? !!(elements['document-pdf-image'].complete && elements['document-pdf-image'].naturalWidth > 0) : false,
      sheet: workbook && workbook.sheets[sheetIndex] ? workbook.sheets[sheetIndex].name : null,
      sheets: workbook ? workbook.sheets.map((sheet) => sheet.name) : [],
      renderedCells: elements ? elements['document-sheet-grid'].querySelectorAll('[data-cell]').length : 0,
      renderedSheetImages: elements ? elements['document-sheet-grid'].querySelectorAll('.document-sheet-image').length : 0,
      renderedSheetDrawings: elements ? elements['document-sheet-grid'].querySelectorAll('.document-sheet-drawing').length : 0,
      renderedSheetShapes: elements ? elements['document-sheet-grid'].querySelectorAll('[data-drawing-kind="shape"]').length : 0,
      renderedSheetCharts: elements ? elements['document-sheet-grid'].querySelectorAll('[data-drawing-kind="chart"]').length : 0,
      merges: sheetLayout ? sheetLayout.merges.length : 0,
      rowCount: sheetLayout && sheetLayout.rowCount, colCount: sheetLayout && sheetLayout.colCount,
      scale: view.scale, fullscreen: fullscreen};
  }
  function zoom(factor) {
    if (!active || !ready || !current || !/^(pdf|sheet)$/.test(current.kind)) return;
    const el=elements['document-surface'];
    zoomAt(view.scale*factor,el.clientWidth/2,el.clientHeight/2);
  }
  window.PowerTestDocuments = {zoom:zoom,init: init, open: open, activateCad: activateCad, setDocuments: setDocuments,
    setArchivePath: setArchivePath, show: show, hide: hide, clear: clear, back: back, enter: enter, leave: leave,
    setFullscreen: setFullscreen, isExternal: (doc) => !!(doc && EXTERNAL.test(doc.kind)),
    acceptSelection: (doc) => !doc || !doc.archive_parent || !abandonedEntries.has(doc.archive_parent + ':' + doc.archive_path),
    isReady: () => active && ready, isActive: () => active, getStats: getStats};
})();
