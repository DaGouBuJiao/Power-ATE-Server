/* Binary SchDoc property writer. Unknown records and CFB streams are copied, never regenerated. */
(function (root) {
  'use strict';
  var ansi = new TextDecoder('windows-1252');
  var utf8 = new TextDecoder('utf-8', { fatal: true });
  var encoder = new TextEncoder();
  var ansiCodes = Object.create(null);
  for (var byte = 0; byte < 256; byte++) ansiCodes[ansi.decode(new Uint8Array([byte]))] = byte;

  function failure(code, message) {
    var error = new Error(message);
    error.code = code;
    throw error;
  }
  function bytes(source) {
    if (source instanceof ArrayBuffer) return new Uint8Array(source).slice();
    if (ArrayBuffer.isView(source)) return new Uint8Array(source.buffer, source.byteOffset, source.byteLength).slice();
    return failure('SCH_BYTES', 'SchDoc source must be binary bytes');
  }
  function equal(a, b) {
    return a.length === b.length && a.every(function (value, i) { return value === b[i]; });
  }
  function join(parts) {
    var size = parts.reduce(function (n, part) { return n + part.length; }, 0);
    var result = new Uint8Array(size), offset = 0;
    parts.forEach(function (part) { result.set(part, offset); offset += part.length; });
    return result;
  }
  function frames(content) {
    var view = new DataView(content.buffer, content.byteOffset, content.byteLength), result = [];
    for (var offset = 0; offset < content.length;) {
      if (offset + 4 > content.length) failure('SCH_FRAME', 'Truncated SchDoc record header');
      var word = view.getUint32(offset, true), size = word & 0xffffff;
      if (!size || offset + 4 + size > content.length) failure('SCH_FRAME', 'Invalid SchDoc record length');
      result.push({ offset: offset, word: word, payload: content.subarray(offset + 4, offset + 4 + size), raw: content.subarray(offset, offset + 4 + size) });
      offset += 4 + size;
    }
    return result;
  }
  function decoded(record, key) {
    var value = record.getDecoded(key);
    return value === undefined ? '' : String(value);
  }
  function ownedTree(document, component) {
    var result = [], seen = new Set([component]), pending = document.getOwnedRecords(component).slice();
    while (pending.length) {
      var record = pending.shift();
      if (seen.has(record)) failure('SCH_OWNER', 'Cyclic SchDoc ownership cannot be edited');
      seen.add(record); result.push(record);
      pending.push.apply(pending, document.getOwnedRecords(record));
    }
    return result;
  }
  function tokensFor(frame) {
    if ((frame.word >>> 24) !== 0) failure('SCH_BINARY_RECORD', 'Binary SchDoc property records cannot be rewritten');
    var payload = frame.payload, terminated = payload[payload.length - 1] === 0;
    var end = payload.length - (terminated ? 1 : 0), tokens = [], start = 0;
    for (var i = 0; i < end; i++) {
      if (payload[i] === 0) failure('SCH_TEXT_RECORD', 'Property record contains an embedded binary payload');
      if (payload[i] === 124) { tokens.push(payload.subarray(start, i)); start = i + 1; }
    }
    tokens.push(payload.subarray(start, end));
    return { tokens: tokens, terminated: terminated };
  }
  function tokenKey(token) {
    var index = token.indexOf(61);
    return index > 0 ? ansi.decode(token.subarray(0, index)).toUpperCase() : '';
  }
  function targets(frame) {
    var result = tokensFor(frame), ordinary = [], unicode = [];
    result.tokens.forEach(function (token, index) {
      var key = tokenKey(token);
      if (key === 'TEXT') ordinary.push(index);
      if (key === '%UTF8%TEXT') unicode.push(index);
    });
    if (ordinary.length > 1 || unicode.length > 1) failure('SCH_AMBIGUOUS_FIELD', 'Duplicate SchDoc Text fields cannot be edited safely');
    if (!ordinary.length && !unicode.length) failure('SCH_MISSING_FIELD', 'SchDoc property has no existing Text field');
    result.ordinary = ordinary[0]; result.unicode = unicode[0];
    return result;
  }
  function target(document, component, fieldName, allFrames) {
    var records = ownedTree(document, component).filter(function (record) {
      var name = decoded(record, 'NAME').toLowerCase();
      return fieldName === 'designator'
        ? record.recordKind === '34' && (!name || name === 'designator')
        : record.recordKind === '41' && name === 'comment';
    });
    if (records.length !== 1) failure('SCH_COMPONENT_FIELD', 'SchDoc component ' + fieldName + ' is missing or ambiguous');
    var record = records[0], location = record.sourceLocation;
    var frame = location && allFrames[location.recordIndex];
    if (!frame || location.streamPath !== '/FileHeader' || frame.offset !== location.byteOffset || !record.originalBinaryPayload || !equal(frame.payload, record.originalBinaryPayload)) {
      failure('SCH_RECORD_LOCATION', 'SchDoc property does not match its original FileHeader record');
    }
    targets(frame);
    return { record: record, index: location.recordIndex, value: decoded(record, 'TEXT') };
  }
  function context(source, options) {
    var original = bytes(source), cfb = options && options.cfb || root.PowerTestCFB || root.CFB;
    var parser = options && options.parser || root.PowerTestAltium;
    if (!cfb || typeof cfb.read !== 'function' || typeof cfb.find !== 'function') failure('SCH_CFB_UNAVAILABLE', 'SchDoc compound-file library is unavailable');
    if (!parser || typeof parser.parseAltiumFile !== 'function') failure('SCH_PARSER_UNAVAILABLE', 'SchDoc parser is unavailable');
    var parsed = parser.parseAltiumFile(original), document = parsed.document;
    if (!document || document.sourceFormat !== 'binary' || !document.type || document.type.indexOf('schematic') < 0 || !Array.isArray(document.components)) {
      failure('SCH_FORMAT', 'Only binary Altium SchDoc files can be edited');
    }
    var compound = cfb.read(original, { type: 'array' }), header = cfb.find(compound, '/FileHeader');
    if (!header || header.type !== 2) failure('SCH_HEADER', 'SchDoc FileHeader stream is missing');
    var content = Array.isArray(header.content) ? new Uint8Array(header.content) : bytes(header.content), allFrames = frames(content);
    if (document.lines.length !== allFrames.length) failure('SCH_RECORD_LOCATION', 'SchDoc record indexes do not match the source stream');
    return { original: original, cfb: cfb, compound: compound, header: header, content: content, frames: allFrames, document: document };
  }
  function describe(source, options) {
    var state = context(source, options), document = state.document;
    var components = document.components.map(function (component, componentIndex) {
      var result = { componentIndex: componentIndex, uid: decoded(component, 'UNIQUEID'), designator: '', comment: '', fields: { designator: false, comment: false } };
      ['designator', 'comment'].forEach(function (field) {
        try {
          var found = target(document, component, field, state.frames);
          result[field] = found.value; result.fields[field] = true;
        } catch (error) {
          if (!error || !/^SCH_/.test(error.code || '')) throw error;
        }
      });
      return result;
    });
    return { format: 'sch', editable: true, components: components };
  }
  function valueBytes(value) {
    if (typeof value !== 'string') failure('SCH_VALUE', 'SchDoc property value must be text');
    if (/[|\0\r\n]/.test(value)) failure('SCH_VALUE', 'SchDoc property text cannot contain a pipe, NUL, or line break');
    var unicode = encoder.encode(value);
    if (utf8.decode(unicode) !== value) failure('SCH_VALUE', 'SchDoc property text contains an invalid Unicode surrogate');
    var ordinary = [], needsUnicode = false;
    Array.from(value).forEach(function (character) {
      var code = ansiCodes[character];
      if (code === undefined) { code = 63; needsUnicode = true; }
      ordinary.push(code);
    });
    return { ordinary: new Uint8Array(ordinary), unicode: unicode, needsUnicode: needsUnicode };
  }
  function replaceToken(token, value) {
    return join([token.subarray(0, token.indexOf(61) + 1), value]);
  }
  function replaceText(frame, value) {
    var values = valueBytes(value), state = targets(frame), tokens = state.tokens.slice();
    if (state.ordinary !== undefined) tokens[state.ordinary] = replaceToken(tokens[state.ordinary], values.ordinary);
    if (state.unicode !== undefined) tokens[state.unicode] = replaceToken(tokens[state.unicode], values.unicode);
    else if (values.needsUnicode) {
      var unicodeToken = join([encoder.encode('%UTF8%Text='), values.unicode]);
      // Keep an existing final delimiter final, rather than creating a spurious empty field.
      if (tokens[tokens.length - 1].length === 0) tokens.splice(tokens.length - 1, 0, unicodeToken);
      else tokens.push(unicodeToken);
    }
    var parts = [];
    tokens.forEach(function (token, index) { if (index) parts.push(new Uint8Array([124])); parts.push(token); });
    if (state.terminated) parts.push(new Uint8Array([0]));
    var payload = join(parts);
    if (!payload.length || payload.length > 0xffffff) failure('SCH_FRAME', 'Edited SchDoc property exceeds its binary record capacity');
    var header = new Uint8Array(4);
    new DataView(header.buffer).setUint32(0, ((frame.word & 0xff000000) | payload.length) >>> 0, true);
    return join([header, payload]);
  }
  function write(source, commands, options) {
    if (!Array.isArray(commands)) failure('SCH_COMMAND', 'SchDoc edits must be an array');
    var state = context(source, options), edits = new Map();
    commands.forEach(function (command) {
      if (!command || command.type !== 'setComponent') failure('SCH_COMMAND', 'Only existing SchDoc component properties can be edited');
      var index = command.componentIndex, component = state.document.components[index];
      if (!Number.isInteger(index) || index < 0 || !component) failure('SCH_COMPONENT', 'SchDoc component index is invalid');
      if (!command.fields || typeof command.fields !== 'object' || Array.isArray(command.fields)) failure('SCH_COMMAND', 'SchDoc component fields are missing');
      Object.keys(command.fields).forEach(function (field) {
        if (field !== 'designator' && field !== 'comment') failure('SCH_UNSUPPORTED_FIELD', 'This SchDoc component field is not editable: ' + field);
        var value = command.fields[field]; valueBytes(value);
        var found = target(state.document, component, field, state.frames);
        edits.set(found.index, { value: value, original: found.value });
      });
    });
    var replacements = new Map();
    edits.forEach(function (edit, index) {
      if (edit.value !== edit.original) replacements.set(index, replaceText(state.frames[index], edit.value));
    });
    if (!replacements.size) return state.original;
    var helper = options && options.cfbHelper || root.PowerTestCadCfb;
    if (!helper || typeof helper.write !== 'function') failure('SCH_CFB_WRITER_UNAVAILABLE', 'Lossless SchDoc compound-file writer is unavailable');
    var content = join(state.frames.map(function (frame, index) { return replacements.get(index) || frame.raw; }));
    state.header.content = content; state.header.size = content.length;
    var output = bytes(helper.write(state.original, state.compound, { cfb: state.cfb, allowedStreams: ['FileHeader'] }));
    var saved = context(output, options);
    if (saved.document.components.length !== state.document.components.length || saved.frames.length !== state.frames.length) failure('SCH_VALIDATION', 'Edited SchDoc changed its object count');
    state.frames.forEach(function (frame, index) {
      if (!equal(saved.frames[index].raw, replacements.get(index) || frame.raw)) failure('SCH_VALIDATION', 'Edited SchDoc changed an unexpected record');
    });
    edits.forEach(function (edit, index) {
      if (decoded(saved.document.lines[index], 'TEXT') !== edit.value) failure('SCH_VALIDATION', 'Edited SchDoc property did not reopen correctly');
    });
    return output;
  }
  root.PowerTestSchWriter = Object.freeze({ describe: describe, write: write });
})(typeof globalThis !== 'undefined' ? globalThis : this);
