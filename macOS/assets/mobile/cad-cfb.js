(function (global) {
  'use strict';

  // CFB.write reallocates sectors and discards directory FILETIMEs. Restore the
  // original directory tree and metadata after allocation; copy only new stream
  // locations/sizes. This also removes the library's synthetic marker entry.
  function bytes(value) {
    if (value instanceof ArrayBuffer) return new Uint8Array(value);
    if (ArrayBuffer.isView(value)) return new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
    return new Uint8Array(value);
  }

  function fail(message) {
    var error = new Error('CFB 保存校验失败：' + message);
    error.code = 'CAD_CFB_PRESERVATION';
    throw error;
  }

  function equal(left, right) {
    if (left.length !== right.length) return false;
    for (var i = 0; i < left.length; i++) if (left[i] !== right[i]) return false;
    return true;
  }

  function directory(data, parsed) {
    var view = new DataView(data.buffer, data.byteOffset, data.byteLength);
    if (data.length < 512 || !equal(data.subarray(0, 8), new Uint8Array([208, 207, 17, 224, 161, 177, 26, 225]))) fail('文件不是复合文档');
    var shift = view.getUint16(30, true);
    if (shift !== 9 && shift !== 12) fail('不支持的扇区长度');
    var sectorSize = Math.pow(2, shift);
    var sectorCount = Math.floor(data.length / sectorSize) - 1;
    function offset(id) {
      if (!Number.isInteger(id) || id < 0 || id >= sectorCount) fail('目录扇区越界');
      return (id + 1) * sectorSize;
    }
    var fatCount = view.getUint32(44, true), fat = [];
    for (var i = 0; i < 109 && fat.length < fatCount; i++) {
      var id = view.getInt32(76 + 4 * i, true);
      if (id >= 0) fat.push(id);
    }
    var difat = view.getInt32(68, true), difatCount = view.getUint32(72, true), seen = new Set();
    if (difatCount > sectorCount || fatCount > sectorCount) fail('扇区索引长度无效');
    for (i = 0; i < difatCount; i++) {
      if (seen.has(difat)) fail('索引扇区循环');
      seen.add(difat);
      var base = offset(difat);
      for (var j = 0; j < sectorSize / 4 - 1 && fat.length < fatCount; j++) {
        id = view.getInt32(base + j * 4, true);
        if (id >= 0) fat.push(id);
      }
      difat = view.getInt32(base + sectorSize - 4, true);
    }
    if (fat.length !== fatCount) fail('扇区索引不完整');
    function next(id) {
      var table = fat[Math.floor(id / (sectorSize / 4))];
      return view.getInt32(offset(table) + id % (sectorSize / 4) * 4, true);
    }
    var slots = [], current = view.getInt32(48, true);
    seen.clear();
    while (current !== -2) {
      if (seen.has(current)) fail('目录扇区循环');
      seen.add(current);
      base = offset(current);
      for (i = 0; i < sectorSize; i += 128) slots.push(base + i);
      current = next(current);
    }
    var entries = new Map();
    parsed.FileIndex.forEach(function (entry, index) {
      if (entry.type !== 1 && entry.type !== 2 && entry.type !== 5) return;
      var path = parsed.FullPaths[index], at = slots[index];
      if (!path || at == null || view.getUint8(at + 66) !== entry.type || entries.has(path)) fail('目录身份不一致');
      entries.set(path, {index: index, offset: at, type: entry.type, raw: data.slice(at, at + 128),
        content: entry.type === 2 ? bytes(entry.content || []).slice() : null});
    });
    return {entries: entries, slots: slots, view: view};
  }

  function write(originalBytes, parsed, options) {
    options = options || {};
    var cfb = options.cfb;
    if (!cfb || typeof cfb.read !== 'function' || typeof cfb.write !== 'function') fail('复合文档组件不可用');
    var original = bytes(originalBytes), originalParsed = cfb.read(original, {type: 'array'});
    var source = directory(original, originalParsed);
    var root = originalParsed.FullPaths[0], marker = root + '\u0001Sh33tJ5';
    var allowed = new Set((options.allowedStreams || []).map(function (path) {
      return path.indexOf(root) === 0 ? path : root + path.replace(/^\/+/, '');
    }));
    allowed.forEach(function (path) {
      if (!source.entries.has(path) || source.entries.get(path).type !== 2) fail('授权数据流不存在：' + path);
    });
    function check(actual) {
      var found = new Map();
      actual.FileIndex.forEach(function (entry, index) {
        if (entry.type !== 1 && entry.type !== 2 && entry.type !== 5) return;
        var path = actual.FullPaths[index];
        if (path === marker && !source.entries.has(marker)) return;
        if (found.has(path)) fail('目录路径重复');
        found.set(path, entry);
      });
      if (found.size !== source.entries.size) fail('目录集合发生变化');
      source.entries.forEach(function (entry, path) {
        var current = found.get(path);
        if (!current || current.type !== entry.type) fail('目录项目丢失或类型变化：' + path);
        if (entry.type === 2 && !allowed.has(path) && !equal(entry.content, bytes(current.content || []))) fail('未授权数据流被修改：' + path);
      });
    }
    check(parsed);
    var output = bytes(cfb.write(parsed, {type: 'array'})).slice();
    var outputParsed = cfb.read(output, {type: 'array'});
    check(outputParsed);
    var target = directory(output, outputParsed), remap = new Map();
    source.entries.forEach(function (entry, path) { remap.set(entry.index, target.entries.get(path).index); });
    target.slots.forEach(function (at) { output.fill(0, at, at + 128); });
    var outputView = new DataView(output.buffer, output.byteOffset, output.byteLength);
    source.entries.forEach(function (entry, path) {
      var destination = target.entries.get(path), raw = entry.raw.slice();
      var rawView = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
      for (var field = 68; field <= 76; field += 4) {
        var oldIndex = rawView.getInt32(field, true);
        if (oldIndex >= 0) {
          if (!remap.has(oldIndex)) fail('原目录引用无效');
          rawView.setInt32(field, remap.get(oldIndex), true);
        }
      }
      raw.set(destination.raw.subarray(116, 128), 116);
      output.set(raw, destination.offset);
    });
    // These header values describe the document rather than sector allocation.
    output.set(original.subarray(8, 26), 8);
    outputView.setUint32(52, new DataView(original.buffer, original.byteOffset, original.byteLength).getUint32(52, true), true);
    var finalParsed = cfb.read(output, {type: 'array'});
    check(finalParsed);
    var finalDirectory = directory(output, finalParsed);
    if (finalDirectory.entries.size !== source.entries.size) fail('生成了额外目录项目');
    source.entries.forEach(function (entry, path) {
      var actual = finalDirectory.entries.get(path);
      if (!actual || !equal(entry.raw.subarray(0, 68), actual.raw.subarray(0, 68)) ||
          !equal(entry.raw.subarray(80, 116), actual.raw.subarray(80, 116))) fail('目录元数据发生变化：' + path);
    });
    return output;
  }

  global.PowerTestCadCfb = {write: write};
})(typeof globalThis !== 'undefined' ? globalThis : this);
