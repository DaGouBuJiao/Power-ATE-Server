/* One read-only workbook per worker. Only bundled scripts and supplied bytes. */
'use strict';
self.__POWERTEST_SHEET_WORKER__ = true;
try {
  importScripts('vendor/xlsx-0.20.3.full.min.js', 'sheet-shapes.js', 'sheet-charts.js', 'sheet-drawings.js', 'sheet-core.js');
  self.onmessage = function (event) {
    const m = event.data || {};
    if (m.type !== 'parse') return;
    try { self.postMessage({ ok: true, value: PowerTestSheets._parseLocal(m.bytes, m.filename) }); }
    catch (e) { self.postMessage({ ok: false, error: { message: e.message || '表格解析失败', code: e.code || 'SHEET_PARSE' } }); }
  };
  self.postMessage({ type: 'ready' });
} catch (e) {
  self.postMessage({ ok: false, error: { message: '离线表格引擎加载失败', code: 'SHEET_ENGINE' } });
}
