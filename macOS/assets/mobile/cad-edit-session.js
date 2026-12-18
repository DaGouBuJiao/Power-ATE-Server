/* Native Altium property-edit transactions. Original bytes and history stay private. */
(function (root) {
  'use strict';
  var nextId = 0;
  var labels = { designator: '位号', comment: '参数 / 注释', description: '描述' };
  function sessionId() {
    if (root.crypto && typeof root.crypto.randomUUID === 'function') return 'cad-edit-' + root.crypto.randomUUID();
    if (root.crypto && typeof root.crypto.getRandomValues === 'function') {
      var values = root.crypto.getRandomValues(new Uint32Array(4));
      return 'cad-edit-' + Array.from(values).map(function (value) { return value.toString(16); }).join('-');
    }
    return 'cad-edit-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2) + '-' + (++nextId);
  }
  function fail(code, message) { var error = new Error(message); error.code = code; throw error; }
  function copy(source) {
    if (source instanceof ArrayBuffer) return new Uint8Array(source).slice();
    if (ArrayBuffer.isView(source)) return new Uint8Array(source.buffer, source.byteOffset, source.byteLength).slice();
    return fail('CAD_EDIT_BYTES', '图纸原始内容无效');
  }
  function create(options) {
    var original = copy(options.bytes), current = original.slice();
    var description = options.inspect(original.slice());
    var components = description.components || [], history = [], cursor = 0, revision = 0, busy = false;
    var id = sessionId(), disposed = false;
    var capabilities = components.map(function (component) {
      var result = {};
      ['designator', 'comment', 'description'].forEach(function (key) {
        var value = component.editableFields ? component.editableFields[key] : component.fields && component.fields[key];
        if (value) result[key] = { maxLength: value.maxLength || 1024 };
      });
      return result;
    });
    function checkOpen() { if (disposed) fail('CAD_DISPOSED', '图纸已关闭'); }
    function merged(commands, end) {
      var result = new Map();
      commands.slice(0, end).forEach(function (command) {
        var fields = result.get(command.componentIndex) || {};
        Object.assign(fields, command.fields); result.set(command.componentIndex, fields);
      });
      var output = [];
      result.forEach(function (fields, index) {
        var changed = {};
        Object.keys(fields).sort().forEach(function (key) {
          if (fields[key] !== String(components[index][key] || '')) changed[key] = fields[key];
        });
        if (Object.keys(changed).length) output.push({ type: 'setComponent', componentIndex: index, fields: changed });
      });
      return output.sort(function (a, b) { return a.componentIndex - b.componentIndex; });
    }
    function fingerprint(commands, end) { return JSON.stringify(merged(commands, end)); }
    var saved = fingerprint(history, cursor), savedRevision = 0, revisions = new Map([[0, saved]]);
    function projection() {
      checkOpen();
      var patches = new Map(merged(history, cursor).map(function (command) { return [command.componentIndex, command.fields]; }));
      return { id: id, name: options.filename, kind: options.kind, revision: revision,
        dirty: fingerprint(history, cursor) !== saved, canUndo: cursor > 0, canRedo: cursor < history.length,
        editable: capabilities.some(function (fields) { return Object.keys(fields).length > 0; }),
        records: components.map(function (component, index) {
          var values = Object.assign({}, component, patches.get(index));
          return { id: 'c' + index, label: values.designator || '元件 ' + (index + 1), type: options.kind,
            fields: ['designator', 'comment', 'description'].filter(function (key) { return key !== 'description' || key in component; }).map(function (key) {
              return { key: key, label: labels[key], value: String(values[key] || ''), maxLength: capabilities[index][key] && capabilities[index][key].maxLength || 1024, readOnly: !capabilities[index][key] };
            }) };
        }) };
    }
    function base(expected) {
      checkOpen();
      if (busy) fail('CAD_EDIT_BUSY', '上一项图纸修改仍在处理中');
      if (!Number.isInteger(expected) || expected !== revision) fail('CAD_EDIT_REVISION', '图纸已更新，请刷新属性后重试');
    }
    async function rebuild(commands, position) {
      busy = true; // Set before the first await: concurrent edits cannot share a base.
      try {
        var output = copy(await options.write(original.slice(), merged(commands, position)));
        var prepared = await options.parse(output.slice());
        checkOpen();
        // Commit is synchronous: the displayed model and its revision change in
        // one turn, without exposing a new model alongside the previous history.
        options.commit(prepared);
        current = output; history = commands; cursor = position; revision++;
        revisions.set(revision, fingerprint(history, cursor));
        return projection();
      } finally { busy = false; }
    }
    function apply(request) {
      request = request || {}; base(request.expectedRevision);
      if (!/^c(?:0|[1-9]\d*)$/.test(request.componentId || '')) fail('CAD_EDIT_COMPONENT', '元件标识无效');
      var index = Number(request.componentId.slice(1)), component = components[index];
      if (!component) fail('CAD_EDIT_COMPONENT', '元件不存在');
      if (!request.fields || typeof request.fields !== 'object' || Array.isArray(request.fields)) fail('CAD_EDIT_FIELDS', '修改属性无效');
      var existing = projection().records[index], changed = {};
      Object.keys(request.fields).forEach(function (key) {
        if (!Object.prototype.hasOwnProperty.call(capabilities[index], key)) fail('CAD_EDIT_FIELD', '当前属性不支持安全写回：' + key);
        var value = request.fields[key];
        if (typeof value !== 'string' || value.length > capabilities[index][key].maxLength || /[|\0\r\n]/.test(value)) fail('CAD_EDIT_VALUE', '属性文字过长或包含不支持的分隔符');
        if (existing.fields.find(function (field) { return field.key === key; }).value !== value) changed[key] = value;
      });
      if (!Object.keys(changed).length) return Promise.resolve(projection());
      var commands = history.slice(0, cursor);
      commands.push({ type: 'setComponent', componentIndex: index, fields: changed });
      return rebuild(commands, commands.length);
    }
    function step(direction, request) {
      base(request && request.expectedRevision);
      var position = cursor + direction;
      if (position < 0 || position > history.length) return Promise.resolve(projection());
      return rebuild(history.slice(), position);
    }
    return Object.freeze({ getState: projection, apply: apply,
      undo: function (request) { return step(-1, request); }, redo: function (request) { return step(1, request); },
      export: function () { checkOpen(); return { bytes: current.slice(), filename: options.filename, revision: revision }; },
      markSaved: function (request) {
        checkOpen(); var at = request && request.revision;
        if (!Number.isInteger(at) || !revisions.has(at)) fail('CAD_EDIT_REVISION', '保存结果不属于此图纸版本');
        // Native/browser delivery acknowledgements can arrive out of order.
        // An older export must never replace a newer successful checkpoint.
        if (at >= savedRevision) { saved = revisions.get(at); savedRevision = at; }
        return projection();
      },
      dispose: function () { disposed = true; original = null; current = null; history = []; revisions.clear(); }
    });
  }
  root.PowerTestCadEditSession = Object.freeze({ create: create });
})(typeof window === 'object' ? window : globalThis);
