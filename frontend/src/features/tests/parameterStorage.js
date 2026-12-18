/** Each pending snapshot is bound to its own storage key and namespace. */
export function createParameterStorage(key, { namespace = null, storage = globalThis.localStorage, delay = 500, onError = () => {} } = {}) {
  let timer = null, pending = null
  function read(fallback = null) { try { return JSON.parse(storage.getItem(key) || 'null') ?? fallback } catch { return fallback } }
  function load() { const value = read(); return namespace ? value?.[namespace] || null : value }
  function flush() {
    if (timer) clearTimeout(timer)
    timer = null
    if (!pending) return
    try {
      if (namespace) { const saved = read({}); const root = saved && !Array.isArray(saved) && typeof saved === 'object' ? saved : {}; root[namespace] = pending; storage.setItem(key, JSON.stringify(root)) }
      else storage.setItem(key, JSON.stringify(pending))
      pending = null; return true
    } catch (error) { onError(error); return false }
  }
  function save(value) { pending = JSON.parse(JSON.stringify(value)); if (timer) clearTimeout(timer); timer = setTimeout(flush, delay) }
  function cancel() { if (timer) clearTimeout(timer); timer = null; pending = null }
  return { load, save, flush, cancel }
}
