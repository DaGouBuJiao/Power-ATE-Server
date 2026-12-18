import { createDrawingLibrary } from './library.js'
import { createArchiveReader } from './archive.js'
import { createPdfReader } from './pdf.js'
import { drawingPresentation } from './presentation.js'
import { createEditedDocumentExports } from './editedExports.js'
import { installEditedUnloadGuard } from './editorLifecycle.js'
import './browser.css'
import {setupDesktop} from '../ui/mac.js'
let desktop

const library = createDrawingLibrary()
const archives = createArchiveReader({ library })
const pdf = createPdfReader(id => library.getBytes(id))
const picker = document.getElementById('drawing-file-input')
const dropTarget = document.getElementById('drawing-drop-target')
const state = { documents: [], selected_id: null, busy: false, fullscreen: false, error: '' }
const transfers = new Map()
const downloads = new Set()
let toastTimer, dragDepth = 0, visible = true, disposed = false

let dxfResult = null
let exportDocument = null
const editedExports = createEditedDocumentExports({ library, download: deliverDownload,
  onSaved: async () => { await refresh();toast('编辑副本已存入图纸库') }, onDeliveryError: () => toast('副本已保存在本机文件库，下载未能启动') })
const removeUnloadGuard = installEditedUnloadGuard(window, () => window.CadUI.getEditorState?.())
const dxfLink = document.createElement('a')
dxfLink.className = 'web-dxf-download'
dxfLink.textContent = '下载 DXF'
dxfLink.hidden = true
document.getElementById('cad-export-status').after(dxfLink)
document.getElementById('cad-export-dxf').addEventListener('click', () => { exportDocument = state.selected_id }, { capture: true })
dxfLink.addEventListener('click', event => {
  if (window.parent !== window && dxfResult) { event.preventDefault(); deliverDownload(dxfResult.blob, dxfLink.download) }
})

function toast(message) {
  const element = document.getElementById('toast')
  clearTimeout(toastTimer)
  element.textContent = String(message)
  element.hidden = false
  toastTimer = setTimeout(() => { element.hidden = true }, 4000)
}
function publish() {
  if (disposed) return
  window.CadUI.setState(drawingPresentation(state, dxfResult))
  desktop?.sync()
  dxfLink.hidden = !dxfResult || dxfResult.document !== state.selected_id
  if (state.export?.state === 'completed' && dxfResult?.document === state.selected_id) document.getElementById('cad-export-status').textContent = 'DXF 已生成'
}
async function refresh() {
  state.documents = await library.list()
  if (state.selected_id && !state.documents.some(doc => doc.id === state.selected_id)) state.selected_id = null
  publish()
}
function fail(error) {
  state.error = error?.message || String(error)
  state.busy = false
  publish()
  toast(state.error)
}

async function importFiles(files) {
  if (!files.length) return
  if (state.busy || window.CadUI.getEditorState?.().promptOpen || document.querySelector('#mac-panel[open]')) {
    toast('请先完成当前操作，再打开文件')
    return
  }
  state.busy = true; state.error = ''; publish()
  try {
    const previousSelection=state.selected_id
    const result = await library.importFiles(files)
    if (result.documents.length === 1) {
      desktop?.prepareImport(result.documents[0])
      state.selected_id = result.documents[0].id
    }
    if (result.documents.length > 1) {
      desktop?.resetFilter()
    }
    await refresh()
    // A repeat open can reuse an existing blob and selection id. If the user
    // returned to the library, this still needs an explicit viewer transition.
    if (result.documents.length===1 && previousSelection===result.documents[0].id &&
        !document.getElementById('mac-home')?.hidden) await window.CadUI.open(previousSelection)
    if (result.errors.length) state.error = result.errors.map(item => item.name + '：' + item.error).join('；')
  } catch (error) { fail(error) }
  finally { state.busy = false; publish(); picker.value = '' }
}

function fillIcons() {
  const paths = {
    refresh: '<path d="M21 12a9 9 0 1 1-9-9c3 0 6 2 9 5M21 3v5h-5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    drawings: '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M7 9h3l2 3h5M7 15h4l2-2"/>',
    back: '<path d="m14 5-7 7 7 7"/>',
    search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
    layers: '<path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/>',
    close: '<path d="m6 6 12 12M18 6 6 18"/>',
    fullscreen: '<path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/>',
    compress: '<path d="M3 8h5V3M21 8h-5V3M3 16h5v5M21 16h-5v5"/>',
    fit: '<path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/>',
    all: '<rect x="3" y="3" width="18" height="18" rx="2.5" stroke-dasharray="2.5 2.5"/>',
  }
  for (const element of document.querySelectorAll('[data-icon]')) {
    if (!element.firstChild) element.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + (paths[element.dataset.icon] || paths.drawings) + '</svg>'
  }
}

function beginFullscreen(enabled) {
  if (state.fullscreen === !!enabled) return
  state.fullscreen = !!enabled
  window.mac.immersive(state.fullscreen)
  publish()
}
window.mac.exitView(() => {
  state.fullscreen=false
  publish()
})

function send(action, payload = {}) {
  if (action === 'cad.scope') { window.mac.pick(true); return }
  // Keep picker/fullscreen inside the originating user gesture.
  if (action === 'cad.open') { window.mac.pick(false); return }
  if (action === 'cad.fullscreen') { beginFullscreen(payload.enabled); return }
  if (action === 'cad.archive.cancel') { archives.cancel(); return }
  if (action === 'cad.select') {
    if (state.documents.some(doc => doc.id === payload.id)) state.selected_id = payload.id
    queueMicrotask(publish)
    return
  }
  if (action === 'cad.list') { refresh().catch(fail); return }
  if (action === 'cad.remove') {
    library.remove(payload.id).then(removed => {
      if (removed.includes(state.selected_id)) state.selected_id = null
      return refresh()
    }).catch(fail)
    return
  }
  fail(new Error('图纸操作暂不可用：' + action))
}

function deliverDownload(blob, name) {
  if (window.parent !== window) {
    blob.arrayBuffer().then(bytes => {
      if (!disposed) window.parent.postMessage({ type: 'powertest.drawings.download', bytes, name }, location.origin, [bytes])
    }).catch(fail)
    return
  }
  const url = URL.createObjectURL(blob)
  downloads.add(url)
  const link = document.createElement('a')
  link.href = url; link.download = name
  document.body.append(link); link.click(); link.remove()
  setTimeout(()=>{URL.revokeObjectURL(url);downloads.delete(url)},60000)
}

function download(blob, name) {
  const url = URL.createObjectURL(blob)
  downloads.add(url)
  deliverDownload(blob, name)
  return url
}

async function request(action, payload = {}) {
  if (action.startsWith('cad.exportEdited.')) return editedExports.request(action, payload)
  if (action === 'cad.pdf.info') return pdf.info(payload.id)
  if (action === 'cad.archive.list') return archives.list(payload.id, payload.path || '')
  if (action === 'cad.archive.open') {
    const doc = await archives.open(payload.id, payload.path)
    state.documents = await library.list()
    return doc
  }
  if (action === 'cad.exportDxf.begin') {
    const id = 'dxf-' + Date.now()
    transfers.set(id, { name: payload.filename, size: payload.bytes, document: exportDocument || state.selected_id, chunks: [], received: 0 })
    return { transfer_id: id }
  }
  const transfer = transfers.get(payload.transfer_id)
  if (!transfer) throw new Error('DXF 保存任务不存在')
  if (action === 'cad.exportDxf.abort') { transfers.delete(payload.transfer_id); return {} }
  if (action === 'cad.exportDxf.chunk') {
    const raw = atob(payload.base64)
    const bytes = Uint8Array.from(raw, char => char.charCodeAt(0))
    transfer.received += bytes.length
    if (transfer.received > transfer.size) throw new Error('DXF 文件长度不一致')
    transfer.chunks.push(bytes)
    return { received_bytes: transfer.received }
  }
  if (action === 'cad.exportDxf.finish') {
    if (transfer.received !== transfer.size) throw new Error('DXF 文件尚未完整生成')
    const blob = new Blob(transfer.chunks, { type: 'application/dxf' })
    const url = download(blob, transfer.name)
    if (dxfResult) { URL.revokeObjectURL(dxfResult.url); downloads.delete(dxfResult.url) }
    dxfResult = { url, document: transfer.document, blob }
    dxfLink.href = url; dxfLink.download = transfer.name
    transfers.delete(payload.transfer_id)
    state.export = { state: 'completed', filename: transfer.name }
    setTimeout(publish, 0)
    return { generated: true, document_id: transfer.document }
  }
  throw new Error('图纸操作暂不可用：' + action)
}

picker.accept = '.PcbDoc,.SchDoc,.dwg,.dxf,.zip,.pdf,.xlsx,.xlsm,.xls,.csv,.tsv,.stl,.stp,.step,.igs,.iges,.ptwave,.json'
picker.addEventListener('change', () => importFiles(Array.from(picker.files)))
document.addEventListener('click', event => {
  const close = event.target.closest('[data-close-dialog]')
  if (close) close.closest('dialog')?.close()
})
document.addEventListener('keydown', event => {
  if(event.defaultPrevented || event.isComposing) return
  if (event.key === 'Escape' && !document.querySelector('dialog[open]')) {
    if (window.CadUI.isEditing?.()) return
    if (state.fullscreen) beginFullscreen(false)
    else window.CadUI.back()
  }
})
document.addEventListener('dragenter', event => {
  if (!Array.from(event.dataTransfer?.types || []).includes('Files')) return
  event.preventDefault(); dragDepth++; dropTarget.hidden = false
})
document.addEventListener('dragover', event => {
  if (Array.from(event.dataTransfer?.types || []).includes('Files')) event.preventDefault()
})
document.addEventListener('dragleave', () => { if (--dragDepth <= 0) { dragDepth = 0; dropTarget.hidden = true } })
document.addEventListener('drop', event => {
  event.preventDefault(); dragDepth = 0; dropTarget.hidden = true
  const files=Array.from(event.dataTransfer?.files || [])
  if (files.some(f=>/\.(prjpcb|prjsch|libpkg)$/i.test(f.name)) && window.mac?.openProjectFiles?.(files)) return
  importFiles(files)
})
window.addEventListener('pagehide', event => {
  if (state.fullscreen) beginFullscreen(false)
  if (event.persisted) return
  disposed = true; clearTimeout(toastTimer); window.CadUI.leave()
  removeUnloadGuard()
  editedExports.dispose(); archives.dispose(); pdf.dispose(); library.close(); transfers.clear()
  for (const url of downloads) URL.revokeObjectURL(url)
})
fillIcons()
window.CadUI.init({ send, request, toast,
  readDocument: (doc, signal) => {
    if (signal?.aborted) return Promise.reject(new DOMException('Aborted', 'AbortError'))
    return library.getBytes(doc.id)
  },
  pdfPageURL: (id, page, width) => pdf.pageURL(id, page, width),
})
desktop = setupDesktop({ state, library, refresh, toast, fail, deliverDownload, importFiles, send })
if (visible) window.CadUI.enter()
refresh().catch(fail)
window.parent.postMessage({ type: 'powertest.drawings.ready' }, location.origin)
