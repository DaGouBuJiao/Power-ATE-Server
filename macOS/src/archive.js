import {normalizeArchivePath} from './archive-worker.js'

/** One lazy extraction worker. Closing the workspace terminates pending work. */
export function createArchiveReader({library, workerFactory = () => new Worker(new URL('./archive-worker.js', import.meta.url), {type: 'module'})}) {
  let worker = null, nextId = 0, disposed = false, generation = 0
  const pending = new Map()

  function cancel() {
    generation++
    if (worker) worker.terminate()
    worker = null
    for (const request of pending.values()) request.reject(new DOMException('文件读取已取消', 'AbortError'))
    pending.clear()
  }

  function ensureWorker() {
    if (disposed) throw new Error('压缩包查看器已关闭')
    if (worker) return worker
    worker = workerFactory()
    const instance = worker
    worker.onmessage = event => {
      if (instance !== worker) return
      const {requestId, ok, value, error} = event.data || {}, request = pending.get(requestId)
      if (!request) return
      pending.delete(requestId)
      if (ok) request.resolve(value)
      else request.reject(new Error(error || '压缩包未能读取'))
    }
    worker.onerror = event => {
      if (instance !== worker) return
      const error = new Error(event.message || '压缩包解析组件未能加载，请刷新后重试')
      for (const request of pending.values()) request.reject(error)
      pending.clear(); instance.terminate(); worker = null
    }
    return worker
  }

  async function request(action, id, path) {
    const token = generation
    const doc = await library.get(id)
    if (doc.kind !== 'archive') throw new Error('请选择工程、元件库或 ZIP 压缩包')
    const blob = await library.getBlob(id)
    const companions = await library.getCompanions?.(id)
    if (generation !== token) throw new DOMException('文件读取已取消', 'AbortError')
    const instance = ensureWorker(), requestId = ++nextId
    return new Promise((resolve, reject) => {
      pending.set(requestId, {resolve, reject})
      try { instance.postMessage({requestId, action, id: String(id), blob, format:doc.format, companions, path: normalizeArchivePath(path)}) }
      catch (error) { pending.delete(requestId); reject(error) }
    })
  }

  async function open(id, path) {
    const token = generation
    path = normalizeArchivePath(path)
    const existing = (await library.list()).find(doc => doc.archive_parent === String(id) && doc.archive_path === path)
    if (generation !== token || disposed) throw new DOMException('文件读取已取消', 'AbortError')
    if (existing) return existing
    const member = await request('open', id, path)
    if (generation !== token) throw new DOMException('文件读取已取消', 'AbortError')
    return library.add(new Blob([member.bytes]), {name: member.name, preview:!!member.preview, archive_parent: id, archive_path: path})
  }

  return {list: (id, path = '') => request('list', id, path), open, cancel,
    dispose() { disposed = true; cancel() }}
}
