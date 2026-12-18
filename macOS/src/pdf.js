/** Local PDF pages for the drawings iframe; original files never leave the browser. */
let libraryPromise

async function defaultLibrary() {
  if (!libraryPromise) {
    libraryPromise = Promise.all([
      import('pdfjs-dist/legacy/build/pdf.mjs'),
      Promise.resolve({default:new URL('./pdfjs/legacy/build/pdf.worker.mjs',location.href).href}),
    ]).then(([library, worker]) => {
      library.GlobalWorkerOptions.workerSrc = worker.default
      return library
    }).catch(error => { libraryPromise = null; throw error })
  }
  return libraryPromise
}

function aborted() { return new DOMException('PDF 查看已结束', 'AbortError') }

export function createPdfReader(getBytes, options = {}) {
  const loadLibrary = options.loadLibrary || defaultLibrary
  const createCanvas = options.createCanvas || (() => document.createElement('canvas'))
  const createURL = options.createURL || (blob => URL.createObjectURL(blob))
  const revokeURL = options.revokeURL || (url => URL.revokeObjectURL(url))
  const toBlob = options.toBlob || (canvas => new Promise((resolve, reject) => {
    canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error('PDF 页面图像未能生成')), 'image/png')
  }))
  const documents = new Map()
  const urls = new Set()
  let disposed = false, renderNumber = 0, rendering = null

  async function documentFor(id) {
    if (disposed) throw aborted()
    id = String(id)
    const existing = documents.get(id)
    if (existing) { documents.delete(id); documents.set(id, existing); return existing.promise }
    const entry = {task: null, pdf: null, promise: null}
    entry.promise = (async () => {
      const [library, original] = await Promise.all([loadLibrary(), getBytes(id)])
      if (disposed || documents.get(id) !== entry) throw aborted()
      const buffer = original instanceof Blob ? await original.arrayBuffer() : original
      if (disposed || documents.get(id) !== entry) throw aborted()
      // PDF.js transfers its data to the worker; keep the library's stored bytes intact.
      const data = buffer instanceof ArrayBuffer ? new Uint8Array(buffer.slice(0)) : new Uint8Array(buffer).slice()
      const base = options.assetsBase || new URL('./pdfjs/', location.href).href
      entry.task = library.getDocument({data, cMapUrl: new URL('cmaps/', base).href,
        cMapPacked: true, standardFontDataUrl: new URL('standard_fonts/', base).href,
        wasmUrl: new URL('wasm/', base).href, iccUrl: new URL('iccs/', base).href,
        isEvalSupported: false, enableXfa: false})
      entry.pdf = await entry.task.promise
      if (disposed || documents.get(id) !== entry) { await entry.task.destroy(); throw aborted() }
      return entry.pdf
    })().catch(error => {
      if (documents.get(id) === entry) documents.delete(id)
      if (entry.task) Promise.resolve(entry.task.destroy()).catch(() => {})
      throw error
    })
    documents.set(id, entry)
    while (documents.size > 2) {
      const oldest = documents.keys().next().value
      const removed = documents.get(oldest); documents.delete(oldest)
      if (removed.task) Promise.resolve(removed.task.destroy()).catch(() => {})
    }
    return entry.promise
  }

  async function info(id) {
    const pdf = await documentFor(id), page = await pdf.getPage(1)
    try {
      if (disposed) throw aborted()
      const viewport = page.getViewport({scale: 1})
      return {pages: pdf.numPages, width: viewport.width, height: viewport.height}
    } finally { page.cleanup() }
  }

  async function pageURL(id, index, width) {
    if (!Number.isInteger(index) || index < 0) throw new Error('PDF 页码无效')
    if (!Number.isFinite(width) || width <= 0) throw new Error('PDF 页面宽度无效')
    const number = ++renderNumber
    if (rendering) rendering.cancel()
    const pdf = await documentFor(id)
    if (index >= pdf.numPages) throw new Error('PDF 页码超出范围')
    if (disposed || number !== renderNumber) throw aborted()
    const page = await pdf.getPage(index + 1), canvas = createCanvas()
    let task
    try {
      if (disposed || number !== renderNumber) throw aborted()
      const natural = page.getViewport({scale: 1})
      const scale = Math.min(Math.min(2048, Math.max(320, width)) / natural.width,
        Math.sqrt(16 * 1024 * 1024 / (natural.width * natural.height)))
      const viewport = page.getViewport({scale})
      canvas.width = Math.ceil(viewport.width); canvas.height = Math.ceil(viewport.height)
      task = page.render({canvasContext: canvas.getContext('2d'), canvas, viewport, background: 'rgb(255,255,255)'})
      rendering = task
      await task.promise
      const blob = await toBlob(canvas)
      if (disposed || number !== renderNumber) throw aborted()
      const url = createURL(blob)
      urls.add(url)
      while (urls.size > 4) { const oldest = urls.values().next().value; urls.delete(oldest); revokeURL(oldest) }
      return url
    } finally {
      if (rendering === task) rendering = null
      page.cleanup(); canvas.width = canvas.height = 0
    }
  }

  function dispose() {
    if (disposed) return
    disposed = true; ++renderNumber
    if (rendering) rendering.cancel()
    rendering = null
    for (const entry of documents.values()) if (entry.task) Promise.resolve(entry.task.destroy()).catch(() => {})
    documents.clear()
    for (const url of urls) revokeURL(url)
    urls.clear()
  }

  return {info, pageURL, dispose}
}
