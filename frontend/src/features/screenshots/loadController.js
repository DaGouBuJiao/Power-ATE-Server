import { bustScreenshotCache } from './path.js'

let instanceNumber = 0
export const SCREENSHOT_RETRY_DELAYS = Object.freeze([500, 1000, 2000, 3000, 4000])

/** An image event belongs to one source generation and one request, never a later image. */
export function createScreenshotLoadController({
  onChange = () => {}, now = () => Date.now(),
  schedule = (fn, delay) => globalThis.setTimeout(fn, delay),
  cancel = timer => globalThis.clearTimeout(timer),
  retryDelays = SCREENSHOT_RETRY_DELAYS, budgetMs = 15000, attemptTimeoutMs = 4000,
} = {}) {
  const instance = ++instanceNumber
  let generation = 0, source = '', attempt = 0, deadline = 0, disposed = false
  let state = { status: 'empty', request: null, attempts: 0 }
  const timers = new Set()

  function publish(status, request = null) {
    state = { status, request, attempts: attempt }
    onChange(state)
  }
  function removeTimer(timer) { cancel(timer); timers.delete(timer) }
  function cancelTimers() { for (const timer of timers) cancel(timer); timers.clear() }
  function later(fn, delay) {
    const timer = schedule(() => { timers.delete(timer); fn() }, delay)
    timers.add(timer)
    return timer
  }
  function begin(forceCacheBust) {
    if (disposed || !source) return
    if (now() >= deadline) { publish('failed'); return }
    const ownGeneration = generation
    const number = ++attempt
    const key = `${instance}-${ownGeneration}-${number}`
    let settled = false, timeout
    const current = () => !disposed && !settled && generation === ownGeneration && state.request?.key === key
    const ready = () => {
      if (!current()) return
      settled = true
      removeTimer(timeout)
      publish('ready', state.request)
    }
    const failed = () => {
      if (!current()) return
      settled = true
      removeTimer(timeout)
      const delay = retryDelays[number - 1]
      if (delay != null && now() + delay < deadline) {
        publish('retrying')
        later(() => { if (!disposed && generation === ownGeneration) begin(true) }, delay)
      } else publish('failed')
    }
    const url = forceCacheBust ? bustScreenshotCache(source, `${key}-${now()}`) : source
    timeout = later(failed, Math.min(attemptTimeoutMs, deadline - now()))
    publish('loading', { key, url, onLoad: ready, onError: failed })
  }
  function restart(value, forceCacheBust) {
    if (disposed) return
    ++generation
    cancelTimers()
    source = typeof value === 'string' ? value : ''
    attempt = 0
    deadline = now() + budgetMs
    if (source) begin(forceCacheBust)
    else publish('empty')
  }
  return {
    setSource: value => restart(value, false),
    retry: () => restart(source, true),
    clear: () => restart('', false),
    getState: () => state,
    dispose() { disposed = true; ++generation; cancelTimers(); state = { status: 'empty', request: null, attempts: 0 } },
  }
}
