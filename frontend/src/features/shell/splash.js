import { ref } from 'vue'
import { useShellResource } from './lifecycle.js'

export function createSplash({ timers = globalThis } = {}) {
  const splashVisible = ref(true), splashFading = ref(false)
  let started = false, disposed = false, fadeTimer = null, hideTimer = null
  function start() {
    if (started || disposed) return
    started = true
    fadeTimer = timers.setTimeout(() => {
      fadeTimer = null
      if (disposed) return
      splashFading.value = true
      hideTimer = timers.setTimeout(() => {
        hideTimer = null
        if (!disposed) splashVisible.value = false
      }, 400)
    }, 300)
  }
  function dispose() {
    disposed = true
    if (fadeTimer !== null) timers.clearTimeout(fadeTimer)
    if (hideTimer !== null) timers.clearTimeout(hideTimer)
    fadeTimer = hideTimer = null
  }
  return { splashVisible, splashFading, start, dispose }
}

export function useSplash(options) {
  return useShellResource(createSplash(options))
}
