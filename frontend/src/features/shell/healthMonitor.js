/** Measure the complete HTTP health request, independently of the SSE channel. */
export function createHealthMonitor({
  client, onSample, onFailure,
  now = () => performance.now(),
  setIntervalFn = setInterval, clearIntervalFn = clearInterval,
  interval = 15000,
}) {
  let active = false
  let timer = null
  let inFlight = null

  async function check() {
    if (!active || inFlight) return
    const controller = new AbortController()
    inFlight = controller
    const started = now()
    try {
      const data = await client.get('/api/health', { signal: controller.signal, cache: 'no-store' })
      if (!active || inFlight !== controller || controller.signal.aborted) return
      const elapsed = Math.max(0, Math.round(now() - started))
      if (!data?.ok) throw new Error('健康检查未通过')
      onSample(data, elapsed)
    } catch (error) {
      if (active && inFlight === controller && !controller.signal.aborted) onFailure(error)
    } finally {
      if (inFlight === controller) inFlight = null
    }
  }

  function start() {
    if (active) return
    active = true
    void check()
    timer = setIntervalFn(check, interval)
  }

  function stop() {
    active = false
    if (timer !== null) clearIntervalFn(timer)
    timer = null
    inFlight?.abort()
    inFlight = null
  }

  return { start, stop }
}
