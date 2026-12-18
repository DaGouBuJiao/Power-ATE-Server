(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const MIN_SCALE = 0.02;
  const MAX_SCALE = 24;
  const CACHE_LIMIT = 4;
  const MODEL_CACHE_BYTES = 96 * 1024 * 1024;
  const MODEL_FILE_BYTES = 64 * 1024 * 1024;
  // Layout normalization only: the SVG stays inline throughout all interactions.
  const BASE_SIZE = 2400;
  const QUARTER_TURNS = [[1, 0, 0, 1], [0, 1, -1, 0], [-1, 0, 0, -1], [0, -1, 1, 0]];

  let api = {send: function () {}, request: null, toast: function () {}};
  let initialized = false;
  let pageEntered = false;
  let libraryVisible = true;
  let searchOpen = false;
  let state = {documents: [], selected_id: null, error: '', busy: false, fullscreen: false};
  let elements = null;
  let svgMount = null;
  let currentDoc = null;
  let currentModel = null;
  let measureActive = false;
  let measurePoints = [];
  let currentLayers = [];
  let visibleLayers = new Set();
  let focusLayer = null;
  let displayMode = '2d';
  let loadedId = null;
  let loadingId = null;
  let loadRevision = 0;
  let renderRevision = 0;
  let pendingRemoveId = null;
  let lastListRequest = 0;
  let hintHidden = false;
  let librarySignature = '';
  let fullscreenSuppressed = false;
  let parseAbort = null;
  let renderAbort = null;
  let viewer3D = null;
  let viewer3DPreview = null;
  let componentModelsVisible = true;
  let loading3DMessage = '';
  let viewer3DCreating = false;
  let viewer3DRevision = 0;
  let viewer3DAbort = null;
  let preload3DAbort = null;
  let preload3DFrame = 0;
  let preload3DIdle = null;
  let preload3DTimer = null;
  let preload3DKey = null;
  let viewer3DIdleTimer = null;
  let threeResizeFrame = 0;
  let transformFrame = 0;
  let transformAnimating = false;
  let exportTask = {state: 'idle', progress: 0, filename: '', error: ''};
  let exporting = false;
  const cache = new Map();
  let editor = null;
  let editorToolbarMount = null;
  let editorSelection = null;
  let pendingEditCamera = null;
  let leaveGuard = null;
  const editorSaveWaiters = new Map();

  const view = {
    scale: 1, x: 0, y: 0, width: 1, height: 1, base: 1, box: null, defaultBox: null,
    fitted: false, fitScope: null, needsFit: false, ready: false, turns: 0, flipped: false
  };
  const gesture = {
    pointers: new Map(),
    start: {x: 0, y: 0},
    startX: 0,
    startY: 0,
    startDistance: 0,
    startScale: 1,
    startCenter: {x: 0, y: 0},
    startTx: 0,
    startTy: 0,
    pinching: false,
    moved: false
  };

  function finite(value) {
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function init(options) {
    if (initialized) return;
    initialized = true;
    if (options) {
      if (typeof options.send === 'function') api.send = options.send;
      if (typeof options.request === 'function') api.request = options.request;
      if (typeof options.toast === 'function') api.toast = options.toast;
      if (typeof options.readDocument === 'function') api.readDocument = options.readDocument;
      if (typeof options.pdfPageURL === 'function') api.pdfPageURL = options.pdfPageURL;
    }
    const ids = [
      'cad-page-error', 'cad-library', 'cad-library-list', 'cad-library-count', 'cad-empty',
      'cad-viewer', 'cad-doc-name', 'cad-doc-meta', 'cad-search-toggle', 'cad-layers-toggle',
      'cad-measure-toggle', 'cad-fullscreen-measure', 'cad-measure-panel', 'cad-measure-result',
      'cad-search', 'cad-search-input', 'cad-search-results', 'cad-stage', 'cad-canvas', 'cad-svg',
      'cad-fit', 'cad-view-all', 'cad-loading', 'cad-loading-copy', 'cad-error', 'cad-error-title', 'cad-error-copy',
      'cad-pcb-orientation', 'cad-pcb-flip', 'cad-pcb-reset-orientation',
      'cad-stage-note', 'cad-hint', 'cad-details', 'cad-details-name', 'cad-details-comment', 'cad-note',
      'cad-layers', 'cad-layer-list', 'cad-remove-dialog', 'cad-remove-copy', 'cad-remove-confirm',
      'cad-mode-switch', 'cad-fullscreen-toggle', 'cad-fullscreen-actions', 'cad-fullscreen-exit',
      'cad-fullscreen-search', 'cad-fullscreen-layers',
      'cad-3d-stage', 'cad-3d-viewport', 'cad-3d-loading', 'cad-3d-loading-copy', 'cad-3d-warning',
      'cad-3d-tools', 'cad-3d-component-models',
      'cad-3d-error', 'cad-3d-error-copy', 'cad-3d-fallback', 'cad-layer-reset', 'cad-layer-status',
      'cad-focus-status', 'cad-export-dxf', 'cad-export-status'
    ];
    elements = {};
    ids.forEach(function (id) { elements[id] = $(id); });

    const svgHost = elements['cad-svg'];
    if (svgHost && typeof svgHost.attachShadow === 'function') {
      try {
        const shadow = svgHost.attachShadow({mode: 'open'});
        const style = document.createElement('style');
        style.textContent = '.cad-svg-mount{width:100%;height:100%}' +
          '.cad-svg-mount>svg{display:block;width:100%;height:100%;max-width:none;pointer-events:none;' +
          'user-select:none;-webkit-user-select:none}';
        const mount = document.createElement('div');
        mount.className = 'cad-svg-mount';
        shadow.append(style, mount);
        svgMount = mount;
      } catch (_) {
        svgMount = svgHost;
      }
    } else if (svgHost) {
      svgMount = svgHost;
    }

    document.addEventListener('click', onDocumentClick);
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) { cancel3DPreload(); abort3DCreation(); schedule3DRelease(); }
      else {
        if (window.PowerTestCad3D && window.PowerTestCad3D.sweepCache) window.PowerTestCad3D.sweepCache();
        if (pageEntered && !libraryVisible && displayMode === '3d') { cancel3DRelease(); resize3D(); }
        else schedule3DPreload();
      }
    });
    elements['cad-search-input'].addEventListener('input', renderSearchResults);
    elements['cad-layer-list'].addEventListener('change', onLayerChange);
    bindStage();
    initEditor();
    if (documentUI()) documentUI().init({send: api.send, request: api.request, toast: api.toast,
      readDocument: api.readDocument, pdfPageURL: api.pdfPageURL,
      open: async function (doc, options) {
        const normalized = normalizeDoc(doc);
        if (!normalized) return;
        if (currentDoc && normalized.id !== currentDoc.id && !(await allowEditorLeave())) return;
        if (!findDoc(normalized.id)) state.documents.push(normalized);
        state.selected_id = normalized.id;
        api.send('cad.select', {id: normalized.id});
        if (options && options.archivePath != null) documentUI().setArchivePath(options.archivePath);
        loadDocument(normalized, false, options);
      },
      library: function () { showLibrary(true); },
      fullscreen: function () {
        fullscreenSuppressed = false;
        requestFullscreen(!state.fullscreen);
      },
      ready: applyFullscreen
    });
    if (typeof ResizeObserver === 'function') {
      const observer = new ResizeObserver(onStageResize);
      observer.observe(elements['cad-stage']);
      observer.observe(elements['cad-3d-stage']);
    }
  }

  function initEditor() {
    const module = window.PowerTestCadEditorUI;
    if (!module || typeof module.create !== 'function') return;
    const host = elements['cad-viewer'];
    host.classList.add('cad-editor-host');
    const toolbarMount = document.createElement('div');
    toolbarMount.className = 'cad-editor-host-toolbar';
    editorToolbarMount = toolbarMount;
    host.insertBefore(toolbarMount, host.firstChild);
    editor = module.create({mount: host, toolbarMount: toolbarMount, getDocument: editorDocument,
      getSelection: function () { return editorSelection; },
      onSelect: function (id) { editorSelection = id; hideDetails(); },
      onModeChange: function (mode) { if (mode !== 'view' && displayMode !== '2d') setDisplayMode('2d'); },
      onApply: function (request) { return mutateEditor('applyEdit', request); },
      onUndo: function (request) { return mutateEditor('undoEdit', request); },
      onRedo: function (request) { return mutateEditor('redoEdit', request); },
      onSave: saveEditorCopy, hitTest: hitTestEditor
    });
  }

  function editProjection(model) {
    const core = window.PowerTestCad;
    if (!model || !core || typeof core.getEditState !== 'function') return null;
    try { return core.getEditState(model); } catch (_) { return null; }
  }

  function editorDocument() {
    if (!currentDoc || !currentModel) return null;
    const projection = editProjection(currentModel);
    return Object.assign({}, projection || {editable: false, records: []}, {id: currentDoc.id, name: currentDoc.name});
  }

  function refreshEditor() {
    if (!editor) return;
    editor.refresh();
    const visible = pageEntered && !libraryVisible && displayMode === '2d' && !!currentModel;
    editor.setVisible(visible);
    const value = editorDocument();
    if (editorToolbarMount) editorToolbarMount.hidden = !visible || !value || value.editable === false;
  }

  function prepareEditor(model, doc) {
    editorSelection = null;
    refreshEditor();
    const core = window.PowerTestCad;
    if (model.compatReadOnly || !editor || !core || typeof core.beginEdit !== 'function' || !/^(sch|pcb)$/.test(model.kind)) return;
    core.beginEdit(model).then(function () {
      if (model === currentModel && currentDoc && currentDoc.id === doc.id) refreshEditor();
    }).catch(function (error) {
      // The writer decides whether this particular file is safe to edit.
      if (model === currentModel && error && error.code !== 'CAD_EDIT_UNSUPPORTED') {
        if (error.code === 'PCB_UNSUPPORTED_LAYOUT' || error.code === 'SCH_UNSUPPORTED_LAYOUT') {
          model.compatReadOnly = true;
          model.warnings = ['文件使用旧版字段，属性编辑不可用'].concat(model.warnings || []);
          refreshEditor(); updateDocBar(); updateWarnings(model);
        } else {
          api.toast(error.message || '当前图纸无法编辑属性');
        }
      }
    });
  }

  function editorContext(request) {
    const model = currentModel, doc = currentDoc, projection = editProjection(model);
    if (!doc || !projection || String(request.documentId) !== doc.id || request.baseRevision !== projection.revision) {
      throw new Error('图纸版本已更新，请重试');
    }
    return {model: model, doc: doc, revision: projection.revision};
  }

  function cameraSourceFrame(model) {
    const source = normalizeBounds(model && model.sourceViewBox);
    const box = model && (viewBoxFromSvgText(model.svg) || normalizeBounds(model.bounds));
    if (!source || !box) return null;
    // Altium maps source Y-up coordinates into a content-normalized Y-down SVG.
    return {x: (box.width - source.width) / 2 - source.x,
      y: (box.height - source.height) / 2 + source.y + source.height};
  }

  function captureEditCamera(model) {
    return {frame: cameraSourceFrame(model), anchors: (model.components || []).map(function (component) {
      return {id: component.id, source: normalizeBounds(component.sourceBounds), rendered: normalizeBounds(component.bounds)};
    }).filter(function (anchor) { return anchor.source && anchor.rendered; })};
  }

  function editCameraTranslation(before, model) {
    const components = model.components || [];
    for (const anchor of before.anchors) {
      const component = components.find(function (item) { return item.id === anchor.id; });
      const source = component && normalizeBounds(component.sourceBounds);
      const rendered = component && normalizeBounds(component.bounds);
      if (!source || !rendered || !['x', 'y', 'width', 'height'].every(function (key) {
        return Math.abs(source[key] - anchor.source[key]) < 1e-8;
      })) continue;
      return {x: anchor.rendered.x + anchor.rendered.width / 2 - rendered.x - rendered.width / 2,
        y: anchor.rendered.y + anchor.rendered.height / 2 - rendered.y - rendered.height / 2};
    }
    // A one-component drawing may have no unchanged text bounds. Its source
    // frame still gives an absolute origin independent of edited text extents.
    const frame = cameraSourceFrame(model);
    return before.frame && frame ? {x: before.frame.x - frame.x, y: before.frame.y - frame.y} : {x: 0, y: 0};
  }

  async function mutateEditor(operation, request) {
    const context = editorContext(request), core = window.PowerTestCad;
    const cameraBefore = captureEditCamera(context.model);
    const payload = {expectedRevision: context.revision};
    if (operation === 'applyEdit') {
      payload.componentId = request.recordId;
      payload.fields = {};
      request.changes.forEach(function (change) { payload.fields[change.key] = change.value; });
    }
    await core[operation](context.model, payload);
    invalidate3DDocument(context.doc);
    if (currentModel !== context.model || !currentDoc || currentDoc.id !== context.doc.id) throw new Error('图纸会话已切换');
    if (currentModel === context.model) {
      const translation = editCameraTranslation(cameraBefore, currentModel);
      if (pendingEditCamera && pendingEditCamera.model === currentModel) {
        translation.x += pendingEditCamera.translation.x;
        translation.y += pendingEditCamera.translation.y;
      }
      pendingEditCamera = {model: currentModel, translation: translation};
      view.defaultBox = viewBoxFromSvgText(currentModel.svg);
      dispose3D();
      updateDocBar();
      updateWarnings(currentModel);
      renderModel({preserveCamera: true});
    }
    return {documentId: context.doc.id, baseRevision: context.revision};
  }

  function hitTestEditor(request) {
    editorContext(request);
    if (!view.ready || !view.box || displayMode !== '2d') return null;
    flush2DTransform();
    const local = layoutPoint(localPoint(request), orientation2D());
    const x = local.x / view.base + view.box.x;
    const y = local.y / view.base + view.box.y;
    const tolerance = request.tolerancePx / (view.scale * view.base);
    const records = editorDocument().records;
    const candidates = (currentModel.components || []).map(function (component, index) {
      const bounds = normalizeBounds(component.bounds);
      // Parser components and writer projection share original component order.
      const record = records[index];
      if (!bounds || !record || !record.fields.some(function (field) { return !field.readOnly; })) return null;
      const dx = Math.max(bounds.x - x, 0, x - bounds.x - bounds.width);
      const dy = Math.max(bounds.y - y, 0, y - bounds.y - bounds.height);
      if (Math.hypot(dx, dy) > tolerance) return null;
      return {id: record.id, area: bounds.width * bounds.height};
    }).filter(Boolean).sort(function (a, b) { return a.area - b.area; });
    return candidates.length ? candidates[0].id : null;
  }

  function isEditorDirty() {
    const value = editor && editor.getState();
    return !!(value && (value.dirty || value.busy || value.saving));
  }

  async function allowEditorLeave() {
    if (!isEditorDirty()) return true;
    if (leaveGuard) return leaveGuard;
    const pending = editor.getState();
    if (pending.busy || pending.saving) { api.toast('请等待图纸操作完成后再离开'); return false; }
    const model = currentModel, id = currentDoc && currentDoc.id;
    leaveGuard = (async function () {
      const choice = await editor.confirmLeave();
      if (currentModel !== model || !currentDoc || currentDoc.id !== id) return false;
      if (choice === 'save') return await editor.save() && !isEditorDirty();
      if (choice !== 'discard') return false;
      // Explicit discard is the only path allowed to dispose a dirty session.
      resetDocument();
      cacheRemove(id, true);
      return true;
    })();
    try { return await leaveGuard; } finally { leaveGuard = null; }
  }

  function receiveEditorExport(value) {
    if (!value || !/^(completed|failed|cancelled)$/.test(value.state)) return;
    const key = String(value.document_id) + ':' + value.revision;
    const pending = editorSaveWaiters.get(key);
    if (!pending) return;
    if (pending.transferId !== value.transfer_id) return;
    if (value.state === 'completed') pending.resolve(value);
    else if (value.state === 'cancelled') pending.resolve({cancelled: true});
    else pending.resolve({error: value.error || '图纸副本未保存'});
  }

  function editedCopyFilename(name, kind) {
    const extension = /\.[^.]+$/.exec(String(name || ''));
    const expected = kind === 'sch' ? /^\.SchDoc$/i : /^\.PcbDoc$/i;
    const suffix = extension && expected.test(extension[0]) ? extension[0] : kind === 'sch' ? '.SchDoc' : '.PcbDoc';
    const basename = String(name || '').slice(0, extension ? -extension[0].length : undefined)
      .replace(/[\\/<>:"|?*\x00-\x1f\x7f]/g, '_').replace(/^[\s.]+|[\s.]+$/g, '') || 'drawing';
    // Preserve Unicode characters without cutting a surrogate pair at the limit.
    let safe = '';
    for (const character of basename) {
      if (safe.length + character.length > 233 - suffix.length) break;
      safe += character;
    }
    return safe + '-edited' + suffix;
  }

  async function saveEditorCopy(request) {
    const context = editorContext(request), core = window.PowerTestCad;
    if (typeof api.request !== 'function') throw new Error('图纸保存模块未加载');
    const output = await core.exportEdited(context.model);
    if (output.revision !== context.revision) throw new Error('图纸版本已更新，请重试');
    const bytes = output.bytes;
    if (!bytes || !bytes.byteLength) throw new Error('图纸副本为空');
    const filename = editedCopyFilename(context.doc.name, context.model.kind);
    let transferId = null, key = context.doc.id + ':' + context.revision;
    try {
      const begin = await api.request('cad.exportEdited.begin', {filename: filename, bytes: bytes.byteLength,
        document_id: context.doc.id, revision: context.revision});
      transferId = begin && begin.transfer_id;
      if (!transferId || String(begin.document_id) !== context.doc.id || begin.revision !== context.revision) throw new Error('无法准备此图纸版本的保存');
      for (let offset = 0; offset < bytes.length; offset += 48 * 1024) {
        const chunk = bytes.subarray(offset, Math.min(bytes.length, offset + 48 * 1024));
        const reply = await api.request('cad.exportEdited.chunk', {transfer_id: transferId,
          base64: btoa(String.fromCharCode.apply(null, chunk))});
        if (!reply || reply.received_bytes !== offset + chunk.length) throw new Error('图纸数据传输未完成');
      }
      // Install the waiter before finish: a native picker may reply immediately.
      let resolve;
      const acknowledgement = new Promise(function (yes) { resolve = yes; });
      editorSaveWaiters.set(key, {transferId: transferId, resolve: resolve});
      let finish = await api.request('cad.exportEdited.finish', {transfer_id: transferId});
      if (finish && finish.accepted && (String(finish.document_id) !== context.doc.id || finish.revision !== context.revision)) throw new Error('保存任务不属于此图纸版本');
      if (!(finish && (finish.saved === true || finish.cancelled))) finish = await acknowledgement;
      if (finish && finish.error) throw new Error(finish.error);
      if (finish && finish.cancelled) return {cancelled: true};
      if (!finish || String(finish.document_id) !== context.doc.id || finish.revision !== context.revision) {
        throw new Error('保存结果不属于此图纸版本');
      }
      await core.markEditSaved(context.model, {revision: context.revision});
      transferId = null;
      if (currentModel !== context.model || !currentDoc || currentDoc.id !== context.doc.id) throw new Error('图纸会话已切换');
      if (context.model === currentModel) refreshEditor();
      return {documentId: context.doc.id, baseRevision: context.revision};
    } catch (error) {
      if (transferId) { try { await api.request('cad.exportEdited.abort', {transfer_id: transferId}); } catch (_) { } }
      throw error;
    } finally { editorSaveWaiters.delete(key); }
  }

  function documentUI() { return window.PowerTestDocuments; }

  function isExternalDocument(doc) { return !!(documentUI() && documentUI().isExternal(doc)); }

  let oldSize=null;
  function onStageResize() {
    if (!pageEntered || libraryVisible) return;
    if (!currentModel) return;
    if (displayMode === '3d') {
      if (threeResizeFrame) return;
      threeResizeFrame = requestAnimationFrame(function () {
        threeResizeFrame = 0;
        if (!pageEntered || libraryVisible || displayMode !== '3d') return;
        resize3D();
      });
      return;
    }
    const w=elements['cad-stage'].clientWidth,h=elements['cad-stage'].clientHeight;
    if(!w || !h)return;
    const prior=oldSize;
    oldSize={w,h,doc:currentDoc?.id};
    if (view.needsFit) fit(false);
    else if (view.fitted) refitCurrent(false);
    else {
      if(prior && prior.doc===currentDoc?.id){
        view.x+=(w-prior.w)/2;
        view.y+=(h-prior.h)/2;
      }
      clampView();
      scheduleTransform();
    }
  }

  function onDocumentClick(event) {
    const action = event.target.closest('[data-cad-action]');
    if (action && !action.disabled) {
      handleAction(action.dataset.cadAction, action);
      return;
    }
    const component = event.target.closest('[data-cad-component]');
    if (component) {
      selectComponent(component.dataset.cadComponent);
      return;
    }
    const doc = event.target.closest('[data-cad-doc]');
    if (doc) {
      selectDocument(doc.dataset.cadDoc);
      return;
    }
    const focus = event.target.closest('[data-cad-layer-focus]');
    if (focus) {
      toggleLayerFocus(focus.dataset.cadLayerFocus);
      return;
    }
    const remove = event.target.closest('[data-cad-delete]');
    if (remove) askRemove(remove.dataset.cadDelete);
  }

  function handleAction(action, target) {
    switch (action) {
      case 'scope':
        api.send('cad.scope');
        break;
      case 'import':
        state.error = '';
        elements['cad-page-error'].hidden = true;
        api.send('cad.open');
        break;
      case 'refresh':
        requestList(true);
        break;
      case 'library':
        showLibrary();
        break;
      case 'search':
        if (searchOpen) closeSearch(); else openSearch();
        break;
      case 'search-close':
        closeSearch();
        break;
      case 'layers':
        if(elements['cad-layers'].open) elements['cad-layers'].close();
        else openLayers();
        break;
      case 'clear-layer-focus':
        clearLayerFocus();
        break;
      case 'export-dxf':
        exportDxf();
        break;
      case 'measure':
        setMeasureActive(!measureActive);
        break;
      case 'measure-clear':
        clearMeasure();
        break;
      case 'measure-close':
        setMeasureActive(false);
        break;
      case 'fit':
        fit(true);
        break;
      case 'view-all':
        fitAll();
        break;
      case 'pcb-flip':
        // Reflect the displayed X axis. Moving the reflection after a
        // rotation reverses the stored rotation because the mirror is applied first.
        change2DOrientation((4 - view.turns) % 4, !view.flipped);
        break;
      case 'pcb-rotate':
        change2DOrientation((view.turns + 1) % 4, view.flipped);
        break;
      case 'pcb-reset-orientation':
        change2DOrientation(0, false);
        break;
      case 'mode-2d':
        setDisplayMode('2d');
        break;
      case 'mode-3d':
        setDisplayMode('3d');
        break;
      case 'fullscreen':
        toggleFullscreen();
        break;
      case 'view-iso':
        set3DView('iso');
        break;
      case 'view-top':
        set3DView('top');
        break;
      case 'view-bottom':
        set3DView('bottom');
        break;
      case 'view-front':
        set3DView('front');
        break;
      case 'view-fit':
        fit3D();
        break;
      case 'toggle-component-models':
        toggle3DComponentModels();
        break;
      case 'retry-3d':
        if (isStandaloneModel() && !currentModel && currentDoc) loadDocument(currentDoc, true);
        else start3D(true);
        break;
      case 'details-close':
        hideDetails();
        break;
      case 'retry':
        if (currentDoc) loadDocument(currentDoc, true);
        break;
      case 'remove-confirm':
        confirmRemove();
        break;
    }
  }

  function setState(next) {
    const source = next && typeof next === 'object' ? next : {};
    receiveEditorExport(source.editor_export);
    if (currentDoc && isEditorDirty()) {
      const incoming = Array.isArray(source.documents) ? source.documents : [];
      const replacement = incoming.find(function (doc) { return String(doc.id) === currentDoc.id; });
      const selectedId = source.selected_document && source.selected_document.id != null ? String(source.selected_document.id) :
        source.selected_id == null ? state.selected_id : String(source.selected_id);
      if (!replacement || replacement.size !== currentDoc.size || replacement.kind !== currentDoc.kind || selectedId !== currentDoc.id) {
        if (!leaveGuard) allowEditorLeave().then(function (allowed) {
          if (allowed) setState(next);
          else if (currentDoc) api.send('cad.select', {id: currentDoc.id});
        });
        return;
      }
    }
    const documents = Array.isArray(source.documents) ? source.documents.map(normalizeDoc).filter(Boolean) : [];
    let incomingSelected = normalizeDoc(source.selected_document);
    if (!incomingSelected && (typeof source.selected_document === 'string' || typeof source.selected_document === 'number')) {
      const selectedValue = String(source.selected_document);
      incomingSelected = documents.find(function (doc) { return doc.id === selectedValue; }) || null;
    }
    if (incomingSelected && !documents.some(function (doc) { return doc.id === incomingSelected.id; })) {
      documents.unshift(incomingSelected);
    }
    let selected = incomingSelected
      ? incomingSelected.id
      : (source.selected_id == null || source.selected_id === '' ? null : String(source.selected_id));
    if (documentUI() && !documentUI().acceptSelection(documents.find(function (doc) { return doc.id === selected; }))) {
      selected = state.selected_id;
    }
    const error = typeof source.error === 'string' ? source.error.trim() : '';
    const busy = !!source.busy;
    const fullscreen = typeof source.fullscreen === 'boolean' ? source.fullscreen : state.fullscreen;
    if (!fullscreen) fullscreenSuppressed = false;
    const selectionChanged = selected !== state.selected_id;
    state.documents.forEach(function (previous) {
      const next = documents.find(function (doc) { return doc.id === previous.id; });
      if (!next || next.size !== previous.size || next.kind !== previous.kind || next.format !== previous.format) {
        invalidate3DDocument(previous);
        if (next) {
          if (currentDoc && currentDoc.id === previous.id) resetDocument();
          cacheRemove(previous.id);
        }
      }
    });
    state = {documents: documents, selected_id: selected, error: error, busy: busy, fullscreen: fullscreen};
    if (documentUI()) documentUI().setDocuments(documents);
    if (source.export && typeof source.export === 'object') {
      const incoming = source.export;
      // Retained native state belongs to the previous save while JS is still converting.
      const localWork = /^(converting|transferring)$/.test(exportTask.state);
      if (!localWork &&
          (incoming.state !== 'idle' || !/^(converting|transferring|preparing)$/.test(exportTask.state))) {
        exportTask = {state: String(incoming.state || 'idle'), progress: 100,
          filename: String(incoming.filename || ''), error: String(incoming.error || '')};
        updateExportUI();
      }
    }
    applyFullscreen();

    updatePageError();
    updateImportState();
    const signature = JSON.stringify([documents.map(function (doc) { return [doc.id, doc.name, doc.kind, doc.format, doc.size, doc.archive_parent]; }), busy]);
    if (signature !== librarySignature) {
      librarySignature = signature;
      if (!window.mac) renderLibrary();
    }

    if (currentDoc && !documents.some(function (doc) { return doc.id === currentDoc.id; })) {
      cacheRemove(currentDoc.id);
      if (state.fullscreen) {
        fullscreenSuppressed = true;
        requestFullscreen(false);
      }
      resetDocument();
      libraryVisible = true;
    }

    if (!pageEntered) {
      syncViews();
      return;
    }

    if (!documents.length) {
      resetDocument();
      libraryVisible = true;
      syncViews();
      return;
    }

    if (selected) {
      const doc = findDoc(selected);
      if (selectionChanged) {
        if (doc) {
          libraryVisible = false;
          loadDocument(doc);
        } else {
          resetDocument();
          libraryVisible = true;
          syncViews();
        }
      } else if (!currentDoc && doc && !loadingId) {
        loadDocument(doc);
      } else if (currentDoc && !libraryVisible) {
        showViewer();
      }
    } else if (selectionChanged || !currentDoc) {
      resetDocument();
      libraryVisible = true;
      syncViews();
    } else {
      syncViews();
    }
  }

  function enter() {
    if (!initialized) return;
    pageEntered = true;
    if (window.PowerTestCad3D && window.PowerTestCad3D.sweepCache) window.PowerTestCad3D.sweepCache();
    if (documentUI()) documentUI().enter();
    applyFullscreen();
    setTimeout(function () {
      if (pageEntered) requestList(false);
    }, 0);

    if (!state.documents.length) {
      libraryVisible = true;
      syncViews();
      return;
    }

    if (currentDoc && currentDoc.id === state.selected_id && libraryVisible) {
      showLibrary(true);
      return;
    }

    if (currentDoc && currentModel && currentDoc.id === state.selected_id) {
      if (libraryVisible) showLibrary(); else showViewer();
      return;
    }

    const doc = findDoc(state.selected_id);
    if (doc) {
      libraryVisible = false;
      if (currentDoc && currentDoc.id === doc.id && (currentModel || loadingId === doc.id)) showViewer();
      else loadDocument(doc);
      return;
    }

    if (currentDoc && currentModel && !state.selected_id) {
      if (libraryVisible) showLibrary(); else showViewer();
      return;
    }

    libraryVisible = true;
    syncViews();
  }

  function leave() {
    pageEntered = false;
    refreshEditor();
    if (documentUI()) documentUI().leave();
    abortParse();
    abortRender();
    abort3DCreation();
    cancel3DPreload();
    schedule3DRelease();
    flush2DTransform();
    if (state.fullscreen) {
      fullscreenSuppressed = true;
      requestFullscreen(false);
    }
    applyFullscreen();
    if (elements) {
      if (searchOpen) closeSearch();
      gesture.pointers.clear();
      gesture.pinching = false;
      elements['cad-canvas'].classList.remove('dragging');
    }
  }

  function back() {
    if (state.fullscreen && !fullscreenSuppressed) {
      fullscreenSuppressed = true;
      requestFullscreen(false);
      applyFullscreen();
      return true;
    }
    if (searchOpen) { closeSearch(); return true; }
    if (elements && !elements['cad-details'].hidden) { hideDetails(); return true; }
    if (!libraryVisible) {
      if (documentUI() && documentUI().back()) return true;
      showLibrary(true); return true;
    }
    return false;
  }

  function requestList(force) {
    const now = Date.now();
    if (!force && now - lastListRequest < 1200) return;
    lastListRequest = now;
    api.send('cad.list');
  }

  function normalizeDoc(value) {
    if (!value || typeof value !== 'object') return null;
    const id = value.id == null ? '' : String(value.id);
    if (!id) return null;
    const name = typeof value.name === 'string' && value.name.trim() ? value.name.trim() : '未命名图纸';
    const rawKind = String(value.kind || '').toLowerCase();
    const extension = (name.match(/\.([^.]+)$/) || [])[1];
    const kind = /^(sch|pcb|dwg|dxf|archive|pdf|sheet|model3d|waveform)$/.test(rawKind) ? rawKind :
      (/^sch/i.test(rawKind) || /^schdoc$/i.test(extension) ? 'sch' :
        /^(dwg|dxf)$/i.test(extension) ? extension.toLowerCase() :
          /^(stl|stp|step|igs|iges)$/i.test(extension) ? 'model3d' :
          /^zip$/i.test(extension) ? 'archive' : /^pdf$/i.test(extension) ? 'pdf' :
            /^(xlsx|xlsm|xls|csv|tsv)$/i.test(extension) ? 'sheet' : 'pcb');
    return {
      id: id,
      name: name,
      kind: kind,
      format: kind === 'model3d' ? modelFormat(value.format || extension) : '',
      size: finite(value.size),
      url: typeof value.url === 'string' ? value.url : '',
      archive_parent: value.archive_parent == null ? null : String(value.archive_parent),
      archive_path: value.archive_path == null ? '' : String(value.archive_path)
    };
  }

  function modelFormat(value) {
    const format = String(value || '').toLowerCase();
    return /^(step|stp)$/.test(format) ? 'step' : /^(iges|igs)$/.test(format) ? 'iges' : format === 'stl' ? 'stl' : '';
  }

  function findDoc(id) {
    if (id == null) return null;
    return state.documents.find(function (doc) { return doc.id === String(id); }) || null;
  }

  function updatePageError() {
    if (!elements) return;
    elements['cad-page-error'].textContent = state.error || '';
    elements['cad-page-error'].hidden = !state.error;
  }

  function updateImportState() {
    if (!elements) return;
    document.querySelectorAll('#page-drawings [data-cad-action="import"]').forEach(function (button) {
      button.disabled = state.busy;
      button.setAttribute('aria-busy', state.busy ? 'true' : 'false');
    });
  }

  function renderLibrary() {
    if (!elements) return;
    const topLevel = state.documents.filter(function (doc) { return !doc.archive_parent; });
    elements['cad-library-count'].textContent = topLevel.length ? topLevel.length + ' 份' : '';
    const list = elements['cad-library-list'];
    list.replaceChildren();
    topLevel.forEach(function (doc) {
      const row = document.createElement('div');
      row.className = 'cad-doc-row';

      const open = document.createElement('button');
      open.type = 'button';
      open.className = 'cad-doc-open';
      open.dataset.cadDoc = doc.id;
      open.setAttribute('aria-label', '打开文件 ' + doc.name);

      const kind = document.createElement('span');
      kind.className = 'cad-kind' + (doc.kind === 'sch' ? ' sch' : '') +
        (/^(dwg|dxf)$/.test(doc.kind) ? ' cad-drawing-kind' : '');
      kind.classList.add('kind-' + doc.kind);
      kind.textContent = doc.kind === 'archive' ? 'ZIP' : doc.kind === 'sheet' ? 'XLS' :
        doc.kind === 'model3d' ? (doc.format || '3D').toUpperCase() : doc.kind.toUpperCase();

      const copy = document.createElement('span');
      copy.className = 'cad-doc-copy';
      const name = document.createElement('strong');
      name.textContent = doc.name;
      const meta = document.createElement('small');
      meta.textContent = kindLabel(doc.kind) + (doc.size == null ? '' : ' · ' + formatSize(doc.size));
      copy.append(name, meta);
      open.append(kind, copy);

      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'icon-button cad-doc-menu';
      remove.dataset.cadDelete = doc.id;
      remove.setAttribute('aria-label', '移除图纸 ' + doc.name);
      remove.textContent = '×';

      row.append(open, remove);
      list.append(row);
    });
  }

  function formatSize(bytes) {
    if (bytes == null || bytes < 0) return '';
    if (bytes < 1024) return Math.round(bytes) + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(1) + ' MB';
  }

  async function selectDocument(id) {
    const doc = findDoc(id);
    if (!doc) return;
    if (currentDoc && doc.id !== currentDoc.id && !(await allowEditorLeave())) return;
    api.send('cad.select', {id: doc.id});
    libraryVisible = false;
    loadDocument(doc);
  }

  function syncViews() {
    if (!elements) return;
    refreshEditor();
    if (!state.documents.length) {
      if (documentUI()) documentUI().hide();
      elements['cad-library'].hidden = true;
      elements['cad-viewer'].hidden = true;
      elements['cad-empty'].hidden = false;
      if (hintHidden) elements['cad-hint'].classList.add('hide');
      applyFullscreen();
      return;
    }
    elements['cad-empty'].hidden = true;
    if (libraryVisible || !currentDoc) {
      if (documentUI()) documentUI().hide();
      elements['cad-library'].hidden = false;
      elements['cad-viewer'].hidden = true;
    } else {
      elements['cad-library'].hidden = true;
      elements['cad-viewer'].hidden = isExternalDocument(currentDoc);
      if (isExternalDocument(currentDoc)) {
        if (documentUI()) documentUI().show();
        applyFullscreen();
        return;
      }
      if (documentUI()) documentUI().hide();
      updateDocBar();
      syncModeViews();
      ensure2DRender();
      requestAnimationFrame(function () {
        if (!is2DVisible()) return;
        if (view.needsFit) fit(false);
        else if (view.fitted) refitCurrent(false);
        else {
          clampView();
          scheduleTransform();
        }
      });
    }
    applyFullscreen();
  }

  function showLibrary(force, allowed) {
    if (!allowed && isEditorDirty()) {
      allowEditorLeave().then(function (ok) { if (ok) showLibrary(force, true); });
      return;
    }
    if (!force && !libraryVisible && documentUI() && documentUI().back()) return;
    if (documentUI()) documentUI().clear();
    flush2DTransform();
    if (isStandaloneModel()) abortParse();
    libraryVisible = true;
    cancel3DPreload();
    abort3DCreation();
    schedule3DRelease();
    if (state.fullscreen) {
      fullscreenSuppressed = true;
      requestFullscreen(false);
    }
    if (elements) {
      closeSearch();
      hideDetails();
      syncViews();
      applyFullscreen();
    }
  }

  function showViewer() {
    if (!elements) return;
    libraryVisible = false;
    if (isExternalDocument(currentDoc)) { syncViews(); return; }
    if (documentUI()) documentUI().hide();
    elements['cad-library'].hidden = true;
    elements['cad-empty'].hidden = true;
    elements['cad-viewer'].hidden = false;
    updateDocBar();
    refreshEditor();
    syncModeViews();
    ensure2DRender();
    applyFullscreen();
    requestAnimationFrame(function () {
      if (!is2DVisible()) return;
      if (view.needsFit) fit(false);
      else if (view.fitted) refitCurrent(false);
      else {
        clampView();
        scheduleTransform();
      }
    });
    if (displayMode === '3d' && currentModel && !viewer3D) start3D();
    if (displayMode === '3d') cancel3DRelease(); else schedule3DPreload();
  }

  function resetDocument() {
    if (elements) setMeasureActive(false);
    cancel3DPreload();
    if (documentUI()) documentUI().clear();
    flush2DTransform();
    abortParse();
    abortRender();
    dispose3D();
    ++loadRevision;
    ++renderRevision;
    currentDoc = null;
    currentModel = null;
    componentModelsVisible = true;
    pendingEditCamera = null;
    editorSelection = null;
    refreshEditor();
    currentLayers = [];
    visibleLayers = new Set();
    focusLayer = null;
    displayMode = '2d';
    loadedId = null;
    loadingId = null;
    gesture.pointers.clear();
    gesture.pinching = false;
    gesture.moved = false;
    view.ready = false;
    view.fitted = false;
    view.fitScope = null;
    view.needsFit = false;
    view.base = 1;
    view.box = null;
    view.defaultBox = null;
    view.turns = 0;
    view.flipped = false;
    if (!elements) return;
    if (searchOpen) closeSearch();
    if (elements['cad-layers'].open) elements['cad-layers'].close();
    if (elements['cad-remove-dialog'].open) elements['cad-remove-dialog'].close();
    if (svgMount) svgMount.replaceChildren();
    elements['cad-svg'].style.width = '0px';
    elements['cad-svg'].style.height = '0px';
    elements['cad-error'].hidden = true;
    elements['cad-loading'].hidden = true;
    elements['cad-stage-note'].hidden = true;
    elements['cad-note'].hidden = true;
    elements['cad-details'].hidden = true;
    elements['cad-canvas'].style.visibility = '';
    elements['cad-search-toggle'].hidden = true;
    elements['cad-fullscreen-search'].hidden = true;
    elements['cad-layers-toggle'].hidden = true;
    elements['cad-fullscreen-layers'].hidden = true;
    elements['cad-fullscreen-toggle'].hidden = true;
    elements['cad-export-dxf'].hidden = true;
    elements['cad-focus-status'].hidden = true;
    elements['cad-view-all'].hidden = true;
    elements['cad-3d-stage'].hidden = true;
    elements['cad-3d-loading'].hidden = true;
    elements['cad-3d-error'].hidden = true;
    elements['cad-3d-warning'].hidden = true;
    elements['cad-3d-viewport'].replaceChildren();
    elements['cad-stage'].hidden = false;
    updateModeControls();
    applyFullscreen();
  }

  function updateDocBar() {
    if (!elements) return;
    elements['cad-stage'].classList.toggle('cad-stage-sch', !!(currentDoc && (currentModel ? currentModel.kind : currentDoc.kind) === 'sch'));
    elements['cad-doc-name'].textContent = currentDoc ? currentDoc.name : '图纸';
    elements['cad-doc-meta'].textContent = currentDoc ? docMeta(currentDoc, currentModel) : '';
    const hasComponents = !!(currentModel && Array.isArray(currentModel.components) && currentModel.components.length);
    const drawing = !!(currentModel && /^(dwg|dxf)$/.test(currentModel.kind));
    const hasLayers = supportsLayers() && !!currentLayers.length;
    elements['cad-measure-toggle'].hidden = !drawing;
    elements['cad-fullscreen-measure'].hidden = !drawing;
    if (!drawing && measureActive) setMeasureActive(false);
    elements['cad-search-toggle'].hidden = !hasComponents;
    elements['cad-fullscreen-search'].hidden = !hasComponents;
    elements['cad-search-toggle'].setAttribute('aria-label', drawing ? '搜索图元' : '搜索元件');
    elements['cad-fullscreen-search'].setAttribute('aria-label', drawing ? '搜索图元' : '搜索元件');
    elements['cad-search-input'].placeholder = drawing ? '搜索图元或文字' : '搜索位号、型号或封装';
    elements['cad-search-input'].setAttribute('aria-label', drawing ? '搜索图元' : '搜索元件');
    elements['cad-layers-toggle'].hidden = !hasLayers;
    elements['cad-fullscreen-layers'].hidden = !hasLayers;
    elements['cad-fullscreen-toggle'].hidden = !currentModel;
    elements['cad-export-dxf'].hidden = !(currentModel && currentModel.kind === 'dwg');
    updateExportUI();
    syncLayerFocusUI();
    updateModeControls();
  }

  function docMeta(doc, model) {
    const parts = [model && model.compatReadOnly ? model.format : kindLabel(model ? model.kind : doc.kind)];
    if (model && model.compatReadOnly) parts.push('只读');
    if (doc.kind === 'model3d' && doc.format) parts.unshift(doc.format.toUpperCase());
    if (currentLayers.length) parts.push(currentLayers.length + ' 图层');
    if (model && Array.isArray(model.components) && model.components.length) {
      parts.push(model.components.length + (/^(dwg|dxf)$/.test(model.kind) ? ' 图元' : ' 元件'));
    }
    return parts.join(' · ');
  }

  function kindLabel(kind) {
    return kind === 'sch' ? '原理图' : kind === 'dwg' ? 'CAD · DWG' :
      kind === 'dxf' ? 'DXF' : kind === 'archive' ? '压缩包' : kind === 'pdf' ? 'PDF' :
        kind === 'sheet' ? '表格' : kind === 'waveform' ? '波形' : kind === 'model3d' ? '三维模型' : 'PCB';
  }

  function loadDocument(doc, force, options, allowed) {
    if (!doc) return;
    if (currentDoc && (currentDoc.id !== doc.id || force)) setMeasureActive(false);
    if (!allowed && currentDoc && (force || currentDoc.id !== doc.id) && isEditorDirty()) {
      allowEditorLeave().then(function (ok) { if (ok) loadDocument(doc, force, options, true); });
      return;
    }
    const standalone = doc.kind === 'model3d';
    if (!currentDoc || currentDoc.id !== doc.id || force) cancel3DPreload();
    if (force) { invalidate3DDocument(doc); dispose3D(); }
    if (isExternalDocument(doc)) {
      abortParse(); abortRender(); dispose3D();
      if (!currentDoc || currentDoc.id !== doc.id) {
        ++loadRevision; ++renderRevision; loadingId = null; loadedId = null;
        currentModel = null; focusLayer = null;
      }
      currentDoc = doc; libraryVisible = false;
      documentUI().open(doc, Object.assign({}, options || {}, {force: !!force}));
      syncViews();
      return;
    }
    if (documentUI()) documentUI().activateCad(doc);
    abortParse();
    abortRender();
    if (currentDoc && currentDoc.id !== doc.id) {
      dispose3D();
      displayMode = '2d';
      focusLayer = null;
      currentModel = null;
      currentLayers = [];
      visibleLayers = new Set();
    }
    const cached = !force && cache.get(doc.id);
    const inFlight = !force && loadingId === doc.id;
    if (force) cacheRemove(doc.id);
    currentDoc = doc;
    if (standalone) displayMode = '3d';
    libraryVisible = false;
    if (!cached && !inFlight) {
      ++renderRevision;
      currentModel = null;
      currentLayers = [];
      visibleLayers = new Set();
      focusLayer = null;
    }
    showViewer();
    hideDetails();
    closeSearch();
    updateDocBar();

    if (cached) {
      ++loadRevision;
      setModel(cached.model, doc);
      return;
    }
    if (inFlight) return;

    const revision = ++loadRevision;
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    const signal = controller ? controller.signal : undefined;
    parseAbort = controller;
    loadingId = doc.id;
    loadedId = null;
    currentModel = null;
    showLoading(standalone ? '正在读取模型…' : '正在打开图纸…');

    const parser = window.PowerTestCad;
    if (!standalone && (!parser || typeof parser.parse !== 'function' ||
        (typeof parser.render !== 'function' && typeof parser.renderAsync !== 'function'))) {
      loadingId = null;
      parseAbort = null;
      showError('图纸组件未就绪', '图纸解析组件尚未加载，请更新应用后重试。');
      return;
    }

    const url = typeof api.readDocument === 'function' ? null : localUrl(doc);
    if (!url && typeof api.readDocument !== 'function') {
      loadingId = null;
      parseAbort = null;
      showError('无法读取图纸', '本机图纸地址无效，请重新导入。');
      return;
    }

    const read = typeof api.readDocument === 'function'
      ? Promise.resolve().then(function () { return api.readDocument(doc, signal); })
      : fetch(url, {credentials: 'same-origin', cache: 'no-store', signal: signal}).then(function (response) {
      if (!response.ok) throw new Error('read');
      if (standalone && Number(response.headers && response.headers.get('Content-Length')) > MODEL_FILE_BYTES) {
        throw new Error('模型超过 64 MiB，请简化模型后再打开。');
      }
      return response.arrayBuffer();
    });
    read.then(function (buffer) {
      if (revision !== loadRevision || (controller && controller.signal.aborted)) return null;
      if (!buffer || !buffer.byteLength) throw new Error('empty');
      if (standalone) {
        if (buffer.byteLength > MODEL_FILE_BYTES) throw new Error('模型超过 64 MiB，请简化模型后再打开。');
        if (!modelFormat(doc.format)) throw new Error('暂不支持这个三维模型格式。');
        return {kind: 'model3d', format: modelFormat(doc.format), name: doc.name,
          bytes: new Uint8Array(buffer), components: [], layers: [], warnings: []};
      }
      showLoading('正在解析图纸…');
      return parser.parse(buffer, doc.name, {signal: signal, initialVisibleLayers: true});
    }).then(function (model) {
      if (model == null) return;
      if (revision !== loadRevision || (controller && controller.signal.aborted)) {
        disposeModel(model);
        return;
      }
      if (!model || typeof model !== 'object' || (!standalone && (typeof model.svg !== 'string' || !model.svg.trim()))) {
        throw new Error('render');
      }
      if (parseAbort === controller) parseAbort = null;
      loadingId = null;
      model = cacheSet(doc, model);
      if (libraryVisible) return;
      if (!currentDoc || currentDoc.id !== doc.id) return;
      setModel(model, doc);
    }).catch(function (error) {
      if (controller && controller.signal.aborted) return;
      if (revision !== loadRevision) return;
      if (parseAbort === controller) parseAbort = null;
      loadingId = null;
      if (error && error.message === 'render') {
        showError('图纸未能打开', '图纸已解析，但没有可显示的图形内容。');
      } else if (error && error.message === 'empty') {
        showError('图纸未能打开', '本机图纸内容为空，请重新导入。');
      } else if (error && error.message === 'read') {
        showError('无法读取图纸', '无法读取本机副本，请重新导入后再试。');
      } else {
        showError(standalone ? '无法打开模型' : '无法解析图纸', standalone ?
          (error && error.message ? error.message : '请确认文件是有效的 STL、STEP 或 IGES，且未损坏。') :
          '请确认是有效的 Altium 或 Protel 文件，且未损坏。');
      }
    });
  }

  function localUrl(doc) {
    try {
      const raw = doc.url || ('/cad/' + encodeURIComponent(doc.id));
      const url = new URL(raw, location.href);
      if (url.origin !== location.origin) return null;
      if (url.username || url.password || url.search) return null;
      if (!url.pathname.startsWith('/cad/')) return null;
      return url.href;
    } catch (_) {
      return null;
    }
  }

  function cacheSet(doc, model) {
    const previous = cache.get(doc.id);
    if (previous && previous.model !== model && modelDirty(previous.model)) {
      disposeModel(model);
      return previous.model;
    }
    if (previous && previous.model !== model) disposeModel(previous.model);
    cache.delete(doc.id);
    cache.set(doc.id, {doc: {id: doc.id, name: doc.name, kind: doc.kind}, model: model});
    while (cache.size > CACHE_LIMIT || modelCacheBytes() > MODEL_CACHE_BYTES) {
      const keys = Array.from(cache.keys());
      const key = keys.find(function (item) { return (!currentDoc || item !== currentDoc.id) && !modelDirty(cache.get(item).model); });
      if (key == null) break; // Active models and unsaved sessions are pinned.
      cacheRemove(key);
    }
    return model;
  }

  function modelCacheBytes() {
    let total = 0;
    cache.forEach(function (entry) {
      if (entry.model && entry.model.kind === 'model3d' && entry.model.bytes) total += entry.model.bytes.byteLength || 0;
    });
    return total;
  }

  function modelDirty(model) { const value = editProjection(model); return !!(value && value.dirty); }

  function cacheRemove(id, discard) {
    const entry = cache.get(id);
    if (!entry || !discard && modelDirty(entry.model)) return;
    cache.delete(id);
    disposeModel(entry.model);
  }

  function disposeModel(model) {
    if (!model) return;
    // Standalone buffers are ordinary JS-owned data, not handles owned by the
    // 2D CAD parser. Removing the last model/cache reference releases them.
    if (model.kind === 'model3d') return;
    const core = window.PowerTestCad;
    let disposed = false;
    if (core && typeof core.dispose === 'function') {
      try {
        core.dispose(model);
        disposed = true;
      } catch (_) { }
    }
    if (!disposed && typeof model.dispose === 'function') {
      try { model.dispose(); } catch (_) { }
    }
  }

  function setModel(model, doc) {
    pendingEditCamera = null;
    flush2DTransform();
    const nextId = (doc || currentDoc) ? (doc || currentDoc).id : null;
    if (elements && loadedId && loadedId !== nextId) {
      if (svgMount) svgMount.replaceChildren();
      elements['cad-canvas'].style.visibility = 'hidden';
    }
    dispose3D();
    displayMode = model.kind === 'model3d' ? '3d' : '2d';
    focusLayer = null;
    currentModel = model;
    currentDoc = doc || currentDoc;
    componentModelsVisible = true;
    prepareEditor(model, currentDoc);
    loadedId = nextId;
    loadingId = null;
    currentLayers = (Array.isArray(model.layers) ? model.layers : []).map(function (layer) {
      const id = layer && layer.id != null ? String(layer.id) : '';
      return id ? {id: id, name: typeof layer.name === 'string' && layer.name ? layer.name : id,
        color: typeof layer.color === 'string' ? layer.color : '', visible: layer.visible !== false} : null;
    }).filter(Boolean);
    visibleLayers = new Set(currentLayers.filter(function (layer) { return layer.visible; }).map(function (layer) { return layer.id; }));
    view.scale = 1;
    view.x = 0;
    view.y = 0;
    view.width = 1;
    view.height = 1;
    view.base = 1;
    view.box = null;
    view.defaultBox = model.kind === 'model3d' ? null : viewBoxFromSvgText(model.svg);
    view.turns = 0;
    view.flipped = false;
    view.ready = false;
    view.fitted = false;
    view.fitScope = null;
    view.needsFit = model.kind !== 'model3d';
    updateDocBar();
    updateWarnings(model);
    elements['cad-error'].hidden = true;
    elements['cad-3d-error'].hidden = true;
    elements['cad-3d-warning'].hidden = true;
    elements['cad-details'].hidden = true;
    elements['cad-canvas'].style.visibility = '';
    syncModeViews();
    applyFullscreen();
    if (model.kind === 'model3d') {
      hideLoading();
      if (pageEntered && !libraryVisible) start3D();
    } else renderModel({fit: true});
  }

  function updateWarnings(model) {
    const warnings = Array.isArray(model.warnings) ? model.warnings.filter(function (value) { return typeof value === 'string' && value.trim(); }) : [];
    const note = elements['cad-note'];
    const notices = [], lines = new Set();
    for (const warning of warnings) {
      const matched = /^Preserved malformed field segment at line (\d+)$/.exec(warning);
      if (matched) lines.add(matched[1]);
      else if (notices.length < 48 && !notices.includes(warning)) notices.push(warning);
    }
    if (lines.size) notices.push(lines.size + ' 行含无法识别的字段，已保留原文');
    note.textContent = notices.slice(0, 2).join(' · ');
    note.title = notices.join('\n') + (lines.size ? '\n涉及行号 ' + Array.from(lines).slice(0, 48).join('、') + (lines.size > 48 ? '…' : '') : '');
    note.hidden = !warnings.length;
    elements['cad-stage-note'].hidden = true;
  }

  function renderModel(options) {
    if (!currentModel || currentModel.kind === 'model3d') return;
    const settings = options || {};
    const editCamera = pendingEditCamera && pendingEditCamera.model === currentModel ? pendingEditCamera : null;
    const fitAfter = !!settings.fit;
    const animateFit = !!settings.animate;
    if (renderAbort) {
      try { renderAbort.abort(); } catch (_) { }
      renderAbort = null;
    }
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    renderAbort = controller;
    const revision = ++renderRevision;
    const layered = supportsLayers();
    const renderOptions = {};
    if (layered && currentLayers.length) renderOptions.layers = Array.from(visibleLayers);
    if (layered && focusLayer) {
      renderOptions.focusLayer = focusLayer;
      renderOptions.dimOpacity = 0.15;
    }
    if (controller) renderOptions.signal = controller.signal;

    const parser = window.PowerTestCad || {};
    const finish = function (source) {
      if (controller && controller.signal.aborted) return;
      if (revision !== renderRevision) return;
      if (renderAbort === controller) renderAbort = null;
      const applied = applyRenderedSource(source, fitAfter, animateFit, !!settings.preserveCamera || !!editCamera,
        editCamera && editCamera.translation);
      if (applied && pendingEditCamera === editCamera) pendingEditCamera = null;
    };

    function finishSync() {
      if (revision !== renderRevision) return;
      let source = currentModel.svg;
      try {
        const render = parser.render;
        if (typeof render === 'function') {
          const output = render(currentModel, renderOptions);
          if (typeof output === 'string' && output.trim()) source = output;
        }
      } catch (error) {
        if (typeof console !== 'undefined' && console.warn) console.warn('CAD render fallback', error);
      }
      finish(source);
    }

    if (typeof parser.renderAsync === 'function') {
      let pending = null;
      try {
        pending = parser.renderAsync(currentModel, renderOptions);
      } catch (error) {
        if (typeof console !== 'undefined' && console.warn) console.warn('CAD renderAsync fallback', error);
      }
      if (pending && typeof pending.then === 'function') {
        pending.then(function (output) {
          if (controller && controller.signal.aborted) return;
          if (revision !== renderRevision) return;
          if (typeof output === 'string' && output.trim()) finish(output);
          else finishSync();
        }).catch(function (error) {
          if (controller && controller.signal.aborted) return;
          if (revision !== renderRevision) return;
          if (error && error.name === 'AbortError') return;
          if (typeof console !== 'undefined' && console.warn) console.warn('CAD renderAsync fallback', error);
          finishSync();
        });
        return;
      }
      if (typeof pending === 'string' && pending.trim()) {
        finish(pending);
        return;
      }
    }
    finishSync();
  }

  function applyRenderedSource(source, fitAfter, animateFit, preserveCamera, cameraTranslation) {
    const previousBox = view.box, previousScale = view.scale, previousFactor = view.base * previousScale;
    const previousOrientation = orientation2D();
    let prepared = null;
    try {
      prepared = prepareSvg(source, currentModel);
      if (!prepared && source !== currentModel.svg) prepared = prepareSvg(currentModel.svg, currentModel);
    } catch (error) {
      if (typeof console !== 'undefined' && console.warn) console.warn('CAD SVG preparation failed', error);
    }
    if (!prepared) {
      showError('图纸未能渲染', '图纸已解析，但无法生成预览。');
      return false;
    }

    view.width = prepared.width;
    view.height = prepared.height;
    view.base = prepared.base;
    view.box = prepared.box;
    const host = elements['cad-svg'];
    host.style.width = prepared.width + 'px';
    host.style.height = prepared.height + 'px';
    clearLocationMark();
    if (svgMount) svgMount.replaceChildren(prepared.node);
    if (measureActive) drawMeasure();

    host.setAttribute('role', 'img');
    host.setAttribute('aria-label', (currentDoc ? currentDoc.name + '，' : '') +
      kindLabel(currentModel && currentModel.kind) + ' 图纸');

    elements['cad-canvas'].style.visibility = '';
    hideLoading();
    view.ready = true;
    if (currentDoc && !isEditorDirty()) window.dispatchEvent(new CustomEvent('drawing-rendered',{detail:currentDoc.id}));
    if (preserveCamera && previousBox) {
      // Keep absolute source coordinates fixed even when Altium renormalizes
      // the SVG content origin after text expands its bounds.
      view.scale = previousFactor / prepared.base;
      const next = orientation2D();
      const dx = (prepared.box.x - previousBox.x + (cameraTranslation ? cameraTranslation.x : 0)) * previousFactor;
      const dy = (prepared.box.y - previousBox.y + (cameraTranslation ? cameraTranslation.y : 0)) * previousFactor;
      view.x += next.a * dx + next.c * dy + previousOrientation.e * previousScale - next.e * view.scale;
      view.y += next.b * dx + next.d * dy + previousOrientation.f * previousScale - next.f * view.scale;
      applyTransform();
    } else if (fitAfter || view.needsFit) fit(animateFit);
    else if (view.fitted) refitCurrent(animateFit);
    else {
      clampView();
      applyTransform();
    }
    if (!pageEntered || elements['cad-stage'].clientWidth === 0) view.needsFit = true;
    updateScopeControls();
    schedule3DPreload();
    return true;
  }

  function abortRender() {
    if (renderAbort) {
      try { renderAbort.abort(); } catch (_) { }
      renderAbort = null;
    }
    ++renderRevision;
  }

  function abortParse() {
    if (parseAbort) {
      try { parseAbort.abort(); } catch (_) { }
      parseAbort = null;
    }
    ++loadRevision;
    loadingId = null;
    if (elements) {
      elements['cad-loading'].hidden = true;
      if (isStandaloneModel() && !currentModel) hide3DLoading();
    }
  }

  function prepareSvg(text, model) {
    if (typeof text !== 'string' || !text.trim()) return null;
    let doc;
    try {
      doc = new DOMParser().parseFromString(text, 'image/svg+xml');
    } catch (_) {
      return null;
    }
    if (!doc || doc.getElementsByTagName('parsererror').length) return null;
    const root = doc.documentElement;
    if (!root || root.localName !== 'svg') return null;

    doc.querySelectorAll('script,foreignObject,iframe,object,embed,audio,video,canvas').forEach(function (node) {
      node.remove();
    });
    doc.querySelectorAll('*').forEach(function (node) {
      Array.from(node.attributes).forEach(function (attribute) {
        const name = attribute.name.toLowerCase();
        if (name.indexOf('on') === 0) {
          node.removeAttribute(attribute.name);
          return;
        }
        if (/\burl\s*\(\s*['"]?(?!#|data:)/i.test(String(attribute.value || ''))) {
          node.removeAttribute(attribute.name);
          return;
        }
        if (name === 'href' || name === 'xlink:href') {
          const value = String(attribute.value || '').trim();
          if (!/^#/.test(value) && !/^data:image\//i.test(value)) node.removeAttribute(attribute.name);
        }
      });
    });
    doc.querySelectorAll('style').forEach(function (node) {
      if (/@import|url\s*\(\s*['"]?(?!#|data:)/i.test(node.textContent || '')) node.remove();
    });

    const box = parseViewBox(root.getAttribute('viewBox'));
    const bounds = model && (model.contentBounds || model.bounds) ? (model.contentBounds || model.bounds) : null;
    let width = box && box.width > 0 ? box.width : finite(bounds && bounds.width);
    let height = box && box.height > 0 ? box.height : finite(bounds && bounds.height);
    if (!width || width <= 0) width = parseLength(root.getAttribute('width')) || 1000;
    if (!height || height <= 0) height = parseLength(root.getAttribute('height')) || 700;
    let boxX = box ? box.x : finite(bounds && bounds.x);
    let boxY = box ? box.y : finite(bounds && bounds.y);
    if (!box) {
      boxX = boxX == null ? 0 : boxX;
      boxY = boxY == null ? 0 : boxY;
      root.setAttribute('viewBox', boxX + ' ' + boxY + ' ' + width + ' ' + height);
    }
    root.setAttribute('width', '100%');
    root.setAttribute('height', '100%');
    root.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    root.setAttribute('focusable', 'false');
    const canvasStyle = 'display:block;width:100%;height:100%;max-width:none;pointer-events:none;' +
      'user-select:none;-webkit-user-select:none';
    const rootStyle = (root.getAttribute('style') || '').trim();
    root.setAttribute('style', (rootStyle ? rootStyle.replace(/;?$/, ';') : '') + canvasStyle);
    // Normalize both small and large source units before applying shared zoom limits.
    const base = BASE_SIZE / Math.max(width, height);
    return {
      node: document.importNode(root, true),
      width: Math.max(1, width * base),
      height: Math.max(1, height * base),
      base: base,
      box: {x: boxX, y: boxY, width: width, height: height}
    };
  }

  function parseViewBox(value) {
    if (!value) return null;
    const parts = String(value).trim().split(/[\s,]+/).map(Number);
    if (parts.length !== 4 || !parts.every(Number.isFinite)) return null;
    if (parts[2] <= 0 || parts[3] <= 0) return null;
    return {x: parts[0], y: parts[1], width: parts[2], height: parts[3]};
  }

  function parseLength(value) {
    if (!value) return null;
    const match = String(value).trim().match(/^([\d.]+)(px)?$/i);
    const number = match ? Number(match[1]) : NaN;
    return Number.isFinite(number) && number > 0 ? number : null;
  }

  function showLoading(copy) {
    if (!elements) return;
    if (isStandaloneModel()) {
      elements['cad-3d-loading-copy'].textContent = copy || '正在读取模型…';
      elements['cad-3d-loading'].hidden = false;
      elements['cad-3d-error'].hidden = true;
      elements['cad-3d-warning'].hidden = true;
      elements['cad-loading'].hidden = true;
      return;
    }
    elements['cad-loading-copy'].textContent = copy || '正在打开图纸…';
    elements['cad-loading'].hidden = false;
    elements['cad-error'].hidden = true;
    elements['cad-canvas'].style.visibility = 'hidden';
  }

  function hideLoading() {
    if (!elements) return;
    elements['cad-loading'].hidden = true;
    elements['cad-error'].hidden = true;
    elements['cad-canvas'].style.visibility = '';
  }

  function showError(title, copy) {
    if (!elements) return;
    if (isStandaloneModel()) {
      show3DError(copy || title || '模型未能打开，请重试。');
      return;
    }
    elements['cad-loading'].hidden = true;
    elements['cad-error'].hidden = false;
    elements['cad-error-title'].textContent = title || '图纸未能打开';
    elements['cad-error-copy'].textContent = copy || '请重试。';
    elements['cad-canvas'].style.visibility = 'hidden';
    elements['cad-details'].hidden = true;
  }

  function openLayers() {
    if (!supportsLayers() || !currentLayers.length || !elements) return;
    const list = elements['cad-layer-list'];
    list.replaceChildren();
    const showVisibility = displayMode !== '3d';
    currentLayers.forEach(function (layer) {
      const row = document.createElement('div');
      row.className = 'cad-layer-row';
      if (focusLayer === layer.id) row.classList.add('focused');
      if (!visibleLayers.has(layer.id)) row.classList.add('hidden-layer');

      if (showVisibility) {
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.checked = visibleLayers.has(layer.id);
        input.dataset.layerId = layer.id;
        input.setAttribute('aria-label', '显示图层 ' + layer.name);
        row.append(input);
      }

      const focus = document.createElement('button');
      focus.type = 'button';
      focus.className = 'cad-layer-focus';
      focus.dataset.cadLayerFocus = layer.id;
      focus.setAttribute('aria-pressed', focusLayer === layer.id ? 'true' : 'false');
      focus.setAttribute('aria-label', (focusLayer === layer.id ? '取消高亮 ' : '高亮单层 ') + layer.name);

      const swatch = document.createElement('span');
      swatch.className = 'cad-layer-swatch';
      if (layer.color) {
        try {
          if (!window.CSS || !CSS.supports || CSS.supports('color', layer.color)) swatch.style.background = layer.color;
        } catch (_) { }
      }

      const name = document.createElement('span');
      name.className = 'cad-layer-name';
      name.textContent = layer.name;

      const badge = document.createElement('span');
      badge.className = 'cad-layer-focus-badge';
      badge.textContent = focusLayer === layer.id ? '已高亮' : '高亮';

      focus.append(swatch, name, badge);
      row.append(focus);
      list.append(row);
    });
    syncLayerFocusUI();
    if (!elements['cad-layers'].open) elements['cad-layers'].show();
  }

  function syncLayerFocusUI() {
    if (!elements) return;
    elements['cad-layer-list'].querySelectorAll('[data-cad-layer-focus]').forEach(function (button) {
      const active = button.dataset.cadLayerFocus === focusLayer;
      const row = button.closest('.cad-layer-row');
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
      button.setAttribute('aria-label', (active ? '取消高亮 ' : '高亮单层 ') +
        (currentLayers.find(function (item) { return item.id === button.dataset.cadLayerFocus; }) || {}).name);
      const badge = button.querySelector('.cad-layer-focus-badge');
      if (badge) badge.textContent = active ? '已高亮' : '高亮';
      if (row) row.classList.toggle('focused', active);
    });
    const selected = currentLayers.find(function (layer) { return layer.id === focusLayer; });
    elements['cad-layer-reset'].disabled = !selected;
    elements['cad-layer-status'].textContent = selected ? selected.name + ' 高亮 · 其它层变暗' : '选择图层高亮，其它层自动变暗';
    elements['cad-focus-status'].hidden = !selected;
    elements['cad-focus-status'].textContent = selected ? selected.name + ' · 恢复全部' : '';
    ['cad-layers-toggle', 'cad-fullscreen-layers'].forEach(function (id) {
      elements[id].classList.toggle('cad-focus-active', !!selected);
      elements[id].setAttribute('aria-label', selected ? '图层：' + selected.name + ' 已高亮' : '图层与单层高亮');
    });
  }

  function toggleLayerFocus(id) {
    if (!supportsLayers()) return;
    const layer = currentLayers.find(function (item) { return item.id === String(id); });
    if (!layer) return;
    if (!visibleLayers.has(layer.id)) {
      visibleLayers.add(layer.id);
      const input = Array.from(elements['cad-layer-list'].querySelectorAll('input[data-layer-id]'))
        .find(function (item) { return item.dataset.layerId === layer.id; });
      if (input) {
        input.checked = true;
        const row = input.closest('.cad-layer-row');
        if (row) row.classList.remove('hidden-layer');
      }
    }
    focusLayer = focusLayer === layer.id ? null : layer.id;
    syncLayerFocusUI();
    renderModel({fit: false});
    if (displayMode === '3d' && viewer3D) {
      try { viewer3D.setLayerFocus(focusLayer); } catch (error) { warn3D(error); }
    }
  }

  function clearLayerFocus() {
    if (!focusLayer) return;
    focusLayer = null;
    syncLayerFocusUI();
    renderModel({fit: false});
    if (viewer3D && typeof viewer3D.setLayerFocus === 'function') {
      try { viewer3D.setLayerFocus(null); } catch (error) { warn3D(error); }
    }
  }

  function onLayerChange(event) {
    const input = event.target;
    const id = input && input.dataset ? input.dataset.layerId : null;
    if (!id) return;
    if (input.checked) {
      visibleLayers.add(id);
    } else {
      visibleLayers.delete(id);
      if (focusLayer === id) {
        focusLayer = null;
        if (viewer3D && typeof viewer3D.setLayerFocus === 'function') {
          try { viewer3D.setLayerFocus(null); } catch (error) { warn3D(error); }
        }
      }
    }
    const row = input.closest('.cad-layer-row');
    if (row) row.classList.toggle('hidden-layer', !input.checked);
    syncLayerFocusUI();
    renderModel({fit: false});
  }

  function openSearch() {
    if (!currentModel) return;
    searchOpen = true;
    elements['cad-search'].hidden = false;
    elements['cad-search-input'].value = '';
    elements['cad-search-results'].hidden = true;
    elements['cad-search-results'].replaceChildren();
    elements['cad-search-input'].focus();
  }

  function closeSearch() {
    if (!elements) return;
    searchOpen = false;
    elements['cad-search'].hidden = true;
    elements['cad-search-results'].hidden = true;
    elements['cad-search-results'].replaceChildren();
    elements['cad-search-input'].blur();
  }

  function componentDetail(component) {
    const primary=[component.comment,component.libraryReference,component.footprint]
      .map(s=>String(s||'').trim()).filter(s=>s && s!=='*' && s!==component.designator)
    return Array.from(new Set(primary)).slice(0,3).join(' · ') || component.description || ''
  }
  function normalizeSearch(value) {
    return String(value||'').normalize('NFKC').toLowerCase().trim()
  }
  function renderSearchResults() {
    if (!currentModel || !searchOpen) return;
    const query = normalizeSearch(elements['cad-search-input'].value);
    const results = elements['cad-search-results'];
    results.replaceChildren();
    if (!query) {
      results.hidden = true;
      return;
    }
    const components = Array.isArray(currentModel.components) ? currentModel.components : [];
    const buckets=[[],[],[],[],[]],terms=query.split(/\s+/)
    for(const component of components){
      const ref=normalizeSearch(component.designator||component.id)
      const info=[component.comment,component.libraryReference,component.footprint,component.description].map(normalizeSearch)
      const rank=ref===query?0:info.includes(query)?1:ref.startsWith(query)?2:ref.includes(query)?3:4
      if(rank===4&&!terms.every(q=>ref.includes(q)||info.some(v=>v.includes(q))))continue
      if(buckets[rank].length<40)buckets[rank].push(component)
      if(buckets[0].length===40)break
    }
    const matches=buckets.flat().slice(0,40);
    if (!matches.length) {
      const empty = document.createElement('div');
      empty.className = 'cad-search-empty';
      empty.textContent = '未找到匹配元件';
      results.append(empty);
      results.hidden = false;
      return;
    }
    matches.forEach(function (component) {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.cadComponent = String(component.id == null ? component.designator : component.id);
      const name = document.createElement('strong');
      name.textContent = component.designator || String(component.id == null ? '元件' : component.id);
      const detail = document.createElement('span');
      detail.textContent = componentDetail(component); detail.title=detail.textContent;
      button.append(name, detail);
      results.append(button);
    });
    results.hidden = false;
  }

  function selectComponent(id) {
    if (!currentModel) return;
    const components = Array.isArray(currentModel.components) ? currentModel.components : [];
    const component = components.find(function (item) {
      return String(item.id == null ? item.designator : item.id) === String(id);
    });
    if (!component) return;
    if (displayMode === '3d') setDisplayMode('2d');
    elements['cad-details-name'].textContent = component.designator || String(component.id == null ? '元件' : component.id);
    elements['cad-details-comment'].textContent = componentDetail(component) || '无型号信息';
    elements['cad-details-comment'].title = elements['cad-details-comment'].textContent;
    elements['cad-details'].hidden = false;
    closeSearch();
    locateComponent(component);
  }

  function locateComponent(component) {
    const componentId = component.id == null ? component.designator : component.id;
    let bounds = null;
    const locate = window.PowerTestCad && window.PowerTestCad.locate;
    if (typeof locate === 'function') {
      try {
        bounds = normalizeBounds(locate(currentModel, {componentId: componentId}));
      } catch (error) {
        if (typeof console !== 'undefined' && console.warn) console.warn('CAD locate failed', error);
      }
    }
    if (!bounds) bounds = normalizeBounds(component.bounds);
    if (bounds) locateBounds(bounds);
  }

  function normalizeBounds(value) {
    if (!value || typeof value !== 'object') return null;
    const x = finite(value.x);
    const y = finite(value.y);
    const width = finite(value.width);
    const height = finite(value.height);
    if (x == null || y == null || width == null || height == null) return null;
    if (!(width > 0) || !(height > 0)) return null;
    return {x: x, y: y, width: width, height: height};
  }

  // Keep adjacent terminals and wiring in view. The four corners live
  // alongside the document, never in its SVG or the stored thumbnail.
  let locationMark = null, locationTimer;
  function clearLocationMark() {
    clearTimeout(locationTimer);
    if (locationMark) locationMark.remove();
    locationMark = null;
  }
  function markLocation(bounds) {
    clearLocationMark();
    const svg = svgMount && svgMount.querySelector('svg');
    const box = view.box, baseBox = view.defaultBox || view.box;
    if (!svg || !box || !baseBox || !(baseBox.width > 0 && baseBox.height > 0)) return;
    const ns = 'http://www.w3.org/2000/svg';
    const mark = document.createElementNS(ns,'svg');
    const px = 1 / (view.base * view.scale);
    const sx = box.width / baseBox.width, sy = box.height / baseBox.height;
    const x = box.x + (bounds.x - baseBox.x) * sx - 9 * px;
    const y = box.y + (bounds.y - baseBox.y) * sy - 9 * px;
    const w = bounds.width * sx + 18 * px, h = bounds.height * sy + 18 * px;
    const arm = Math.min(16 * px, w * .29, h * .29);
    const outline = [[x,y,1,1],[x+w,y,-1,1],[x,y+h,1,-1],[x+w,y+h,-1,-1]].map(([a,b,i,j]) =>
      'M '+(a+i*arm)+' '+b+' H '+a+' V '+(b+j*arm)).join(' ');
    mark.setAttribute('viewBox',[box.x,box.y,box.width,box.height].join(' '));
    mark.setAttribute('aria-hidden','true');
    mark.setAttribute('data-location-mark','true');
    mark.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible';
    const accent=getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#007aff';
    for (const [color,thickness] of [['rgba(255,255,255,.84)',4.6],[accent,2.6]]) {
      const path = document.createElementNS(ns,'path');
      path.setAttribute('d',outline);
      path.setAttribute('stroke',color);
      path.setAttribute('stroke-width',String(thickness*px));
      path.setAttribute('stroke-linecap','round');
      path.setAttribute('stroke-linejoin','round');
      path.setAttribute('fill','none');
      mark.appendChild(path);
    }
    svgMount.style.position='relative';
    svgMount.appendChild(mark);
    locationMark=mark;
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      mark.animate([{opacity:1,offset:0},{opacity:1,offset:.78},{opacity:0,offset:1}],{duration:2250,fill:'forwards'});
    }
    locationTimer=setTimeout(clearLocationMark,2300);
  }
  function locateBounds(bounds) {
    let area=bounds;
    const kind=currentModel && currentModel.kind;
    if (kind==='sch'||kind==='pcb') {
      const extent=Math.max(bounds.width,bounds.height);
      const pad=kind==='sch'?Math.max(48,extent*.18):Math.max(95,extent*.34);
      area={x:bounds.x-pad,y:bounds.y-pad,width:bounds.width+pad*2,height:bounds.height+pad*2};
    }
    if (!frameBounds(area, true, 'locate', false)) return false;
    if (area!==bounds) markLocation(bounds);
    hideHint();
    return true;
  }

  function viewBoxFromSvgText(text) {
    if (typeof text !== 'string') return null;
    const open = text.match(/<svg\b[^>]*>/i);
    if (!open) return null;
    const attribute = open[0].match(/\bviewBox\s*=\s*(?:"([^"]*)"|'([^']*)')/i);
    if (!attribute) return null;
    return parseViewBox(attribute[1] != null ? attribute[1] : attribute[2]);
  }

  function hideDetails() {
    clearLocationMark();
    if (elements) elements['cad-details'].hidden = true;
  }

  function askRemove(id) {
    const doc = findDoc(id);
    if (!doc || !elements) return;
    pendingRemoveId = doc.id;
    elements['cad-remove-copy'].textContent = '仅删除本机副本“' + doc.name + '”，不会影响原始文件。';
    elements['cad-remove-dialog'].showModal();
  }

  async function confirmRemove() {
    if (!pendingRemoveId) return;
    if (currentDoc && currentDoc.id === pendingRemoveId && !(await allowEditorLeave())) return;
    const id = pendingRemoveId;
    pendingRemoveId = null;
    elements['cad-remove-dialog'].close();
    invalidate3DDocument(findDoc(id));
    cacheRemove(id);
    if (currentDoc && currentDoc.id === id) {
      resetDocument();
      libraryVisible = true;
      syncViews();
    }
    api.send('cad.remove', {id: id});
  }

  const measureUnitNames = {1:'英寸',2:'英尺',3:'英里',4:'mm',5:'cm',6:'m',7:'km',8:'微英寸',9:'密耳',10:'码',11:'埃',12:'nm',13:'μm',14:'dm',15:'dam',16:'hm',17:'Gm',18:'天文单位',19:'光年',20:'秒差距',21:'美制测量英尺',22:'美制测量英寸',23:'美制测量码',24:'美制测量英里'};
  function measureUnit() { return measureUnitNames[Number(currentModel && currentModel.drawingUnits)] || '图纸单位'; }
  function setMeasureActive(active) {
    measureActive = !!active && !!currentModel && /^(dwg|dxf)$/.test(currentModel.kind); measurePoints = [];
    if (!elements) return;
    ['cad-measure-toggle', 'cad-fullscreen-measure'].forEach(function(id) { if(elements[id]) elements[id].setAttribute('aria-pressed', String(measureActive)); });
    if(elements['cad-measure-panel']) elements['cad-measure-panel'].hidden = !measureActive; clearMeasure();
  }
  function clearMeasure() { measurePoints = []; if(elements && elements['cad-measure-result']) elements['cad-measure-result'].textContent = '点击图纸选择第一点'; drawMeasure(); }
  function drawMeasure() {
    const svg = svgMount && svgMount.querySelector('svg'); if(!svg) return;
    const old = svg.querySelector('[data-cad-measure-overlay]'); if(old) old.remove();
    if(!measureActive || !measurePoints.length) return;
    const ns='http://www.w3.org/2000/svg', g=document.createElementNS(ns,'g');
    g.setAttribute('data-cad-measure-overlay',''); g.setAttribute('pointer-events','none');
    const matrix=svg.getScreenCTM(); const scale=matrix ? Math.hypot(matrix.a,matrix.b) : 0; const radius=scale>0 ? 4/scale : 1;
    if(measurePoints.length===2) { const line=document.createElementNS(ns,'line');
      line.setAttribute('x1',measurePoints[0].x);line.setAttribute('y1',measurePoints[0].y);line.setAttribute('x2',measurePoints[1].x);line.setAttribute('y2',measurePoints[1].y);line.setAttribute('stroke','#16d6ff');line.setAttribute('stroke-width','2');line.setAttribute('vector-effect','non-scaling-stroke');g.appendChild(line); }
    measurePoints.forEach(function(p){const mark=document.createElementNS(ns,'circle');mark.setAttribute('cx',p.x);mark.setAttribute('cy',p.y);mark.setAttribute('r',radius);mark.setAttribute('fill','#16d6ff');g.appendChild(mark);}); svg.appendChild(g);
  }
  function measureTap(event) {
    flush2DTransform(); const svg=svgMount && svgMount.querySelector('svg'), matrix=svg && svg.getScreenCTM(); if(!svg || !matrix) return;
    let p; try { p=svg.createSVGPoint(); p.x=event.clientX; p.y=event.clientY; p=p.matrixTransform(matrix.inverse()); } catch (_) { return; }
    if(!Number.isFinite(p.x)||!Number.isFinite(p.y)) return; if(measurePoints.length>=2) measurePoints=[]; measurePoints.push({x:p.x,y:p.y});
    if(measurePoints.length===1) elements['cad-measure-result'].textContent='已选择第一点，请选择第二点';
    else { const dx=Math.abs(measurePoints[1].x-measurePoints[0].x),dy=Math.abs(measurePoints[1].y-measurePoints[0].y); const f=n=>Number(n.toPrecision(6)).toString(), unit=measureUnit();
      elements['cad-measure-result'].textContent='距离 '+f(Math.hypot(dx,dy))+' '+unit+' · 水平 '+f(dx)+' · 垂直 '+f(dy); } drawMeasure();
  }

  function bindStage() {
    const stage = elements['cad-stage'];
    stage.addEventListener('pointerdown', onPointerDown);
    stage.addEventListener('pointermove', onPointerMove);
    stage.addEventListener('pointerup', onPointerUp);
    stage.addEventListener('pointercancel', onPointerCancel);
    stage.addEventListener('wheel', onWheel, {passive: false});
    stage.addEventListener('keydown', onKeyDown);
  }

  function localPoint(event) {
    const rect = elements['cad-stage'].getBoundingClientRect();
    return {x: event.clientX - rect.left, y: event.clientY - rect.top};
  }

  function orientation2D() {
    let [a, b, c, d] = QUARTER_TURNS[view.turns];
    if (view.flipped) { a = -a; b = -b; }
    // Move the rotated or mirrored bounds back into positive layout space.
    const e = -Math.min(0, a * view.width, c * view.height);
    const f = -Math.min(0, b * view.width, d * view.height);
    return {a: a, b: b, c: c, d: d, e: e, f: f};
  }

  function orientedPoint(point, matrix) {
    return {x: matrix.a * point.x + matrix.c * point.y + matrix.e,
      y: matrix.b * point.x + matrix.d * point.y + matrix.f};
  }

  function layoutPoint(point, matrix) {
    const x = (point.x - view.x) / view.scale - matrix.e;
    const y = (point.y - view.y) / view.scale - matrix.f;
    return {x: matrix.a * x + matrix.b * y, y: matrix.c * x + matrix.d * y};
  }

  function change2DOrientation(turns, flipped) {
    if (!is2DVisible() || !isPcb() || !view.ready || (view.turns === turns && view.flipped === flipped)) return;
    const stage = elements['cad-stage'];
    const center = {x: stage.clientWidth / 2, y: stage.clientHeight / 2};
    const anchor = layoutPoint(center, orientation2D());
    view.turns = turns;
    view.flipped = flipped;
    if (view.fitted && view.fitScope) {
      frameScope(view.fitScope, false);
    } else {
      const point = orientedPoint(anchor, orientation2D());
      view.x = center.x - point.x * view.scale;
      view.y = center.y - point.y * view.scale;
      clampView();
      applyTransform(false);
    }
    updateScopeControls();
  }

  function flush2DTransform() {
    if (transformFrame) {
      cancelAnimationFrame(transformFrame);
      transformFrame = 0;
      writeTransform();
    }
  }

  function onPointerDown(event) {
    if (!currentModel) return;
    if (!event.target.closest('#cad-canvas')) return;
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    event.preventDefault();
    cancelTransformAnimation();
    try { elements['cad-stage'].focus({preventScroll: true}); } catch (_) { }
    const point = localPoint(event);
    gesture.pointers.set(event.pointerId, point);
    try { elements['cad-stage'].setPointerCapture(event.pointerId); } catch (_) { }
    hideHint();
    if (gesture.pointers.size === 1) {
      gesture.start = point;
      gesture.startX = view.x;
      gesture.startY = view.y;
      gesture.pinching = false;
      gesture.moved = false;
      elements['cad-canvas'].classList.add('dragging');
    } else if (gesture.pointers.size === 2) {
      beginPinch();
      gesture.moved = true;
    }
  }

  function onPointerMove(event) {
    if (!gesture.pointers.has(event.pointerId)) return;
    event.preventDefault();
    const point = localPoint(event);
    gesture.pointers.set(event.pointerId, point);
    if (gesture.pointers.size >= 2) {
      if (!gesture.pinching) beginPinch();
      const values = Array.from(gesture.pointers.values());
      const a = values[0], b = values[1];
      const distance = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const center = {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2};
      const scale = clamp(gesture.startScale * (distance / (gesture.startDistance || 1)), MIN_SCALE, MAX_SCALE);
      const ratio = scale / (gesture.startScale || 1);
      view.scale = scale;
      view.x = center.x - (gesture.startCenter.x - gesture.startTx) * ratio;
      view.y = center.y - (gesture.startCenter.y - gesture.startTy) * ratio;
      view.fitted = false;
      view.fitScope = null;
      view.needsFit = false;
      clampView();
      scheduleTransform();
      return;
    }
    const dx = point.x - gesture.start.x;
    const dy = point.y - gesture.start.y;
    if (!gesture.moved && Math.hypot(dx, dy) > 4) gesture.moved = true;
    if (!gesture.moved) return;
    if (gesture.pinching) {
      gesture.pinching = false;
      gesture.start = point;
      gesture.startX = view.x;
      gesture.startY = view.y;
      return;
    }
    view.x = gesture.startX + dx;
    view.y = gesture.startY + dy;
    view.fitted = false;
    view.fitScope = null;
    view.needsFit = false;
    clampView();
    scheduleTransform();
  }

  function onPointerUp(event) {
    if (!gesture.pointers.has(event.pointerId)) return;
    const tap = !gesture.moved && !gesture.pinching && gesture.pointers.size === 1;
    gesture.pointers.delete(event.pointerId);
    if (tap && measureActive) measureTap(event);
    else if (tap && editor) editor.handleCanvasTap({clientX: event.clientX, clientY: event.clientY,
      pointerType: event.pointerType, button: event.button, pointerCount: 1});
    try { elements['cad-stage'].releasePointerCapture(event.pointerId); } catch (_) { }
    if (gesture.pointers.size === 0) {
      flush2DTransform();
      elements['cad-canvas'].classList.remove('dragging');
      gesture.pinching = false;
      gesture.moved = false;
    } else {
      const remaining = Array.from(gesture.pointers.values())[0];
      gesture.pinching = false;
      gesture.start = remaining;
      gesture.startX = view.x;
      gesture.startY = view.y;
      gesture.moved = true;
    }
  }

  function onPointerCancel(event) {
    gesture.pointers.delete(event.pointerId);
    if (!gesture.pointers.size) {
      flush2DTransform();
      gesture.pinching = false;
      gesture.moved = false;
      elements['cad-canvas'].classList.remove('dragging');
    }
  }

  function beginPinch() {
    const values = Array.from(gesture.pointers.values());
    if (values.length < 2) return;
    const a = values[0], b = values[1];
    gesture.startDistance = Math.hypot(a.x - b.x, a.y - b.y) || 1;
    gesture.startScale = view.scale;
    gesture.startCenter = {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2};
    gesture.startTx = view.x;
    gesture.startTy = view.y;
    gesture.pinching = true;
  }

  let lastScroll=-1000, precision=-1;
  function onWheel(event) {
    if (!currentModel) return;
    event.preventDefault();
    const point = localPoint(event);
    // Mac trackpads pan naturally. A pinch is delivered as Ctrl + wheel.
    const scrolling = document.documentElement.dataset.scroll || 'auto';
    if (scrolling === 'auto' && !event.ctrlKey && event.timeStamp - lastScroll > 210) {
      precision = window.mac?.precision?.() ?? -1;
    }
    if (!event.ctrlKey) lastScroll = event.timeStamp;
    const precise = precision === -1 ? event.deltaMode === 0 && (event.deltaX !== 0 || Math.abs(event.deltaY) < 40 || event.deltaY % 1 !== 0) : precision === 1;
    if (!event.ctrlKey && !event.metaKey && !event.altKey && (scrolling === 'pan' || (scrolling === 'auto' && precise))) {
      panBy(-event.deltaX, -event.deltaY);
      return;
    }
    const factor = Math.exp(-event.deltaY * (event.ctrlKey ? .01 : .0018));
    zoomAt(view.scale * factor, point.x, point.y);
  }

  function onKeyDown(event) {
    if (!currentModel) return;
    if (event.key === 'Escape' && measureActive) { setMeasureActive(false); event.preventDefault(); return; }
    const step = 44;
    if (event.key === '+' || event.key === '=') {
      event.preventDefault();
      zoomAt(view.scale * 1.35, elements['cad-stage'].clientWidth / 2, elements['cad-stage'].clientHeight / 2);
    } else if (event.key === '-' || event.key === '_') {
      event.preventDefault();
      zoomAt(view.scale / 1.35, elements['cad-stage'].clientWidth / 2, elements['cad-stage'].clientHeight / 2);
    } else if (event.key === '0') {
      event.preventDefault();
      fit();
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      panBy(step, 0);
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      panBy(-step, 0);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      panBy(0, step);
    } else if (event.key === 'ArrowDown') {
      event.preventDefault();
      panBy(0, -step);
    }
  }

  function panBy(dx, dy) {
    view.x += dx;
    view.y += dy;
    view.fitted = false;
    view.fitScope = null;
    view.needsFit = false;
    clampView();
    scheduleTransform();
  }

  function zoomAt(scale, x, y) {
    const next = clamp(scale, MIN_SCALE, MAX_SCALE);
    if (!view.width || !view.height) return;
    const ratio = next / (view.scale || 1);
    view.x = x - (x - view.x) * ratio;
    view.y = y - (y - view.y) * ratio;
    view.scale = next;
    view.fitted = false;
    view.fitScope = null;
    view.needsFit = false;
    clampView();
    scheduleTransform();
    hideHint();
  }

  function ensure2DRender() {
    if (currentModel && currentModel.kind !== 'model3d' && displayMode === '2d' && !view.ready && !renderAbort) {
      renderModel({fit: true});
    }
  }

  function fit(animate) {
    if (!currentModel) return;
    frameScope(isPcb() ? 'board' : 'all', animate);
  }

  function fitAll() {
    if (!isPcb() || !currentModel || displayMode === '3d') return;
    frameScope('all', true);
  }

  function refitCurrent(animate) {
    if (!currentModel) return;
    if (view.fitted && view.fitScope) frameScope(view.fitScope, animate);
    else if (view.needsFit) fit(animate);
    else {
      clampView();
      scheduleTransform();
    }
  }

  function frameScope(scope, animate) {
    if (!currentModel) return;
    if (!view.ready) {
      view.needsFit = true;
      return;
    }
    const targetScope = scope === 'board' && !isPcb() ? 'all' : scope;
    const bounds = boundsForScope(targetScope);
    if (!bounds) {
      view.needsFit = true;
      updateScopeControls();
      return;
    }
    if (!frameBounds(bounds, animate, targetScope, true)) {
      view.needsFit = true;
      updateScopeControls();
      return;
    }
    updateScopeControls();
  }

  function boundsForScope(scope) {
    if (!currentModel) return null;
    const fitBounds = window.PowerTestCad && window.PowerTestCad.fitBounds;
    if (typeof fitBounds === 'function') {
      try {
        const value = normalizeBounds(fitBounds(currentModel, {fit: scope}));
        if (value) return value;
      } catch (error) {
        if (typeof console !== 'undefined' && console.warn) console.warn('CAD fitBounds failed', error);
      }
    }
    const candidates = scope === 'all'
      ? [currentModel.contentViewBounds, currentModel.contentBounds, currentModel.bounds]
      : [currentModel.boardViewBounds, currentModel.contentViewBounds, currentModel.contentBounds, currentModel.bounds];
    for (let i = 0; i < candidates.length; i += 1) {
      const value = normalizeBounds(candidates[i]);
      if (value) return value;
    }
    return null;
  }

  function frameBounds(bounds, animate, scope, persist) {
    flush2DTransform();
    const stage = elements['cad-stage'];
    const stageWidth = stage.clientWidth;
    const stageHeight = stage.clientHeight;
    const box = view.box;
    const base = view.base;
    if (!stageWidth || !stageHeight || !box || !(base > 0)) return false;
    const target = normalizeBounds(bounds);
    if (!target) return false;
    const defaultBox = view.defaultBox && view.defaultBox.width > 0 && view.defaultBox.height > 0
      ? view.defaultBox
      : box;
    const sx = box.width / defaultBox.width;
    const sy = box.height / defaultBox.height;
    const x = (target.x - defaultBox.x) * sx * base;
    const y = (target.y - defaultBox.y) * sy * base;
    const matrix = orientation2D();
    const start = orientedPoint({x: x, y: y}, matrix);
    const end = orientedPoint({x: x + target.width * sx * base, y: y + target.height * sy * base}, matrix);
    const targetX = Math.min(start.x, end.x), targetY = Math.min(start.y, end.y);
    const targetWidth = Math.abs(end.x - start.x), targetHeight = Math.abs(end.y - start.y);
    if (!(targetWidth > 0) || !(targetHeight > 0)) return false;
    const short = Math.min(stageWidth, stageHeight);
    const padding = scope === 'board'
      ? Math.min(32, Math.max(14, short * 0.07))
      : scope === 'all'
        ? Math.min(22, Math.max(10, short * 0.035))
        : Math.min(28, Math.max(10, short * 0.05));
    const scale = clamp(Math.min(
      (stageWidth - padding * 2) / targetWidth,
      (stageHeight - padding * 2) / targetHeight
    ), MIN_SCALE, MAX_SCALE);
    view.scale = scale;
    view.x = (stageWidth - targetWidth * scale) / 2 - targetX * scale;
    view.y = (stageHeight - targetHeight * scale) / 2 - targetY * scale;
    view.fitted = !!persist;
    view.fitScope = persist ? scope : null;
    view.needsFit = false;
    applyTransform(!!animate);
    return true;
  }

  function clampView() {
    const stage = elements['cad-stage'];
    const width = stage.clientWidth;
    const height = stage.clientHeight;
    if (!width || !height) return;
    const sideways = view.turns % 2 !== 0;
    const contentWidth = (sideways ? view.height : view.width) * view.scale;
    const contentHeight = (sideways ? view.width : view.height) * view.scale;
    const keepX = Math.min(contentWidth, Math.min(96, Math.max(40, width * 0.12)));
    const keepY = Math.min(contentHeight, Math.min(96, Math.max(40, height * 0.12)));
    view.x = Math.min(width - keepX, Math.max(keepX - contentWidth, view.x));
    view.y = Math.min(height - keepY, Math.max(keepY - contentHeight, view.y));
  }

  function scheduleTransform() {
    if (!is2DVisible() || transformFrame) return;
    transformFrame = requestAnimationFrame(function () {
      transformFrame = 0;
      writeTransform();
    });
  }

  function writeTransform() {
    if (!is2DVisible()) return;
    let transform = 'translate(' + view.x + 'px, ' + view.y + 'px) scale(' + view.scale + ')';
    if (view.turns || view.flipped) {
      const matrix = orientation2D();
      transform += ' matrix(' + [matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f].join(', ') + ')';
    }
    elements['cad-svg'].style.transform = transform;
  }

  function cancelTransformAnimation() {
    if (transformAnimating) {
      clearTimeout(transformAnimating);
      transformAnimating = 0;
    }
    if (elements) elements['cad-svg'].classList.remove('cad-animating');
  }

  function applyTransform(animate) {
    if (!is2DVisible()) return;
    if (transformFrame) {
      cancelAnimationFrame(transformFrame);
      transformFrame = 0;
    }
    if (animate && !prefersReducedMotion()) {
      elements['cad-svg'].classList.add('cad-animating');
      writeTransform();
      if (transformAnimating) clearTimeout(transformAnimating);
      transformAnimating = setTimeout(function () {
        transformAnimating = 0;
        if (elements) elements['cad-svg'].classList.remove('cad-animating');
      }, 240);
    } else {
      cancelTransformAnimation();
      writeTransform();
    }
  }

  function prefersReducedMotion() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function isPcb() {
    if (!currentModel) return false;
    if (currentModel.kind === 'sch') return false;
    if (currentModel.kind === 'pcb') return true;
    return !!(currentDoc && currentDoc.kind === 'pcb');
  }

  function isStandaloneModel() {
    return currentDoc ? currentDoc.kind === 'model3d' : !!(currentModel && currentModel.kind === 'model3d');
  }

  function supportsLayers() {
    return !!(currentModel && !/^(sch|model3d)$/.test(currentModel.kind) && currentLayers.length);
  }

  function updateExportUI() {
    if (!elements) return;
    const busy = exporting || /^(converting|transferring|preparing|choosing|saving)$/.test(exportTask.state);
    const button = elements['cad-export-dxf'];
    button.disabled = busy;
    button.textContent = exportTask.state === 'converting' ? '转换中…' :
      exportTask.state === 'transferring' ? '准备 ' + Math.round(exportTask.progress) + '%' : '转为 DXF';
    const label = elements['cad-export-status'];
    const messages = {
      converting: '正在转换为 DXF…', transferring: '正在准备保存…', preparing: '正在准备保存…', choosing: '请选择保存位置',
      saving: '正在保存 DXF…', completed: 'DXF 已保存', cancelled: '', failed: exportTask.error || 'DXF 保存失败'
    };
    label.textContent = messages[exportTask.state] || '';
    label.hidden = !label.textContent;
    label.classList.toggle('cad-export-failed', exportTask.state === 'failed');
  }

  async function exportDxf() {
    if (!currentModel || currentModel.kind !== 'dwg' || exporting || /^(converting|transferring|preparing|choosing|saving)$/.test(exportTask.state)) return;
    const model = currentModel;
    const sourceDocId = currentDoc && currentDoc.id;
    const filename = String(currentDoc && currentDoc.name || '图纸.dwg').replace(/\.[^.]+$/, '') + '.dxf';
    exporting = true;
    exportTask = {state: 'converting', filename: filename, progress: 0, error: ''};
    updateExportUI();
    let transferId = null;
    try {
      const core = window.PowerTestCad;
      if (!core || typeof core.exportDxf !== 'function') throw new Error('DXF 转换模块未加载');
      if (typeof api.request !== 'function') throw new Error('请更新 App 后使用 DXF 另存');
      const output = await core.exportDxf(model);
      const bytes = output instanceof Uint8Array ? output : new Uint8Array(output);
      if (!bytes.byteLength) throw new Error('转换结果为空');
      if (bytes.byteLength > 128 * 1024 * 1024) throw new Error('转换结果超过 128 MB，无法另存');
      const begin = await api.request('cad.exportDxf.begin', {filename: filename, bytes: bytes.byteLength});
      transferId = begin && begin.transfer_id;
      if (!transferId) throw new Error('无法准备 DXF 保存');
      exportTask.state = 'transferring';
      exportTask.progress = 0;
      updateExportUI();
      const blockSize = 48 * 1024;
      for (let start = 0; start < bytes.length; start += blockSize) {
        const chunk = bytes.subarray(start, Math.min(bytes.length, start + blockSize));
        const reply = await api.request('cad.exportDxf.chunk', {transfer_id: transferId,
          base64: btoa(String.fromCharCode.apply(null, chunk))});
        const received = start + chunk.length;
        if (!reply || reply.received_bytes !== received) throw new Error('DXF 数据传输未完成');
        exportTask.progress = Math.round(received / bytes.length * 100);
        updateExportUI();
      }
      exportTask.state = 'preparing';
      exportTask.progress = 100;
      updateExportUI();
      const finish = await api.request('cad.exportDxf.finish', {transfer_id: transferId});
      transferId = null;
      // The browser can acknowledge a generated download for this exact source.
      // Native replies omit this field and still await the document-picker snapshot.
      if (finish && finish.generated === true && finish.document_id === sourceDocId) {
        exportTask = {state: currentDoc && currentDoc.id === sourceDocId ? 'completed' : 'idle',
          filename: filename, progress: 100, error: ''};
      }
      // The native document picker snapshot, not bridge acceptance, decides save success.
    } catch (error) {
      if (transferId && typeof api.request === 'function') {
        try { await api.request('cad.exportDxf.abort', {transfer_id: transferId}); } catch (_) { }
      }
      exportTask.state = 'failed';
      exportTask.error = error && error.message ? error.message : 'DXF 转换失败';
      updateExportUI();
    } finally {
      exporting = false;
      updateExportUI();
    }
  }

  function supports3D() {
    return isStandaloneModel() || !!(isPcb() && currentModel && (currentModel.boardBounds || currentModel.compatPreview));
  }

  function setDisplayMode(next) {
    const target = isStandaloneModel() || next === '3d' && supports3D() ? '3d' : '2d';
    const changed = target !== displayMode;
    if (changed) {
      flush2DTransform();
    }
    if (target !== '3d') { abort3DCreation(); schedule3DRelease(); }
    else cancel3DRelease();
    if (target === '3d' && searchOpen) closeSearch();
    displayMode = target;
    updateModeControls();
    syncModeViews();
    if (target === '3d') {
      if (changed) hideDetails();
      if (!viewer3D) start3D();
      else {
        try {
          if (typeof viewer3D.setLayerFocus === 'function') viewer3D.setLayerFocus(focusLayer);
        } catch (error) {
          warn3D(error);
        }
        requestAnimationFrame(resize3D);
      }
    } else {
      schedule3DPreload();
      ensure2DRender();
      requestAnimationFrame(function () {
        if (!is2DVisible()) return;
        if (view.needsFit) fit(false);
        else if (view.fitted) refitCurrent(false);
        else {
          clampView();
          scheduleTransform();
        }
      });
    }
  }

  function syncModeViews() {
    if (!elements) return;
    if (displayMode === '3d' && !supports3D()) displayMode = '2d';
    refreshEditor();
    const active = pageEntered && !!currentDoc && !libraryVisible;
    elements['cad-stage'].hidden = !active || displayMode === '3d';
    elements['cad-3d-stage'].hidden = !active || displayMode !== '3d';
    updateModeControls();
  }

  function is2DVisible() {
    return !!(elements && pageEntered && !libraryVisible && currentDoc && currentModel &&
      displayMode === '2d' && !elements['cad-stage'].hidden);
  }

  function updateModeControls() {
    if (!elements) return;
    const standalone = isStandaloneModel();
    const available = supports3D() && !standalone;
    document.querySelectorAll('[data-cad-mode-switch]').forEach(function (group) {
      group.hidden = !available;
    });
    document.querySelectorAll('[data-cad-action="mode-2d"]').forEach(function (button) {
      const active = displayMode === '2d';
      button.classList.toggle('selected', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    document.querySelectorAll('[data-cad-action="mode-3d"]').forEach(function (button) {
      const active = displayMode === '3d';
      button.classList.toggle('selected', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    if (elements['cad-3d-fallback']) {
      elements['cad-3d-fallback'].dataset.cadAction = standalone ? 'library' : 'mode-2d';
      elements['cad-3d-fallback'].textContent = standalone ? '返回列表' : '切换到 2D';
    }
    elements['cad-3d-stage'].setAttribute('aria-label', standalone ?
      '三维模型，可单指旋转，双指缩放和平移' : '3D 图纸视图');
    update3DComponentControls();
    updateScopeControls();
  }

  function updateScopeControls() {
    if (!elements || !elements['cad-view-all']) return;
    const pcb = isPcb();
    const available = pcb && displayMode === '2d' && view.ready;
    elements['cad-view-all'].hidden = !available;
    if (elements['cad-pcb-orientation']) {
      elements['cad-pcb-orientation'].hidden = !available;
      elements['cad-pcb-flip'].setAttribute('aria-pressed', String(view.flipped));
      elements['cad-pcb-reset-orientation'].disabled = !view.flipped && view.turns === 0;
    }
    if (elements['cad-fit']) {
      const label = pcb ? '适合板框' : '适合页面';
      elements['cad-fit'].setAttribute('aria-label', label);
      elements['cad-fit'].setAttribute('title', label);
    }
  }

  function requestFullscreen(enabled) {
    api.send('cad.fullscreen', {enabled: !!enabled});
  }

  function toggleFullscreen() {
    if (!currentModel || libraryVisible) return;
    fullscreenSuppressed = false;
    requestFullscreen(!state.fullscreen);
  }

  function applyFullscreen() {
    if (!elements) return;
    const external = isExternalDocument(currentDoc);
    const active = !!(pageEntered && state.fullscreen && !fullscreenSuppressed &&
      !libraryVisible && currentDoc && (currentModel || external && documentUI().isActive()));
    const app = document.getElementById('app');
    if (app) app.classList.toggle('cad-fullscreen', active);
    if (documentUI()) documentUI().setFullscreen(active && external);
    const actions = elements['cad-fullscreen-actions'];
    const enterButton = elements['cad-fullscreen-toggle'];
    const exitButton = elements['cad-fullscreen-exit'];
    const cadFullscreen = active && !external;
    const restoreFocus = document.activeElement === (cadFullscreen ? enterButton : exitButton);
    const exportButton = elements['cad-export-dxf'];
    if (cadFullscreen && exportButton.parentElement !== actions) actions.insertBefore(exportButton, exitButton);
    else if (!cadFullscreen && exportButton.parentElement === actions) enterButton.parentElement.prepend(exportButton);
    actions.hidden = !cadFullscreen;
    enterButton.setAttribute('aria-pressed', cadFullscreen ? 'true' : 'false');
    if (restoreFocus && !libraryVisible) (cadFullscreen ? exitButton : enterButton).focus({preventScroll: true});
  }

  function start3D(force) {
    if (!elements || !currentModel || !supports3D()) return;
    if (viewer3D && !force) {
      resize3D();
      return;
    }
    if (viewer3DCreating && !force) return;
    const model = currentModel;
    dispose3D();
    elements['cad-3d-error'].hidden = true;
    elements['cad-3d-error-copy'].textContent = '';
    elements['cad-3d-warning'].hidden = true;
    elements['cad-3d-warning'].textContent = '';
    const engine = window.PowerTestCad3D;
    if (!engine || typeof engine.create !== 'function') {
      show3DError('3D 组件未就绪，请更新应用后重试。');
      return;
    }
    const revision = ++viewer3DRevision;
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    viewer3DAbort = controller;
    viewer3DCreating = true;
    loading3DMessage = '正在构建 3D…';
    sync3DLoading();
    let pending = null;
    try {
      pending = engine.create(elements['cad-3d-viewport'], {
        model: model,
        cacheKey: threeCacheKey(currentDoc),
        signal: controller ? controller.signal : undefined,
        onViewportReady: function (viewer) {
          if (revision !== viewer3DRevision) return;
          viewer3DPreview = viewer;
          apply3DComponentVisibility(viewer);
          sync3DLoading();
        },
        onProgress: function (value) {
          if (revision === viewer3DRevision) render3DProgress(value);
        },
        onWarning: function (value) {
          if (revision === viewer3DRevision) render3DWarning(value);
        },
        onError: function (value) {
          if (revision !== viewer3DRevision) return;
          if (viewer3D) warn3D(value);
          else show3DError(messageFrom3D(value));
        }
      });
      // create joins the shared board promise synchronously before releasing this owner.
      cancel3DPreload();
    } catch (error) {
      viewer3DCreating = false;
      show3DError(messageFrom3D(error));
      return;
    }
    Promise.resolve(pending).then(function (viewer) {
      if (revision !== viewer3DRevision || !viewer) {
        if (viewer && typeof viewer.dispose === 'function') {
          try { viewer.dispose(); } catch (_) { }
        }
        return;
      }
      viewer3DCreating = false;
      if (viewer3DAbort === controller) viewer3DAbort = null;
      if (viewer3DPreview !== viewer) apply3DComponentVisibility(viewer);
      viewer3DPreview = null;
      viewer3D = viewer;
      if (currentDoc && isStandaloneModel()) window.dispatchEvent(new CustomEvent('drawing-rendered',{detail:currentDoc.id}));
      viewer.setMacAppearance?.(document.documentElement.classList.contains('dark-theme'));
      if (!pageEntered || libraryVisible || displayMode !== '3d' || document.hidden) schedule3DRelease();
      try {
        if (typeof viewer.setLayerFocus === 'function') viewer.setLayerFocus(focusLayer);
        if (typeof viewer.fitIfUntouched === 'function') viewer.fitIfUntouched();
        else if (typeof viewer.fit === 'function') viewer.fit();
        if (typeof viewer.resize === 'function') viewer.resize();
      } catch (error) {
        warn3D(error);
      }
      hide3DLoading();
      elements['cad-3d-error'].hidden = true;
    }).catch(function (error) {
      if (controller && controller.signal.aborted) return;
      if (revision !== viewer3DRevision) return;
      viewer3DCreating = false;
      if (viewer3DAbort === controller) viewer3DAbort = null;
      viewer3DPreview = null;
      show3DError(messageFrom3D(error));
    });
  }

  function abort3DCreation() {
    viewer3DPreview = null;
    if (viewer3DAbort) {
      try { viewer3DAbort.abort(); } catch (_) { }
      viewer3DAbort = null;
    }
    if (viewer3DCreating) viewer3DCreating = false;
    ++viewer3DRevision;
    hide3DLoading();
  }

  function dispose3D() {
    cancel3DRelease();
    abort3DCreation();
    if (viewer3D) {
      try { viewer3D.dispose(); } catch (_) { }
      viewer3D = null;
    }
    if (!elements) return;
    elements['cad-3d-viewport'].replaceChildren();
    elements['cad-3d-loading'].hidden = true;
    elements['cad-3d-error'].hidden = true;
    elements['cad-3d-warning'].hidden = true;
    elements['cad-3d-warning'].textContent = '';
  }

  function threeCacheKey(doc) {
    const engine = window.PowerTestCad3D;
    return doc ? (doc.kind === 'model3d' ? 'model3d:' + doc.format + ':' : 'pcb:') +
      (engine && engine.cacheRevision || 'unknown') + ':' + doc.id + ':' + (doc.size == null ? '' : doc.size) : '';
  }

  function invalidate3DDocument(doc) {
    if (!doc) return;
    const engine = window.PowerTestCad3D;
    if (engine && typeof engine.invalidateCache === 'function') engine.invalidateCache(threeCacheKey(doc));
    if (currentDoc && currentDoc.id === doc.id) cancel3DPreload();
  }

  function cancel3DRelease() {
    if (viewer3DIdleTimer !== null) clearTimeout(viewer3DIdleTimer);
    viewer3DIdleTimer = null;
  }

  function schedule3DRelease() {
    if (!viewer3D || viewer3DIdleTimer !== null) return;
    viewer3DIdleTimer = setTimeout(function () {
      viewer3DIdleTimer = null;
      if (!pageEntered || libraryVisible || displayMode !== '3d' || document.hidden) dispose3D();
    }, 30000);
  }

  function cancel3DPreload() {
    if (preload3DFrame) cancelAnimationFrame(preload3DFrame);
    if (preload3DIdle !== null && typeof window.cancelIdleCallback === 'function') window.cancelIdleCallback(preload3DIdle);
    if (preload3DTimer !== null) clearTimeout(preload3DTimer);
    preload3DFrame = 0; preload3DIdle = null; preload3DTimer = null; preload3DKey = null;
    if (preload3DAbort) preload3DAbort.abort();
    preload3DAbort = null;
  }

  function schedule3DPreload() {
    const engine = window.PowerTestCad3D;
    if (!engine || typeof engine.prepare !== 'function' || !pageEntered || libraryVisible || document.hidden ||
      displayMode !== '2d' || !currentModel || currentModel.kind !== 'pcb' || !supports3D() || !view.ready || !currentDoc) return;
    const model = currentModel, docId = currentDoc.id, key = threeCacheKey(currentDoc);
    if (key === preload3DKey) return;
    cancel3DPreload(); preload3DKey = key;
    function start() {
      preload3DIdle = null; preload3DTimer = null;
      if (currentModel !== model || !currentDoc || currentDoc.id !== docId || !pageEntered || libraryVisible || document.hidden || displayMode !== '2d') return;
      const controller = new AbortController(); preload3DAbort = controller;
      Promise.resolve(engine.prepare(model, {cacheKey: key, signal: controller.signal})).then(function (lease) {
        lease.release();
      }).catch(function (error) {
        if (!controller.signal.aborted && error && error.name !== 'AbortError') warn3D(error);
      }).finally(function () { if (preload3DAbort === controller) preload3DAbort = null; });
    }
    // A frame has to be presented before even scheduling background CPU geometry work.
    preload3DFrame = requestAnimationFrame(function () {
      preload3DFrame = requestAnimationFrame(function () {
        preload3DFrame = 0;
        if (typeof window.requestIdleCallback === 'function') preload3DIdle = window.requestIdleCallback(start, {timeout: 1800});
        else preload3DTimer = setTimeout(start, 180);
      });
    });
  }

  function resize3D() {
    const viewer = viewer3D || viewer3DPreview;
    if (!viewer) {
      if (displayMode === '3d' && currentModel && pageEntered && !viewer3DCreating) start3D();
      return;
    }
    try {
      if (typeof viewer.resize === 'function') viewer.resize();
    } catch (error) {
      warn3D(error);
    }
  }

  function set3DView(name) {
    const viewer = viewer3D || viewer3DPreview;
    if (!viewer || typeof viewer.setView !== 'function') return;
    try { viewer.setView(name); } catch (error) { warn3D(error); }
  }

  function fit3D() {
    const viewer = viewer3D || viewer3DPreview;
    if (!viewer || typeof viewer.fit !== 'function') return;
    try { viewer.fit(); } catch (error) { warn3D(error); }
  }

  function update3DComponentControls() {
    const button = elements && elements['cad-3d-component-models'];
    if (!button) return;
    const available = isPcb() && displayMode === '3d';
    button.hidden = !available;
    elements['cad-3d-tools'].classList.toggle('can-toggle-models', available);
    button.setAttribute('aria-pressed', String(componentModelsVisible));
    button.title = componentModelsVisible ? '隐藏 3D 元件模型' : '显示 3D 元件模型';
  }

  function apply3DComponentVisibility(viewer) {
    if (!isPcb() || !viewer || typeof viewer.setComponentModelsVisible !== 'function') return;
    try { viewer.setComponentModelsVisible(componentModelsVisible); } catch (error) { warn3D(error); }
  }

  function toggle3DComponentModels() {
    if (!pageEntered || libraryVisible || displayMode !== '3d' || !isPcb()) return;
    componentModelsVisible = !componentModelsVisible;
    apply3DComponentVisibility(viewer3D || viewer3DPreview);
    update3DComponentControls();
    sync3DLoading();
  }

  function render3DProgress(value) {
    if (!elements) return;
    if (value?.phase === 'ready') {
      hide3DLoading();
      return;
    }
    let percent = null;
    let message = '';
    if (typeof value === 'number') {
      percent = value <= 1 ? value * 100 : value;
    } else if (value && typeof value === 'object') {
      percent = finite(value.percent);
      if (percent == null) percent = finite(value.progress);
      if (percent != null && percent <= 1) percent = percent * 100;
      message = typeof value.message === 'string' ? value.message : '';
      if (value.phase === 'models' && value.total > 0) message = '正在加载元件模型 ' + value.done + '/' + value.total;
      else if (value.phase === 'cache') message = '正在保存 3D 缓存…';
    }
    if (percent == null && !message) return;
    percent = percent == null ? null : clamp(percent, 0, 100);
    if (percent != null && percent >= 100) {
      hide3DLoading();
      return;
    }
    loading3DMessage = message || ('正在加载 3D ' + (percent == null ? '' : Math.round(percent) + '%'));
    sync3DLoading();
  }

  function render3DWarning(value) {
    if (!elements) return;
    const text = Array.isArray(value)
      ? value.map(messageFrom3D).filter(Boolean).slice(0, 2).join(' · ')
      : messageFrom3D(value);
    if (!text) return;
    const note = elements['cad-3d-warning'];
    note.textContent = text;
    note.title = text;
    note.hidden = false;
  }

  function show3DError(copy) {
    if (!elements) return;
    hide3DLoading();
    elements['cad-3d-error-copy'].textContent = copy || '3D 视图未能加载。';
    elements['cad-3d-error'].hidden = false;
  }

  function hide3DLoading() {
    loading3DMessage = '';
    if (displayMode === '3d' && currentModel && currentModel.compatPreview && elements) {
      const note=elements['cad-3d-warning'];
      note.textContent=currentModel.compatPreview.label; note.title=note.textContent; note.hidden=false;
    }
    sync3DLoading();
  }

  function sync3DLoading() {
    if (!elements) return;
    const loading = elements['cad-3d-loading'];
    const hasBoardView = !!(viewer3D || viewer3DPreview);
    loading.hidden = !loading3DMessage || (hasBoardView && isPcb() && !componentModelsVisible);
    loading.classList.toggle('inline', hasBoardView && !loading.hidden);
    if (loading3DMessage) elements['cad-3d-loading-copy'].textContent = loading3DMessage;
  }

  function messageFrom3D(value) {
    if (!value) return '';
    if (typeof value === 'string') return value;
    if (typeof value === 'number') return String(value);
    if (typeof value.message === 'string') return value.message;
    if (typeof value.error === 'string') return value.error;
    return '';
  }

  function warn3D(error) {
    if (typeof console !== 'undefined' && console.warn) console.warn('CAD 3D', error);
  }

  function hideHint() {
    if (hintHidden || !elements) return;
    hintHidden = true;
    elements['cad-hint'].classList.add('hide');
    setTimeout(function () {
      if (elements && hintHidden) elements['cad-hint'].hidden = true;
    }, 280);
  }

  // Read-only QA diagnostics: current model execution/debug counters; no mutation hooks.
  async function getModelStats() {
    const model = currentModel;
    if (!model) return null;
    if (model.kind === 'model3d') return {execution: 'standalone-model-worker', debugStats: getViewerStats()};
    const coverage = model.coverage;
    const result = {
      execution: coverage && coverage.execution != null ? coverage.execution : null,
      debugStats: null
    };
    const core = window.PowerTestCad;
    if (core && typeof core.debugStats === 'function') {
      try {
        const value = await core.debugStats(model);
        if (currentModel !== model) return null;
        if (value != null) result.debugStats = JSON.parse(JSON.stringify(value));
      } catch (_) {
        if (currentModel !== model) return null;
        result.debugStats = null;
      }
    }
    if (currentModel !== model) return null;
    return result;
  }

  // Read-only QA diagnostics: returns the active 3D viewer's getStats() snapshot, or null.
  function getViewerStats() {
    if (!viewer3D || typeof viewer3D.getStats !== 'function') return null;
    try {
      const stats = viewer3D.getStats();
      if (!stats || typeof stats !== 'object') return null;
      try {
        return JSON.parse(JSON.stringify(stats));
      } catch (_) {
        return Object.assign({}, stats);
      }
    } catch (_) {
      return null;
    }
  }

  // Renderer identity only; no cache, timing sampler, or display FPS claim.
  function getPerformanceStats() {
    return {
      clock: 'performance.now', timeOrigin: performance.timeOrigin,
      documentId: currentDoc && currentDoc.id, kind: currentModel && currentModel.kind,
      mode: displayMode, focusedLayer: focusLayer, visibleLayerIds: Array.from(visibleLayers),
      execution: currentModel && currentModel.coverage && currentModel.coverage.execution || null,
      workerFallback: currentModel && currentModel.coverage && currentModel.coverage.workerFallback || null,
      exactSvgVisible: elements ? !isStandaloneModel() && elements['cad-svg'].style.visibility !== 'hidden' : false,
      dpr: window.devicePixelRatio || 1,
      renderer2D: null, rendering: isStandaloneModel() ? 'standalone-webgl' : 'direct-inline-svg'
    };
  }

  window.CadUI = {
    init: init,
    setState: setState,
    enter: enter,
    leave: leave,
    back: back,
    library: function () { showLibrary(true); },
    open: selectDocument,
    layers: openLayers,
    zoom: function (factor) {
      if (!is2DVisible()) return;
      const stage=elements['cad-stage'];
      zoomAt(view.scale * factor,stage.clientWidth/2,stage.clientHeight/2);
    },
    isEditing: function () { const value = editor && editor.getState(); return !!(value && (value.active && value.visible || value.promptOpen)); },
    getEditorState: function () { return editor ? editor.getState() : null; },
    thumbnailSource: function() {return isStandaloneModel() && viewer3D?.macCanvas?.();},
    appearance: function(dark) { viewer3D?.setMacAppearance?.(dark); },
    getViewerStats: getViewerStats,
    getModelStats: getModelStats,
    getPerformanceStats: getPerformanceStats
  };
})();
