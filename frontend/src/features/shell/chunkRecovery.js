const CHUNK_FAILURE = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module/i

export function createChunkRecovery({ router, document = globalThis.document,
  storage = globalThis.localStorage, session = globalThis.sessionStorage,
  location = globalThis.location, fetch = (...args) => globalThis.fetch(...args),
  timers = globalThis, now = () => Date.now(), Abort = globalThis.AbortController }) {
  let active = false, disposed = false, lastTarget = '', generation = 0
  let retryUsed = false, retrying = false, retryTimer = null, resetTimer = null
  let offBefore = null, offError = null
  const probes = new Set()

  function cancelPending() {
    if (retryTimer !== null) timers.clearTimeout(retryTimer)
    retryTimer = null
    for (const probe of probes) probe.abort()
    probes.clear()
  }
  function logFailure(message, missing) {
    try {
      const entries = JSON.parse(storage.getItem('chunk_fail_log') || '[]')
      entries.push({ t: now(), missing, msg: String(message).slice(0, 200) })
      storage.setItem('chunk_fail_log', JSON.stringify(entries.slice(-20)))
    } catch { /* diagnostics must not interfere with navigation */ }
  }
  function beforeNavigation(to) {
    if (!active) return true
    if (!(retrying && to.fullPath === lastTarget)) {
      generation++
      retryUsed = false
      cancelPending()
    }
    lastTarget = to.fullPath
    return true
  }
  async function onError(error, to) {
    if (!active || (to?.fullPath && to.fullPath !== lastTarget)) return
    const message = error && (error.message || String(error))
    if (!CHUNK_FAILURE.test(message || '')) return
    if (document.visibilityState !== 'visible') {
      logFailure(message, null)
      return
    }
    const ownerGeneration = generation
    let missing = false
    const url = message.match(/https?:\/\/\S+/)?.[0]
    if (url) {
      const probe = new Abort()
      probes.add(probe)
      try {
        const response = await fetch(url, { method: 'GET', cache: 'no-store', signal: probe.signal })
        missing = response.status === 404
      } catch { missing = false }
      finally { probes.delete(probe) }
    }
    if (!active || ownerGeneration !== generation) return
    logFailure(message, missing)
    if (missing) {
      // Only a confirmed removed chunk may reload, once per session marker.
      if (!session.getItem('chunk_reload')) {
        session.setItem('chunk_reload', '1')
        location.reload()
      }
      return
    }
    if (retryUsed) return
    retryUsed = true
    const target = lastTarget
    retryTimer = timers.setTimeout(() => {
      retryTimer = null
      if (!active || ownerGeneration !== generation || !target || target === router.currentRoute.value.path) return
      retrying = true
      Promise.resolve(router.push(target)).catch(() => {}).finally(() => { retrying = false })
    }, 1200)
  }
  function start() {
    if (active || disposed) return
    active = true
    offBefore = router.beforeEach(beforeNavigation)
    offError = router.onError(onError)
  }
  function mounted() {
    if (!active || resetTimer !== null) return
    resetTimer = timers.setTimeout(() => {
      resetTimer = null
      if (active) session.removeItem('chunk_reload')
    }, 3000)
  }
  function dispose() {
    if (disposed) return
    disposed = true
    active = false
    cancelPending()
    if (resetTimer !== null) timers.clearTimeout(resetTimer)
    resetTimer = null
    offBefore?.()
    offError?.()
  }
  return { start, mounted, dispose }
}
