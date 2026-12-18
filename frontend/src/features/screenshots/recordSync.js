import { watch } from 'vue'

/** Bind a preview to the task and record source in which the user opened it.
 * Persisted rows may omit task_id even though their live SSE retry includes it.
 */
export function createScreenshotRecordSync({ screenshotModal, readRecords, readTaskId = () => null, readScope = () => null, isActive = () => true }) {
  let closed = false, openedTask = null, openedScope = null
  const stopOpen = watch(() => screenshotModal.value.show ? screenshotModal.value.record : null, record => {
    if (closed || !isActive() || !record) return
    openedTask = readTaskId(); openedScope = readScope()
  }, { immediate: true, flush: 'sync' })
  const stopRows = watch(readRecords, rows => {
    if (closed || !isActive() || !screenshotModal.value.show || openedTask !== readTaskId() || openedScope !== readScope()) return
    const previous = screenshotModal.value.record
    if (!previous || previous.n == null || previous.cycle_view || !Array.isArray(rows)) return
    // Ordinary repeated n values are retained. Keep the exact selected row until
    // an explicit retry or authoritative snapshot has actually replaced it.
    if (rows.includes(previous)) return
    const replacement = rows.find(row => {
      if (!row || String(row.n) !== String(previous.n)) return false
      if (previous.case_id && row.case_id !== previous.case_id) return false
      if (previous.task_id && row.task_id && previous.task_id !== row.task_id) return false
      return !row.task_id || !openedTask || row.task_id === openedTask
    })
    if (replacement && replacement !== previous) screenshotModal.value = { ...screenshotModal.value, record: replacement }
  }, { deep: true })
  return { dispose() { if (closed) return; closed = true; stopOpen(); stopRows() } }
}
