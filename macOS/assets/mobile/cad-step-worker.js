/* Offline STEP tessellation. OCCT is isolated here so cancelling terminates all native work. */
'use strict';
var kernel = null;
var boardEngine = null;
var stlParser = null;
function geometryEngine() {
  if (!boardEngine) {
    importScripts('cad-3d.js');
    boardEngine = self.PowerTestCad3D;
  }
  if (!boardEngine || typeof boardEngine.computeBoard !== 'function') throw new Error('三维几何模块未能加载');
  return boardEngine;
}
function boardGeometry(source) { return geometryEngine().computeBoard(source); }
function outlines(meshes,stats) {
  var result=geometryEngine().computeModelEdges(meshes);
  stats.outlineMode=result.mode;stats.outlineSegments=result.segments;
}
function engine() {
  if (!kernel) {
    importScripts('vendor/occt-import-js.js');
    kernel = occtimportjs({
      locateFile: function (name) { return new URL('vendor/' + name, self.location.href).href; },
      print: function () {}, printErr: function () {},
    });
  }
  return kernel;
}
function arrays(mesh) {
  if (!mesh.attributes || !mesh.attributes.position || !mesh.index) throw new Error('模型网格数据不完整');
  var position = new Float32Array(mesh.attributes.position.array);
  var normal = mesh.attributes.normal ? new Float32Array(mesh.attributes.normal.array) : null;
  var index = new Uint32Array(mesh.index.array), color = null;
  if (!position.length || position.length % 3 || !index.length || index.length % 3 ||
      !position.every(Number.isFinite) || normal && (normal.length !== position.length || !normal.every(Number.isFinite)))
    throw new Error('模型包含无效的顶点或法线');
  if (!mesh.index.array.every(function (i) { return Number.isInteger(i) && i >= 0 && i < position.length / 3; }))
    throw new Error('模型包含无效的三角形索引');
  if (mesh.brep_faces && mesh.brep_faces.some(function (face) { return face.color; })) {
    color = new Float32Array(position.length);
    var base = mesh.color || [0.65, 0.65, 0.68];
    for (var v = 0; v < color.length; v += 3) color.set(base, v);
    mesh.brep_faces.forEach(function (face) {
      if (!face.color) return;
      for (var t = face.first * 3; t <= face.last * 3 + 2; t++) color.set(face.color, index[t] * 3);
    });
  }
  return { name: mesh.name || '', position: position, normal: normal, index: index, color: mesh.color || null, vertexColors: color };
}
self.onmessage = async function (event) {
  var request = event.data || {}, bytes = request.bytes;
  try {
    if (request.type === 'board') {
      if (!request.source || !Array.isArray(request.source.outline)) throw new Error('PCB 物理几何输入无效');
      var board = boardGeometry(request.source), buffers = [], uniqueBuffers = new Set();
      board.meshes.forEach(function (mesh) {
        Object.keys(mesh.attributes).forEach(function (key) { uniqueBuffers.add(mesh.attributes[key].array.buffer); });
        if (mesh.index) uniqueBuffers.add(mesh.index.buffer);
      });
      uniqueBuffers.forEach(function (buffer) { buffers.push(buffer); });
      self.postMessage({ id: request.id, ok: true, type: 'board', board: board }, buffers);
      return;
    }
    var standalone = request.type === 'model', format = request.format || 'step';
    format = format === 'stp' ? 'step' : format === 'igs' ? 'iges' : format;
    if (['step', 'iges', 'stl'].indexOf(format) < 0 || !standalone && format !== 'step') throw new Error('模型格式不支持');
    if (!(bytes instanceof Uint8Array) || !bytes.length || bytes.length > (standalone ? 64 : 16) * 1024 * 1024) throw new Error('三维模型大小无效');
    if (format === 'stl') {
      if (!stlParser) { importScripts('cad-stl-parser.js'); stlParser = self.PowerTestStl; }
      var parsed = stlParser.parse(bytes), stlBuffers = [];outlines(parsed.meshes,parsed.stats);
      parsed.meshes.forEach(function (mesh) { [mesh.position, mesh.normal, mesh.index, mesh.vertexColors,mesh.edgePosition].forEach(function (array) { if (array) stlBuffers.push(array.buffer); }); });
      self.postMessage({ id: request.id, ok: true, meshes: parsed.meshes, stats: parsed.stats }, stlBuffers);
      return;
    }
    var occt = await engine(), start = performance.now();
    var result = (format === 'iges' ? occt.ReadIgesFile : occt.ReadStepFile)(bytes, {
      linearUnit: 'millimeter', linearDeflectionType: 'absolute_value',
      linearDeflection: 0.04, angularDeflection: 0.35,
    });
    if (!result.success || !result.meshes || !result.meshes.length) throw new Error('模型没有可显示的实体');
    var vertices = 0, triangles = 0;
    result.meshes.forEach(function (mesh) { vertices += mesh.attributes.position.array.length / 3; triangles += mesh.index.array.length / 3; });
    if (vertices > 1800000 || triangles > 2400000) throw new Error(standalone ? '模型超过本机查看器的网格上限，请先简化模型' : '模型过于复杂，已保留 PCB 二维视图');
    var meshes = result.meshes.map(arrays), transfer = [];
    if (standalone) {
      // The importer returns zeroes for some monochrome IGES models. A
      // graphite preview preserves shape readability. The file is untouched.
      var monochrome = format === 'iges' && meshes.every(function (mesh) {
        return mesh.color && mesh.color.every(function (c) {return c === 0;}) &&
          (!mesh.vertexColors || mesh.vertexColors.every(function (c) {return c === 0;}));
      });
      meshes.forEach(function (mesh) {
        if (monochrome) { mesh.color=[0.135,0.157,0.19];mesh.vertexColors=null; }
        // arrays() sets base color on vertices without a per-face color.
        // Avoid multiplying those RGB values by the material a second time.
        else if (mesh.vertexColors) mesh.color=[1,1,1];
      });
    }
    var stats={ meshCount: meshes.length, vertices: vertices, triangles: triangles, tessellationMs: performance.now() - start, format: format, units: 'millimeter' };
    if(standalone)outlines(meshes,stats);
    meshes.forEach(function (mesh) { [mesh.position, mesh.normal, mesh.index, mesh.vertexColors,mesh.edgePosition].forEach(function (a) { if (a) transfer.push(a.buffer); }); });
    self.postMessage({ id: request.id, ok: true, meshes: meshes, stats: stats }, transfer);
  } catch (error) {
    self.postMessage({ id: request.id, ok: false, error: String(error && error.message || error) });
  }
};
