import { ref } from 'vue'
import { useShellResource } from './lifecycle.js'

export function createStatusIndicators({ tick, timers = globalThis,
  animation = globalThis, now = () => new Date(), host = globalThis.window?.location?.host || 'localhost' }) {
  const clock = ref(''), serverHost = ref(host), fps = ref(0), fpsVisible = ref(false)
  let active = false, disposed = false
  let clockTimer = null, rafId = null, frames = 0, lastTime = 0

  function updateClock() {
    if (!active) return
    tick()
    const d = now()
    clock.value = [d.getHours(), d.getMinutes(), d.getSeconds()].map(n => String(n).padStart(2, '0')).join(':')
  }
  function updateFps(timestamp) {
    if (!active) return
    frames++
    if (!lastTime) lastTime = timestamp
    if (timestamp - lastTime >= 1000) {
      fps.value = Math.round(frames * 1000 / (timestamp - lastTime))
      frames = 0
      lastTime = timestamp
    }
    rafId = animation.requestAnimationFrame(updateFps)
  }
  function start() {
    if (active || disposed) return
    active = true
    rafId = animation.requestAnimationFrame(updateFps)
    updateClock()
    clockTimer = timers.setInterval(updateClock, 1000)
  }
  function dispose() {
    if (disposed) return
    disposed = true
    active = false
    if (clockTimer !== null) timers.clearInterval(clockTimer)
    if (rafId !== null) animation.cancelAnimationFrame(rafId)
    clockTimer = rafId = null
  }
  return { clock, serverHost, fps, fpsVisible, start, dispose }
}

export function useStatusIndicators(options) {
  return useShellResource(createStatusIndicators(options))
}
