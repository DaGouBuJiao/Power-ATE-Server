/* One document per same-origin offline worker. No server or instrument access. */
'use strict';
self.__POWERTEST_CAD_WORKER__ = true;
importScripts('vendor/altium-parser.min.js', 'drawing-core.js', 'eda.js', 'cad-core.js');
let currentModel = null;
let editModulesLoaded = false;
function loadEditModules() {
  if (editModulesLoaded) return;
  importScripts('vendor/cfb.min.js', 'cad-cfb.js', 'cad-sch-writer.js', 'cad-pcb-writer.js', 'cad-edit-session.js');
  editModulesLoaded = true;
}
function transfers(value, output, seen) {
  if (!value || typeof value !== 'object') return;
  if (ArrayBuffer.isView(value)) {
    if (!seen.has(value.buffer)) { seen.add(value.buffer); output.push(value.buffer); }
  } else if (value instanceof ArrayBuffer) {
    if (!seen.has(value)) { seen.add(value); output.push(value); }
  } else Object.keys(value).forEach(function (key) { transfers(value[key], output, seen); });
}
self.onmessage = async function (event) {
  const message = event.data || {}, args = message.args || {};
  try {
    let result;
    if (message.type === 'parse') {
      if (currentModel) PowerTestCad.dispose(currentModel);
      currentModel = await PowerTestCad.parse(args.bytes, args.filename,
        { offThread: false, initialVisibleLayers: args.initialVisibleLayers === true });
      result = currentModel;
    } else {
      if (!currentModel) throw new Error('图纸尚未打开');
      if (message.type === 'render') result = PowerTestCad.render(currentModel, args.options);
      else if (message.type === 'indexNets') result = await PowerTestCad.indexNets(currentModel);
      else if (message.type === 'get3DSource') result = await PowerTestCad.get3DSource(currentModel);
      else if (message.type === 'get3DBoardSource') result = await PowerTestCad.get3DBoardSource(currentModel);
      else if (message.type === 'get3DModelBytes') result = await PowerTestCad.get3DModelBytes(currentModel, args.index, { maximumOutputSize: args.maximumOutputSize });
      else if (message.type === 'exportDxf') result = await PowerTestCad.exportDxf(currentModel);
      else if (message.type === 'beginEdit') {
        loadEditModules();
        result = { model: currentModel, editState: await PowerTestCad.beginEdit(currentModel) };
      }
      else if (message.type === 'getEditState') result = { editState: PowerTestCad.getEditState(currentModel) };
      else if (message.type === 'applyEdit' || message.type === 'undoEdit' || message.type === 'redoEdit') {
        result = { editState: await PowerTestCad[message.type](currentModel, args.request), model: currentModel };
      }
      else if (message.type === 'exportEdited') result = await PowerTestCad.exportEdited(currentModel);
      else if (message.type === 'markEditSaved') result = { editState: await PowerTestCad.markEditSaved(currentModel, args.request) };
      else if (message.type === 'stats') result = await PowerTestCad.debugStats(currentModel);
      else throw new Error('未知图纸操作');
    }
    const transferable = [];
    if (message.type === 'get3DSource' || message.type === 'get3DModelBytes' || message.type === 'exportDxf' || message.type === 'exportEdited') transfers(result, transferable, new Set());
    self.postMessage({ id: message.id, ok: true, value: result }, transferable);
  } catch (error) {
    self.postMessage({ id: message.id, ok: false, error: { message: error.message, code: error.code || 'CAD_WORKER_OPERATION' } });
  }
};
self.postMessage({ type: 'ready' });
