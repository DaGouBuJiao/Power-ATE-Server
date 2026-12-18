import { onMounted, onUnmounted, watch } from 'vue'
import { useAPI } from '../../composables/useAPI.js'
import { useSSE } from '../../composables/useSSE.js'
import { useDeviceStore } from '../../stores/device.js'
import { useTestStore } from '../../stores/test.js'
import { matchesTask } from './taskModel.js'
import { energyProgressSnapshot } from './energyEfficiency/progressSnapshot.js'

/** One application subscription owns task state; views only own presentation. */
export function useTaskEvents() {
  const store = useTestStore(), devices = useDeviceStore()
  const { get } = useAPI(), { onMessage } = useSSE()
  const off = []
  let clearTimer = null, snapshotGeneration = 0
  let loadingEnergyProgress = null
  async function refreshEnergyProgress() {
    const { id, type } = store.task
    if (!store.running || type !== 'energy_efficiency' || !id || String(id).startsWith('local-')) return
    if (loadingEnergyProgress?.id === id) return
    const request = { id }
    loadingEnergyProgress = request
    try {
      const response = await get('/api/energy_efficiency/records')
      if (loadingEnergyProgress !== request || !store.running || store.task.id !== id || store.task.type !== type) return
      const snapshot = energyProgressSnapshot(response, id)
      if (!snapshot) return
      const { current, total } = store.progressCounts
      if (!total || (total === snapshot.total && snapshot.current > current)) store.updateProgress(snapshot)
    } catch { /* Live progress remains available over SSE. */ }
    finally { if (loadingEnergyProgress === request) loadingEnergyProgress = null }
  }
  watch([() => store.task.id, () => store.task.type, () => store.running], refreshEnergyProgress)
  async function refresh() {
    const generation = ++snapshotGeneration, task = store.task
    try {
      const data = await get('/api/status')
      if (!data || generation !== snapshotGeneration) return
      // A GET issued before a start or newer SSE must not overwrite that task.
      if (store.task === task) store.applyStatus(data)
      refreshEnergyProgress()
      devices.updateModels(data.device_models)
      for (const [name, connected] of Object.entries(data.devices || {})) devices.updateStatus(name, connected)
      if (data.pd_connected !== undefined) devices.updateStatus('KM003C', data.pd_connected)
      if (data.scope_connected !== undefined) devices.updateStatus('Scope', data.scope_connected)
    } catch { /* SSE and heartbeat retain the visible connection state. */ }
  }
  off.push(onMessage('test_status', data => { if (data) store.applyStatus(data) }))
  off.push(onMessage('progress', data => { if (data && matchesTask(data, store.task)) store.updateProgress(data) }))
  off.push(onMessage('done', data => {
    if (!data || !store.complete(data)) return
    const taskId = store.task.id
    if (clearTimer) clearTimeout(clearTimer)
    clearTimer = setTimeout(() => { if (!store.running && store.task.id === taskId) store.updateProgress({}) }, 1500)
  }))
  off.push(onMessage('__open__', refresh), onMessage('stale', refresh))
  const onVisible = () => { if (document.visibilityState === 'visible') refresh() }
  onMounted(() => { refresh(); document.addEventListener('visibilitychange', onVisible) })
  onUnmounted(() => { snapshotGeneration++; loadingEnergyProgress = null; off.forEach(fn => fn()); if (clearTimer) clearTimeout(clearTimer); document.removeEventListener('visibilitychange', onVisible) })
  return { refresh }
}
