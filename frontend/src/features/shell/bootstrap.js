import { createChunkRecovery } from './chunkRecovery.js'

// Bootstrap owns router callbacks and old-PWA cleanup, never the shared channel.
export function createShellBootstrap({ router, getShared, navigator = globalThis.navigator, ...options }) {
  let started = false, disposed = false, recovery = null
  function start() {
    if (started || disposed) return
    started = true
    if (navigator && 'serviceWorker' in navigator) {
      navigator.serviceWorker.getRegistrations().then(registrations => {
        if (!disposed) for (const registration of registrations) registration.unregister()
      }).catch(() => {})
    }
    // Keep the existing snapshot/SSE singleton initialization order.
    // Share form parameters and task state, never the user's navigation.
    // In particular, ignore persisted/legacy `route` values from older clients.
    getShared()
    recovery = createChunkRecovery({ router, ...options })
    recovery.start()
  }
  function mounted() {
    if (!disposed) recovery?.mounted()
  }
  function dispose() {
    if (disposed) return
    disposed = true
    recovery?.dispose()
  }
  return { start, mounted, dispose }
}
