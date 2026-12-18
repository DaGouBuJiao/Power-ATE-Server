(function (global) {
  'use strict';

  // Binary PcbDoc property edits. Geometry deliberately stays read-only until
  // every owned primitive (including pad stacks and 3D bodies) can be transformed.
  // Patch framed payloads, never serialize the parser's normalized properties:
  // unknown parameters, encodings and binary fields must survive byte for byte.
  var LIMIT = 255;
  var STREAMS = ['Components6/Data', 'Texts6/Data', 'WideStrings6/Data', 'WideStrings6/Header'];

  function fail(code, message) {
    var error = new Error(message);
    error.code = code;
    throw error;
  }

  function bytes(value) {
    if (value instanceof ArrayBuffer) return new Uint8Array(value);
    if (ArrayBuffer.isView(value)) return new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
    if (Array.isArray(value) && value.every(function (item) { return Number.isInteger(item) && item >= 0 && item <= 255; })) return new Uint8Array(value);
    fail('PCB_INVALID_BYTES', 'PCB 原文件字节不可用');
  }

  function concat(parts) {
    var size = parts.reduce(function (sum, part) { return sum + part.length; }, 0);
    var result = new Uint8Array(size), at = 0;
    parts.forEach(function (part) { result.set(part, at); at += part.length; });
    return result;
  }

  function view(data) { return new DataView(data.buffer, data.byteOffset, data.byteLength); }
  function uint32(value) {
    var result = new Uint8Array(4);
    view(result).setUint32(0, value, true);
    return result;
  }

  function binary(data) {
    var result = '';
    for (var at = 0; at < data.length; at += 4096) {
      result += String.fromCharCode.apply(null, data.subarray(at, at + 4096));
    }
    return result;
  }

  function fromBinary(text) {
    var result = new Uint8Array(text.length);
    for (var i = 0; i < text.length; i++) result[i] = text.charCodeAt(i);
    return result;
  }

  var legacyDecoder;
  var legacyEncoder;
  function legacyText(data) {
    if (!legacyDecoder) legacyDecoder = new TextDecoder('windows-1252');
    return legacyDecoder.decode(data);
  }

  function legacyBytes(text) {
    if (!legacyEncoder) {
      legacyEncoder = new Map();
      for (var i = 0; i <= 255; i++) legacyEncoder.set(legacyText(new Uint8Array([i])), i);
    }
    var output = [], exact = true;
    for (var character of text) {
      var encoded = legacyEncoder.get(character);
      if (encoded === undefined) { encoded = 63; exact = false; }
      output.push(encoded);
    }
    return { data: new Uint8Array(output), exact: exact };
  }

  function parameterRecord(payload) {
    var raw = binary(payload), nul = raw.indexOf('\0');
    if (raw[0] !== '|' || nul < 0) fail('PCB_UNSUPPORTED_LAYOUT', 'PCB 元件参数记录格式不受支持');
    var body = raw.slice(0, nul), suffix = raw.slice(nul), segments = body.split('|');
    var fields = new Map();
    segments.forEach(function (segment, index) {
      var equal = segment.indexOf('=');
      if (equal <= 0) return;
      var key = segment.slice(0, equal).toUpperCase();
      if (!fields.has(key)) fields.set(key, []);
      fields.get(key).push({ index: index, key: segment.slice(0, equal), value: segment.slice(equal + 1) });
    });
    function get(key) {
      var entry = fields.get('UNICODE__' + key);
      if (entry && entry.length === 1) {
        if (!/^(?:[0-9]+(?:,[0-9]+)*)?$/.test(entry[0].value)) fail('PCB_INVALID_RECORD', 'PCB Unicode 参数无效');
        var units = entry[0].value ? entry[0].value.split(',').map(Number) : [];
        if (units.some(function (unit) { return unit > 65535; })) fail('PCB_INVALID_RECORD', 'PCB Unicode 参数超出 UTF-16 范围');
        return units.map(function (unit) { return String.fromCharCode(unit); }).join('');
      }
      entry = fields.get('%UTF8%' + key);
      if (entry && entry.length === 1) return new TextDecoder('utf-8', { fatal: true }).decode(fromBinary(entry[0].value));
      entry = fields.get(key);
      return entry && entry.length === 1 ? legacyText(fromBinary(entry[0].value)) : undefined;
    }
    return { payload: payload, segments: segments, suffix: suffix, fields: fields, get: get };
  }

  function parameterFrames(data) {
    var result = [], at = 0, reader = view(data);
    while (at < data.length) {
      if (at + 4 > data.length) fail('PCB_INVALID_RECORD', 'PCB 元件参数记录头不完整');
      var word = reader.getUint32(at, true), length = word & 0xffffff;
      if (!length || at + 4 + length > data.length) fail('PCB_INVALID_RECORD', 'PCB 元件参数长度无效');
      result.push({ word: word, start: at, end: at + 4 + length, record: parameterRecord(data.subarray(at + 4, at + 4 + length)) });
      at += 4 + length;
    }
    return result;
  }

  function subrecord(data, at) {
    if (at + 4 > data.length) fail('PCB_INVALID_RECORD', 'PCB 文字记录头不完整');
    var word = view(data).getUint32(at, true), length = word & 0xffffff;
    if (at + 4 + length > data.length) fail('PCB_INVALID_RECORD', 'PCB 文字记录长度无效');
    return { word: word, payload: data.subarray(at + 4, at + 4 + length), end: at + 4 + length };
  }

  function textFrames(data) {
    var result = [], at = 0;
    while (at < data.length) {
      var start = at;
      if (data[at++] !== 5) fail('PCB_UNSUPPORTED_LAYOUT', 'PCB 文字图元类型不受支持');
      var properties = subrecord(data, at), legacy = subrecord(data, properties.end);
      if (properties.payload.length < 40) fail('PCB_INVALID_RECORD', 'PCB 文字属性不完整');
      var reader = view(properties.payload), extended = properties.payload.length >= 137;
      result.push({
        start: start, end: legacy.end, properties: properties, legacy: legacy,
        componentIndex: reader.getUint16(7, true), extended: extended,
        designator: extended && reader.getUint8(41) !== 0,
        comment: extended && reader.getUint8(40) !== 0,
        wideIndex: properties.payload.length >= 119 ? reader.getUint32(115, true) : 0xffffffff,
      });
      at = legacy.end;
    }
    return result;
  }

  function wideStrings(data) {
    var result = new Map(), entries = [], at = 0, reader = view(data), maximum = -1;
    while (at < data.length) {
      if (at + 8 > data.length) fail('PCB_INVALID_RECORD', 'PCB Unicode 文字记录头不完整');
      var index = reader.getUint32(at, true), declared = reader.getUint32(at + 4, true);
      var length = declared <= 2 ? 0 : declared;
      if ((length & 1) || at + 8 + length > data.length || result.has(index)) fail('PCB_INVALID_RECORD', 'PCB Unicode 文字记录无效');
      var text = '';
      for (var p = at + 8; p < at + 8 + length - 2; p += 2) text += String.fromCharCode(reader.getUint16(p, true));
      result.set(index, text);
      entries.push({ index: index, raw: data.subarray(at, at + 8 + length) });
      maximum = Math.max(maximum, index);
      at += 8 + length;
    }
    return { values: result, entries: entries, maximum: maximum };
  }

  function textValue(frame, wide) {
    if (wide.values.has(frame.wideIndex)) return wide.values.get(frame.wideIndex);
    var payload = frame.legacy.payload;
    if (!payload.length) return '';
    if (payload[0] + 1 > payload.length) fail('PCB_INVALID_RECORD', 'PCB 文字字符串长度无效');
    return legacyText(payload.subarray(1, payload[0] + 1));
  }

  function relative(path) { return path.slice(path.indexOf('/') + 1); }
  function dependencies(options, writing) {
    options = options || {};
    var cfb = options.cfb || global.PowerTestCFB || global.CFB || (global.XLSX && global.XLSX.CFB);
    if (!cfb || typeof cfb.read !== 'function') fail('PCB_WRITER_DEPENDENCY', 'PCB 复合文档读写器尚未加载');
    var container = options.containerWriter || global.PowerTestCadCfb;
    if (writing && (!container || typeof container.write !== 'function')) fail('PCB_WRITER_DEPENDENCY', 'PCB 保真保存模块尚未加载');
    return { cfb: cfb, container: container };
  }

  function read(original, options) {
    var deps = dependencies(options), container;
    try { container = deps.cfb.read(original, { type: 'array' }); }
    catch (error) { fail('PCB_INVALID_CONTAINER', 'PCB 复合文档无法读取：' + error.message); }
    var streams = new Map();
    container.FullPaths.forEach(function (path, index) {
      var entry = container.FileIndex[index];
      if (entry.type !== 2) return;
      var name = relative(path);
      if (streams.has(name)) fail('PCB_INVALID_CONTAINER', 'PCB 包含重名数据流');
      streams.set(name, entry);
    });
    STREAMS.forEach(function (name) {
      if (!streams.has(name)) fail('PCB_UNSUPPORTED_LAYOUT', '当前 PCB 缺少可安全编辑的数据流：' + name);
    });
    function content(name) { return bytes(streams.get(name).content); }
    var components = parameterFrames(content('Components6/Data'));
    var texts = textFrames(content('Texts6/Data'));
    var wide = wideStrings(content('WideStrings6/Data'));
    [['Components6/Header', components.length], ['Texts6/Header', texts.length], ['WideStrings6/Header', wide.values.size]].forEach(function (pair) {
      if (!streams.has(pair[0])) return;
      var header = content(pair[0]);
      if (header.length !== 4 || view(header).getUint32(0, true) !== pair[1]) fail('PCB_UNSUPPORTED_LAYOUT', 'PCB 数据流记录数不匹配：' + pair[0]);
    });
    var info = components.map(function (frame, index) {
      var owned = texts.filter(function (text) { return text.componentIndex === index; });
      var fields = {};
      function safeLabel(flag) {
        var labels = owned.filter(function (text) { return text[flag]; });
        if (labels.length !== 1) return false;
        var label = labels[0];
        return label.extended && !(label.designator && label.comment) && wide.values.has(label.wideIndex) &&
          texts.filter(function (text) { return text.wideIndex === label.wideIndex; }).length === 1;
      }
      ['designator', 'comment'].forEach(function (field) {
        if (safeLabel(field)) fields[field] = { maxLength: LIMIT };
      });
      var descriptions = frame.record.fields.get('DESCRIPTION');
      if (descriptions && descriptions.length === 1) fields.description = { maxLength: LIMIT };
      function value(key, alias, flag) {
        var label = owned.find(function (text) { return text[flag]; });
        if (label) return textValue(label, wide);
        var direct = frame.record.get(alias);
        var property = direct === undefined ? frame.record.get(key) : direct;
        return property === undefined ? '' : property;
      }
      return {
        componentIndex: index, uniqueId: frame.record.get('UNIQUEID') || '',
        designator: value('SOURCEDESIGNATOR', 'DESIGNATOR', 'designator'),
        comment: value('SOURCECOMMENT', 'COMMENT', 'comment'),
        description: frame.record.get('DESCRIPTION') || '',
        editableFields: fields, geometry: false,
        reason: !fields.designator || !fields.comment ? '所属文字缺少唯一可安全写回的 Unicode 绑定' : '',
      };
    });
    return { deps: deps, container: container, streams: streams, components: components, texts: texts, wide: wide, info: info };
  }

  function inspect(originalBytes, options) {
    var state = read(bytes(originalBytes), options);
    return {
      format: 'PcbDoc', sourceFormat: 'binary', nativeFile: true,
      supportedFields: ['designator', 'comment', 'description'],
      geometry: false, components: state.info,
    };
  }

  function validateValue(field, value) {
    if (typeof value !== 'string' || value.length > LIMIT || /[|\0\r\n]/.test(value) || (field === 'designator' && !value.trim())) {
      fail('PCB_INVALID_VALUE', 'PCB ' + field + ' 必须是 ' + (field === 'designator' ? '非空、' : '') + LIMIT + ' 字以内且不含换行或分隔符的文字');
    }
    // Reject unpaired UTF-16 surrogates rather than export replacement glyphs.
    for (var i = 0; i < value.length; i++) {
      var code = value.charCodeAt(i);
      if (code >= 0xd800 && code <= 0xdbff) {
        var next = value.charCodeAt(++i);
        if (!(next >= 0xdc00 && next <= 0xdfff)) fail('PCB_INVALID_VALUE', 'PCB 文字包含不完整的 Unicode 字符');
      } else if (code >= 0xdc00 && code <= 0xdfff) fail('PCB_INVALID_VALUE', 'PCB 文字包含不完整的 Unicode 字符');
    }
  }

  function replaceParameters(record, changes) {
    var segments = record.segments.slice();
    var fields = new Map(record.fields);
    function set(key, data) {
      var entries = fields.get(key);
      if (entries && entries.length !== 1) fail('PCB_UNSUPPORTED_LAYOUT', 'PCB 元件包含重复参数：' + key);
      if (entries) segments[entries[0].index] = entries[0].key + '=' + binary(data);
      else {
        fields.set(key, [{ index: segments.length, key: key }]);
        segments.push(key + '=' + binary(data));
      }
    }
    Object.keys(changes).forEach(function (key) {
      var value = changes[key], legacy = legacyBytes(value);
      set(key, legacy.data);
      var nonAscii = /[^\x00-\x7f]/.test(value);
      if (nonAscii || record.fields.has('UNICODE__' + key)) {
        var codeUnits = [];
        for (var i = 0; i < value.length; i++) codeUnits.push(value.charCodeAt(i));
        set('UNICODE__' + key, fromBinary(codeUnits.join(',')));
      }
      if (nonAscii || record.fields.has('%UTF8%' + key)) {
        set('%UTF8%' + key, new TextEncoder().encode(value));
        if (nonAscii) {
          // Altium itself emits repeated identical UNICODE markers. They are
          // metadata, not an ambiguous editable property; retain them verbatim.
          var markers = record.fields.get('UNICODE');
          if (!markers || !markers.every(function (entry) { return entry.value === 'EXISTS'; })) set('UNICODE', fromBinary('EXISTS'));
        }
      }
    });
    return fromBinary(segments.join('|') + record.suffix);
  }

  function framed(word, payload) {
    if (payload.length > 0xffffff) fail('PCB_INVALID_VALUE', 'PCB 记录超过格式容量');
    return concat([uint32(((word & 0xff000000) | payload.length) >>> 0), payload]);
  }

  function wideEntry(index, text) {
    // Altium's empty string entry declares two bytes but has no body.
    var body = text ? new Uint8Array(text.length * 2 + 2) : new Uint8Array(0);
    for (var i = 0; i < text.length; i++) view(body).setUint16(i * 2, text.charCodeAt(i), true);
    return concat([uint32(index), uint32(body.length || 2), body]);
  }

  function write(originalBytes, patches, options) {
    var original = bytes(originalBytes);
    if (!Array.isArray(patches)) fail('PCB_INVALID_PATCH', 'PCB 修改列表无效');
    if (!patches.length) return original.slice();
    var state = read(original, options), changed = new Map();
    patches.forEach(function (patch) {
      if (!patch || patch.type !== 'setComponent' || !Number.isInteger(patch.componentIndex) || !state.info[patch.componentIndex] || !patch.fields || typeof patch.fields !== 'object' || Array.isArray(patch.fields)) {
        fail('PCB_UNSUPPORTED_EDIT', '此 PCB 修改不能安全写回原生文件');
      }
      var current = state.info[patch.componentIndex];
      var values = changed.get(patch.componentIndex) || {};
      Object.keys(patch.fields).forEach(function (field) {
        if (!Object.prototype.hasOwnProperty.call(current.editableFields, field)) fail('PCB_UNSUPPORTED_EDIT', '当前 PCB 不支持安全修改 ' + field);
        validateValue(field, patch.fields[field]);
        values[field] = patch.fields[field];
      });
      changed.set(patch.componentIndex, values);
    });
    changed.forEach(function (fields, index) {
      Object.keys(fields).forEach(function (field) { if (fields[field] === state.info[index][field]) delete fields[field]; });
      if (!Object.keys(fields).length) changed.delete(index);
    });
    if (!changed.size) return original.slice();

    var deps = dependencies(options, true), textChanges = new Map(), wideChanges = new Map();
    var componentData = bytes(state.streams.get('Components6/Data').content);
    var componentParts = state.components.map(function (frame, index) {
      var fields = changed.get(index);
      if (!fields) return componentData.subarray(frame.start, frame.end);
      var properties = {};
      // SOURCE* fields describe historical schematic provenance. Editing the
      // existing PCB labels must not create or overwrite those source values.
      if (Object.prototype.hasOwnProperty.call(fields, 'description')) properties.DESCRIPTION = fields.description;
      state.texts.forEach(function (text, textIndex) {
        if (text.componentIndex !== index) return;
        var field = text.designator ? 'designator' : text.comment ? 'comment' : '';
        if (!Object.prototype.hasOwnProperty.call(fields, field)) return;
        var propertiesBytes = text.properties.payload;
        // Preserve Altium's original per-text binding and table cardinality;
        // native compatibility is verified against these existing bindings.
        wideChanges.set(text.wideIndex, fields[field]);
        var encoded = legacyBytes(fields[field]).data;
        var legacy = concat([new Uint8Array([encoded.length]), encoded]);
        // Preserve undocumented bytes following the legacy Pascal string.
        var oldLength = text.legacy.payload.length ? text.legacy.payload[0] + 1 : 0;
        if (oldLength > text.legacy.payload.length) fail('PCB_INVALID_RECORD', 'PCB 文字字符串长度无效');
        legacy = concat([legacy, text.legacy.payload.subarray(oldLength)]);
        textChanges.set(textIndex, concat([new Uint8Array([5]), framed(text.properties.word, propertiesBytes), framed(text.legacy.word, legacy)]));

      });
      return Object.keys(properties).length ? framed(frame.word, replaceParameters(frame.record, properties)) : componentData.subarray(frame.start, frame.end);
    });
    function replace(name, content) {
      var stream = state.streams.get(name);
      stream.content = content;
      stream.size = content.length;
    }
    replace('Components6/Data', concat(componentParts));
    if (textChanges.size) {
      var textData = bytes(state.streams.get('Texts6/Data').content);
      replace('Texts6/Data', concat(state.texts.map(function (frame, index) { return textChanges.get(index) || textData.subarray(frame.start, frame.end); })));
      replace('WideStrings6/Data', concat(state.wide.entries.map(function (entry) {
        return wideChanges.has(entry.index) ? wideEntry(entry.index, wideChanges.get(entry.index)) : entry.raw;
      })));
    }
    var output = bytes(deps.container.write(original, state.container, { cfb: deps.cfb, allowedStreams: STREAMS })).slice();
    var verified = read(output, options);
    if (verified.info.length !== state.info.length) fail('PCB_WRITE_VERIFY', 'PCB 保存后元件数量发生变化');
    changed.forEach(function (fields, index) {
      Object.keys(fields).forEach(function (field) {
        if (verified.info[index][field] !== fields[field]) fail('PCB_WRITE_VERIFY', 'PCB 保存后属性回读不一致：' + field);
        if (field !== 'designator' && field !== 'comment') return;
        verified.texts.forEach(function (text) {
          if (text.componentIndex === index && text[field] && textValue(text, verified.wide) !== fields[field]) fail('PCB_WRITE_VERIFY', 'PCB 保存后显示文字回读不一致');
        });
      });
    });
    return output;
  }

  global.PowerTestPcbWriter = Object.freeze({ inspect: inspect, write: write });
})(typeof window !== 'undefined' ? window : globalThis);
