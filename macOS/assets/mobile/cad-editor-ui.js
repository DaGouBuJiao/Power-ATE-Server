(function (global) {
  'use strict';

  // The host owns the real Altium edit session and file writer. This UI never
  // changes SVG geometry or declares a file saved on its own.
  // getDocument(): {id,name,kind,revision,editable,dirty,canUndo,canRedo,records}
  // records: [{id,label,type,fields:[{key,label,value,maxLength,multiline,readOnly}]}]
  // Mutation/save hooks receive documentId + baseRevision and may return the
  // same identity in their reply. Call refresh() after host-side state changes.
  // handleCanvasTap() is called only after the host's pan/pinch recognizer.
  let nextId = 0;
  let singleton = null;

  const iconPaths = {
    edit: 'M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L9 17l-4 1 1-4Z',
    undo: 'M9 5 4 10l5 5M4 10h10a6 6 0 0 1 0 12',
    redo: 'm15 5 5 5-5 5M20 10H10a6 6 0 0 0 0 12',
    chevron: 'm6 9 6 6 6-6',
    close: 'm6 6 12 12M6 18 18 6',
    check: 'm5 12 4 4L19 6',
  };

  function create(options) {
    options = options || {};
    const doc = options.document || global.document;
    const target = options.target || doc;
    const mount = options.mount;
    if (!doc || !mount || typeof mount.appendChild !== 'function') {
      throw new Error('图纸编辑器需要挂载容器');
    }
    const uid = 'cad-editor-' + (++nextId);
    let disposed = false;
    let active = false;
    let visible = true;
    let mode = 'select';
    let documentId = null;
    let selectionId = null;
    let externalSelection = undefined;
    let fieldRecordId = null;
    let fieldRevision = null;
    let originals = new Map();
    let drafts = new Map();
    let fieldNodes = new Map();
    let error = '';
    let mutation = null;
    let saving = null;
    let epoch = 0;
    let hitSequence = 0;
    let pickerOpen = true;
    let query = '';
    let leavePrompt = null;
    let previousFocus = null;
    let renderedRecords = '';
    const listeners = [];

    function el(tag, className, text) {
      const node = doc.createElement(tag);
      if (className) node.className = className;
      if (text != null) node.textContent = text;
      return node;
    }
    function listen(node, type, handler) {
      node.addEventListener(type, handler);
      listeners.push(function () { node.removeEventListener(type, handler); });
    }
    function icon(name) {
      const node = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
      node.setAttribute('viewBox', '0 0 24 24');
      node.setAttribute('aria-hidden', 'true');
      const path = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', iconPaths[name]);
      node.appendChild(path);
      return node;
    }
    function button(label, className, iconName) {
      const node = el('button', 'cad-editor-button ' + (className || ''));
      node.type = 'button';
      node.setAttribute('aria-label', label);
      node.title = label;
      if (iconName) node.appendChild(icon(iconName));
      return node;
    }
    function readDocument() {
      return typeof options.getDocument === 'function' ? options.getDocument() : null;
    }
    function sameDocument(context) {
      const value = readDocument();
      return !disposed && context.epoch === epoch && value && String(value.id) === context.documentId;
    }
    function contextFor(value) {
      return {documentId: String(value.id), baseRevision: value.revision, epoch: epoch};
    }
    function payloadFor(context) {
      return {documentId: context.documentId, baseRevision: context.baseRevision};
    }
    function checkReply(reply, context) {
      if (reply && reply.ok === false) throw new Error(reply.error || reply.message || '操作未完成');
      if (reply && reply.documentId != null && String(reply.documentId) !== context.documentId) {
        throw new Error('操作结果不属于当前图纸');
      }
      if (reply && reply.baseRevision != null && reply.baseRevision !== context.baseRevision) {
        throw new Error('图纸版本已更新，请重试');
      }
    }
    function records(value) { return value && Array.isArray(value.records) ? value.records : []; }
    function selectedRecord(value) {
      return records(value).find(function (record) { return String(record.id) === selectionId; }) || null;
    }
    function editableFields(record) {
      return record && Array.isArray(record.fields) ? record.fields.filter(function (field) {
        return field && typeof field.key === 'string' && field.key;
      }) : [];
    }
    function hasDrafts() {
      let changed = false;
      drafts.forEach(function (value, key) { if (value !== originals.get(key)) changed = true; });
      return changed;
    }
    function notifyDrafts() {
      if (typeof options.onDraftChange === 'function') options.onDraftChange(hasDrafts());
    }
    function setError(message) {
      error = message || '';
      feedback.textContent = error;
      feedback.hidden = !error;
    }

    const root = el('div', 'cad-editor');
    const toolbar = el('div', 'cad-editor-toolbar');
    toolbar.setAttribute('role', 'toolbar');
    toolbar.setAttribute('aria-label', '图纸编辑');
    const toggle = button('编辑属性', 'cad-editor-toggle', 'edit');
    const toggleText = el('span', '', '编辑');
    toggle.appendChild(toggleText);
    const history = el('div', 'cad-editor-history');
    const undoButton = button('撤销', 'cad-editor-icon', 'undo');
    const redoButton = button('重做', 'cad-editor-icon', 'redo');
    history.append(undoButton, redoButton);
    const saveButton = button('保存副本', 'cad-editor-save');
    saveButton.textContent = '保存副本';
    toolbar.append(toggle, history, saveButton);
    (options.toolbarMount || root).appendChild(toolbar);

    const panel = el('section', 'cad-editor-panel');
    panel.setAttribute('aria-label', '对象属性');
    const panelHeader = el('div', 'cad-editor-panel-header');
    panelHeader.appendChild(el('strong', '', '属性'));
    const modes = el('div', 'cad-editor-modes');
    modes.setAttribute('role', 'group');
    modes.setAttribute('aria-label', '画布操作');
    const selectMode = button('选择对象', '', null);
    selectMode.textContent = '选择';
    const panMode = button('平移图纸', '', null);
    panMode.textContent = '平移';
    modes.append(selectMode, panMode);
    panelHeader.appendChild(modes);
    const pickerButton = button('选择对象', 'cad-editor-picker-toggle', 'chevron');
    const pickerLabel = el('span', '', '选择对象');
    pickerButton.insertBefore(pickerLabel, pickerButton.firstChild);
    const picker = el('div', 'cad-editor-picker');
    const search = el('input', 'cad-editor-search');
    search.type = 'search';
    search.placeholder = '搜索位号或名称';
    search.setAttribute('aria-label', '搜索可编辑对象');
    search.autocomplete = 'off';
    const list = el('div', 'cad-editor-records');
    list.setAttribute('role', 'listbox');
    list.setAttribute('aria-label', '图纸对象');
    picker.append(search, list);
    const form = el('form', 'cad-editor-form');
    const fields = el('div', 'cad-editor-fields');
    const empty = el('p', 'cad-editor-empty', '选择对象后编辑属性');
    const applyButton = button('应用更改', 'cad-editor-apply', 'check');
    applyButton.type = 'submit';
    applyButton.appendChild(el('span', '', '应用更改'));
    const feedback = el('p', 'cad-editor-error');
    feedback.setAttribute('role', 'alert');
    feedback.hidden = true;
    form.append(fields, empty, applyButton);
    panel.append(panelHeader, pickerButton, picker, form, feedback);
    root.appendChild(panel);
    mount.appendChild(root);
    listen(toggle, 'click', function () { if (active) close(); else open(); });
    listen(undoButton, 'click', function () { undo(); });
    listen(redoButton, 'click', function () { redo(); });
    listen(saveButton, 'click', function () { save(); });
    listen(selectMode, 'click', function () { setMode('select'); });
    listen(panMode, 'click', function () { setMode('pan'); });
    listen(pickerButton, 'click', function () {
      pickerOpen = !pickerOpen;
      renderPanel();
      if (pickerOpen) search.focus();
    });
    listen(search, 'input', function () { query = search.value; renderRecords(readDocument()); });
    listen(list, 'click', function (event) {
      const row = event.target.closest && event.target.closest('[data-cad-editor-record]');
      if (row && list.contains(row)) selectRecord(row.dataset.cadEditorRecord, true);
    });
    listen(form, 'submit', function (event) { event.preventDefault(); apply(); });
    listen(target, 'keydown', onKeyDown);

    function renderToolbar(value) {
      value = value || readDocument();
      const supported = value && value.editable !== false && typeof options.onApply === 'function';
      toolbar.hidden = !visible || !supported;
      toggleText.textContent = active ? '完成' : '编辑';
      toggle.setAttribute('aria-label', active ? '结束编辑' : '编辑属性');
      toggle.setAttribute('aria-pressed', String(active));
      toggle.disabled = !!mutation;
      history.hidden = !active;
      saveButton.hidden = !active;
      undoButton.disabled = !!mutation || !(hasDrafts() || value && value.canUndo);
      redoButton.disabled = !!mutation || hasDrafts() || !(value && value.canRedo);
      saveButton.disabled = !!saving || !!mutation || typeof options.onSave !== 'function';
      saveButton.textContent = saving ? '保存中…' : '保存副本';
      saveButton.setAttribute('aria-busy', String(!!saving));
      applyButton.hidden = !hasDrafts();
      applyButton.disabled = !!mutation;
      fieldNodes.forEach(function (node) { node.disabled = !!mutation; });
      search.disabled = !!mutation;
      root.hidden = !visible;
    }
    function renderPanel() {
      panel.hidden = !visible || !active;
      picker.hidden = !pickerOpen;
      pickerButton.setAttribute('aria-expanded', String(pickerOpen));
      selectMode.setAttribute('aria-pressed', String(mode === 'select'));
      panMode.setAttribute('aria-pressed', String(mode === 'pan'));
      panel.setAttribute('aria-busy', String(!!mutation));
      root.classList.toggle('cad-editor-is-open', active);
      mount.classList.toggle('cad-editor-active', active && visible);
    }
    function renderRecords(value) {
      const needle = query.trim().toLocaleLowerCase();
      const items = records(value).filter(function (record) {
        return !needle || [record.label, record.id, record.type].join(' ').toLocaleLowerCase().includes(needle);
      });
      list.replaceChildren();
      items.forEach(function (record) {
        const row = button(record.label || String(record.id), 'cad-editor-record');
        row.dataset.cadEditorRecord = String(record.id);
        row.setAttribute('role', 'option');
        row.setAttribute('aria-selected', String(String(record.id) === selectionId));
        row.appendChild(el('span', 'cad-editor-record-label', record.label || String(record.id)));
        if (record.type) row.appendChild(el('span', 'cad-editor-record-type', record.type));
        row.disabled = !!mutation;
        list.appendChild(row);
      });
      if (!items.length) list.appendChild(el('p', 'cad-editor-empty', needle ? '没有匹配对象' : '没有可编辑对象'));
      renderedRecords = JSON.stringify([selectionId, records(value).map(function (record) { return [record.id, record.label, record.type]; })]);
    }
    function renderFields(value, force) {
      const record = selectedRecord(value);
      pickerLabel.textContent = record ? (record.label || String(record.id)) : '选择对象';
      if (!force && fieldRecordId === selectionId && fieldRevision === (value && value.revision)) return;
      if (!force && hasDrafts()) return;
      fieldRecordId = selectionId;
      fieldRevision = value && value.revision;
      fields.replaceChildren();
      fieldNodes = new Map();
      originals = new Map();
      drafts = new Map();
      const descriptors = editableFields(record);
      descriptors.forEach(function (field, index) {
        const label = el('label', 'cad-editor-field');
        const input = el(field.multiline ? 'textarea' : 'input', 'cad-editor-input');
        if (!field.multiline) input.type = 'text';
        else input.rows = 3;
        input.id = uid + '-field-' + index;
        label.setAttribute('for', input.id);
        label.appendChild(el('span', '', field.label || field.key));
        input.value = field.value == null ? '' : String(field.value);
        input.readOnly = !!(field.readOnly || field.readonly);
        input.autocomplete = 'off';
        input.spellcheck = false;
        if (Number.isInteger(field.maxLength) && field.maxLength > 0) input.maxLength = field.maxLength;
        originals.set(field.key, input.value);
        drafts.set(field.key, input.value);
        fieldNodes.set(field.key, input);
        input.addEventListener('input', function () {
          drafts.set(field.key, input.value);
          setError('');
          renderToolbar();
          notifyDrafts();
        });
        label.appendChild(input);
        fields.appendChild(label);
      });
      empty.hidden = descriptors.length > 0;
      empty.textContent = record ? '此对象暂无可编辑属性' : '选择对象后编辑属性';
      notifyDrafts();
    }
    function refresh() {
      if (disposed) return;
      const value = readDocument();
      const next = value && value.id != null ? String(value.id) : null;
      if (next !== documentId) {
        if (active && typeof options.onModeChange === 'function') options.onModeChange('view');
        epoch++;
        hitSequence++;
        if (leavePrompt) finishPrompt('cancel');
        documentId = next;
        active = false;
        selectionId = null;
        externalSelection = undefined;
        fieldRecordId = null;
        fieldRevision = null;
        drafts = new Map();
        originals = new Map();
        mutation = null;
        saving = null;
        pickerOpen = true;
        query = '';
        search.value = '';
        setError('');
      }
      if (typeof options.getSelection === 'function') {
        const external = options.getSelection();
        const normalized = external == null ? null : String(external.id == null ? external : external.id);
        if (normalized !== externalSelection) {
          externalSelection = normalized;
          if (!hasDrafts()) selectionId = normalized;
        }
      }
      if (selectionId != null && !selectedRecord(value)) selectionId = null;
      const signature = JSON.stringify([selectionId, records(value).map(function (record) { return [record.id, record.label, record.type]; })]);
      if (signature !== renderedRecords) renderRecords(value);
      renderFields(value, false);
      renderToolbar(value);
      renderPanel();
    }
    function open() {
      refresh();
      const value = readDocument();
      if (disposed || !value || value.editable === false || typeof options.onApply !== 'function') return false;
      active = true;
      setMode('select');
      renderRecords(value);
      renderPanel();
      renderToolbar(value);
      return true;
    }
    function close() {
      if (disposed || mutation) return false;
      active = false;
      hitSequence++;
      renderPanel();
      renderToolbar();
      if (typeof options.onModeChange === 'function') options.onModeChange('view');
      if (typeof options.onClose === 'function') options.onClose(getState());
      return true;
    }
    function setMode(next) {
      if (next !== 'select' && next !== 'pan') return;
      mode = next;
      hitSequence++;
      renderPanel();
      if (active && typeof options.onModeChange === 'function') options.onModeChange(mode);
    }
    async function runMutation(hook, payload, context) {
      if (mutation || typeof hook !== 'function') return false;
      const token = {};
      mutation = token;
      setError('');
      renderToolbar();
      renderPanel();
      try {
        const reply = await hook(payload);
        if (!sameDocument(context)) return false;
        checkReply(reply, context);
        return true;
      } catch (failure) {
        if (sameDocument(context)) setError(failure && failure.message || '操作未完成，请重试');
        return false;
      } finally {
        if (mutation === token) {
          mutation = null;
          renderToolbar();
          renderPanel();
        }
      }
    }
    async function apply() {
      const value = readDocument();
      if (disposed || !value || mutation) return false;
      if (!hasDrafts()) return true;
      const record = selectedRecord(value);
      if (!record || fieldRecordId !== String(record.id)) return false;
      if (fieldRevision !== value.revision) {
        setError('图纸已更新，请撤销当前输入后重试');
        return false;
      }
      const changes = [];
      for (const field of editableFields(record)) {
        if (field.readOnly || field.readonly) continue;
        const next = drafts.get(field.key);
        if (next === originals.get(field.key)) continue;
        if (next.includes('\0') || (field.maxLength > 0 && next.length > field.maxLength)) {
          setError((field.label || field.key) + '的内容超出可保存范围');
          fieldNodes.get(field.key).focus();
          return false;
        }
        changes.push({key: field.key, value: next});
      }
      if (!changes.length) return true;
      const context = contextFor(value);
      const payload = Object.assign(payloadFor(context), {recordId: String(record.id), changes: changes});
      const success = await runMutation(options.onApply, payload, context);
      if (success && sameDocument(context)) {
        renderFields(readDocument(), true);
        renderRecords(readDocument());
        refresh();
      }
      return success;
    }
    function resetDrafts() {
      drafts.forEach(function (_value, key) {
        drafts.set(key, originals.get(key));
        const input = fieldNodes.get(key);
        if (input) input.value = originals.get(key);
      });
      setError('');
      refresh();
      notifyDrafts();
    }
    async function historyAction(kind) {
      const value = readDocument();
      if (disposed || !active || mutation || !value) return false;
      if (hasDrafts()) {
        if (kind === 'undo') { resetDrafts(); return true; }
        return false;
      }
      if (!(kind === 'undo' ? value.canUndo : value.canRedo)) return false;
      const context = contextFor(value);
      const success = await runMutation(kind === 'undo' ? options.onUndo : options.onRedo, payloadFor(context), context);
      if (success && sameDocument(context)) refresh();
      return success;
    }
    function undo() { return historyAction('undo'); }
    function redo() { return historyAction('redo'); }
    async function save() {
      const initial = readDocument();
      if (disposed || !initial || mutation || saving || typeof options.onSave !== 'function') return false;
      const initialContext = contextFor(initial);
      if (hasDrafts() && !(await apply())) return false;
      if (!sameDocument(initialContext)) return false;
      const context = contextFor(readDocument());
      const token = {};
      saving = token;
      setError('');
      renderToolbar();
      try {
        const reply = await options.onSave(payloadFor(context));
        if (!sameDocument(context)) return false;
        checkReply(reply, context);
        if (reply && (reply.cancelled || reply.canceled)) return false;
        // Host state is authoritative: saving an older revision never clears a
        // newer edit. In particular, do not copy a save reply into getDocument.
        refresh();
        return true;
      } catch (failure) {
        if (sameDocument(context)) setError(failure && failure.message || '副本未保存，请重试');
        return false;
      } finally {
        if (saving === token) { saving = null; renderToolbar(); }
      }
    }
    async function selectRecord(id, notify) {
      if (disposed || !active || mutation) return false;
      const value = readDocument();
      if (!value) return false;
      const context = contextFor(value);
      id = id == null ? null : String(id);
      if (id != null && !records(value).some(function (record) { return String(record.id) === id; })) return false;
      if (id !== selectionId && hasDrafts() && !(await apply())) return false;
      if (!sameDocument(context)) return false;
      selectionId = id;
      externalSelection = id;
      pickerOpen = id == null;
      renderFields(readDocument(), true);
      renderRecords(readDocument());
      renderToolbar();
      renderPanel();
      if (notify && typeof options.onSelect === 'function') {
        try { await options.onSelect(id, payloadFor(contextFor(readDocument()))); }
        catch (failure) {
          if (sameDocument(context)) setError(failure && failure.message || '未能选择对象');
          return false;
        }
      }
      return true;
    }
    async function handleCanvasTap(event) {
      if (disposed || !visible || !active || mode !== 'select' || mutation || typeof options.hitTest !== 'function') return false;
      if (!event || event.moved || event.cancelled || event.pointerCount > 1 || event.button > 0) return false;
      const value = readDocument();
      if (!value) return false;
      const context = contextFor(value);
      const sequence = ++hitSequence;
      try {
        const result = await options.hitTest(Object.assign(payloadFor(context), {
          clientX: event.clientX, clientY: event.clientY, pointerType: event.pointerType || 'mouse',
          tolerancePx: event.pointerType === 'touch' ? 12 : 5,
        }));
        if (sequence !== hitSequence || !sameDocument(context) || !active || mode !== 'select') return false;
        return selectRecord(result && typeof result === 'object' ? result.id : result, true);
      } catch (failure) {
        if (sameDocument(context)) setError(failure && failure.message || '未能选择对象');
        return false;
      }
    }
    function isTextInput(node) {
      if (!node) return false;
      return node.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(node.tagName || '') ||
        !!(node.closest && node.closest('[contenteditable="true"]'));
    }
    function onKeyDown(event) {
      if (disposed || event.defaultPrevented || event.isComposing) return;
      if (leavePrompt) {
        if (event.key === 'Escape') { event.preventDefault(); finishPrompt('cancel'); }
        else if (event.key === 'Tab') trapPromptFocus(event);
        return;
      }
      if (!visible || !active) return;
      const key = String(event.key || '').toLowerCase();
      const command = event.ctrlKey || event.metaKey;
      if (command && key === 's' && !event.altKey) { event.preventDefault(); save(); return; }
      if (isTextInput(event.target)) return;
      if (command && key === 'z' && !event.altKey) {
        event.preventDefault();
        if (event.shiftKey) redo(); else undo();
      } else if (event.key === 'Escape') {
        event.preventDefault();
        if (pickerOpen && selectionId) { pickerOpen = false; renderPanel(); }
        else close();
      }
    }

    const overlay = el('div', 'cad-editor-dialog-backdrop');
    overlay.hidden = true;
    const dialog = el('section', 'cad-editor-dialog');
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-labelledby', uid + '-leave-title');
    const dialogTitle = el('h2', '', '保存对图纸的修改？');
    dialogTitle.id = uid + '-leave-title';
    const dialogName = el('p', 'cad-editor-dialog-name');
    const dialogButtons = el('div', 'cad-editor-dialog-actions');
    const leaveSave = button('保存副本', 'cad-editor-save');
    leaveSave.textContent = '保存副本';
    const leaveDiscard = button('放弃修改', 'cad-editor-discard');
    leaveDiscard.textContent = '放弃修改';
    const leaveCancel = button('取消', 'cad-editor-cancel');
    leaveCancel.textContent = '取消';
    dialogButtons.append(leaveSave, leaveDiscard, leaveCancel);
    dialog.append(dialogTitle, dialogName, dialogButtons);
    overlay.appendChild(dialog);
    root.appendChild(overlay);
    listen(leaveSave, 'click', function () { finishPrompt('save'); });
    listen(leaveDiscard, 'click', function () { finishPrompt('discard'); });
    listen(leaveCancel, 'click', function () { finishPrompt('cancel'); });
    listen(overlay, 'click', function (event) { if (event.target === overlay) finishPrompt('cancel'); });
    function finishPrompt(choice) {
      if (!leavePrompt) return;
      const pending = leavePrompt;
      leavePrompt = null;
      overlay.hidden = true;
      if (previousFocus && typeof previousFocus.focus === 'function' && previousFocus.isConnected !== false) previousFocus.focus();
      previousFocus = null;
      pending.resolve(choice);
    }
    function trapPromptFocus(event) {
      const first = leaveSave;
      const last = leaveCancel;
      if (event.shiftKey && doc.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && doc.activeElement === last) { event.preventDefault(); first.focus(); }
    }
    function confirmLeave() {
      if (disposed) return Promise.resolve('cancel');
      if (leavePrompt) return leavePrompt.promise;
      const value = readDocument();
      if (!value || (!value.dirty && !hasDrafts())) return Promise.resolve('discard');
      previousFocus = doc.activeElement;
      dialogName.textContent = value.name || '当前图纸';
      overlay.hidden = false;
      root.hidden = false;
      leaveSave.disabled = typeof options.onSave !== 'function' || !!mutation || !!saving;
      leaveDiscard.disabled = !!mutation || !!saving;
      let resolve;
      const promise = new Promise(function (done) { resolve = done; });
      leavePrompt = {promise: promise, resolve: resolve};
      leaveCancel.focus();
      return promise;
    }
    function setVisible(next) {
      visible = !!next;
      if (!visible) hitSequence++;
      renderToolbar();
      renderPanel();
    }
    function getState() {
      const value = readDocument();
      return {active: active, visible: visible, mode: mode, documentId: value && String(value.id),
        selectionId: selectionId, hasDrafts: hasDrafts(), dirty: !!(value && value.dirty) || hasDrafts(),
        busy: !!mutation, saving: !!saving, promptOpen: !!leavePrompt, error: error};
    }
    function dispose() {
      if (disposed) return;
      finishPrompt('cancel');
      disposed = true;
      epoch++;
      hitSequence++;
      listeners.forEach(function (remove) { remove(); });
      toolbar.remove();
      root.remove();
      mount.classList.remove('cad-editor-active');
      if (active && typeof options.onModeChange === 'function') options.onModeChange('view');
    }
    refresh();
    return {open: open, close: close, refresh: refresh, setVisible: setVisible, setMode: setMode,
      setSelection: function (id) { return selectRecord(id, false); },
      select: function (id) { return selectRecord(id, true); },
      handleCanvasTap: handleCanvasTap, apply: apply, undo: undo, redo: redo, save: save,
      confirmLeave: confirmLeave, getState: getState, dispose: dispose};
  }

  global.PowerTestCadEditorUI = {
    create: create,
    init: function (options) { if (singleton) singleton.dispose(); singleton = create(options); return singleton; },
    getInstance: function () { return singleton; },
  };
})(typeof window !== 'undefined' ? window : globalThis);
