import { ref, watch, getCurrentInstance, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAPI } from '../../composables/useAPI.js'
import { useTestStore } from '../../stores/test.js'
import { getTestDefinition } from './registry.js'
import { upsertTestRecord } from '../../utils/testRecords.js'
import { useToast } from '../../composables/useToast.js'
import { useSSE } from '../../composables/useSSE.js'
import { canonicalTestType } from './registry.js'
export function useTestRecords(type, options = {}) {
  const definition = getTestDefinition(type)
  const records = options.records || ref([])
  const loading = ref(false), clearing = ref(false), error = ref(''), warning = ref('')
  const { get, post } = useAPI()
  const store = useTestStore()
  const { showToast } = useToast()
  if (getCurrentInstance()) {
    const route = useRoute()
    watch([() => records.value.length, () => route.meta.canonicalTestType], ([count, current]) => {
      if (current === definition.type) store.setRecordCount(count)
    }, { immediate: true })
  }
  let generation = 0, disposed = false, liveSequence = 0, liveTaskId = store.task.id
  const liveRows = new Map()
  const active = () => !disposed && (!options.isActive || options.isActive())
  function dispose() { disposed = true; generation++; liveRows.clear() }
  if (getCurrentInstance()) onUnmounted(dispose)
  function resetLocal() {
    if (!active()) return false
    generation++; liveRows.clear(); loading.value = false; records.value = []; options.onReset?.(); return true
  }
  function receive(record) {
    if (!active()) return { changed: false, replaced: false }
    const result = upsertTestRecord(records.value, record)
    if (result.changed) {
      if (liveTaskId !== store.task.id) { liveRows.clear(); liveTaskId = store.task.id }
      liveRows.set(String(record.n), { sequence: ++liveSequence, record: { ...record } })
      if (liveRows.size > 10000) liveRows.delete(liveRows.keys().next().value)
    }
    return result
  }
  async function load() {
    // A refresh cannot invalidate an in-flight committed clear or revive its old snapshot.
    if (!active() || clearing.value) return false
    const current = ++generation, taskId = store.task.id
    const startedSequence = liveSequence
    loading.value = true; error.value = ''
    try {
      const response = await get(definition.recordsApi)
      if (!active() || current !== generation || taskId !== store.task.id) return false
      const rows = [...(Array.isArray(response) ? response : response.records || [])]
      // Only actual receive() events can supersede a snapshot; local projections cannot.
      const recent = [...liveRows.values()].filter(entry => entry.sequence > startedSequence)
      for (const { record: row } of recent) {
        const index = rows.findIndex(value => String(value.n) === String(row.n))
        if (index < 0) rows.push(row)
        else rows[index] = { ...rows[index], ...row }
      }
      if (options.onLoad) options.onLoad(rows)
      else records.value = rows
      return true
    } catch (failure) { if (active() && current === generation) error.value = '记录加载失败: ' + failure.message; return false }
    finally { if (active() && current === generation) loading.value = false }
  }
  async function clear() {
    if (!active() || clearing.value) return false
    if (store.running) { error.value = '测试运行或收尾中，不能清空记录'; return false }
    const taskId = store.task.id, current = ++generation
    clearing.value = true; loading.value = false; error.value = ''; warning.value = ''
    try {
      const response = await post(definition.clearApi, {})
      if (response?.ok !== true) throw new Error(response?.error || '清空请求未被接受')
      const backupWarning = typeof response.warning === 'string' ? response.warning
        : response.backup_saved === false ? '记录已清空，但备份未保存；请勿重复提交本次操作' : ''
      const visibleCommit = active() && current === generation && taskId === store.task.id
      if (backupWarning) {
        // Memory commit succeeded. Never turn a durability warning into a replayable failure.
        try {
          if (options.onWarning && visibleCommit) options.onWarning(backupWarning)
          else showToast(backupWarning, 'warning', 0)
        } catch { /* A feedback sink cannot change a committed mutation's result. */ }
      }
      if (!visibleCommit) return false
      try { resetLocal() } catch (failure) {
        error.value = '记录已清空，但页面更新失败: ' + failure.message
      }
      warning.value = backupWarning; return true
    } catch (failure) { if (active() && taskId === store.task.id) error.value = '清空失败: ' + failure.message; return false }
    finally { if (active()) clearing.value = false }
  }
  if (getCurrentInstance()) {
    const { onMessage } = useSSE()
    const offRecordsSync = onMessage('records_sync', data => {
      if (canonicalTestType(data?.test_type) === definition.type) return load()
    })
    onUnmounted(offRecordsSync)
  }
  return { records, loading, clearing, error, warning, receive, resetLocal, load, clear, dispose }
}
