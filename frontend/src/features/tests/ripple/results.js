import { computed, ref, watch } from 'vue'
import { upsertTestRecord } from '../../../utils/testRecords.js'
import { createScreenshotRecordSync } from '../../screenshots/recordSync.js'
import { orderedRecordRows } from '../recordOrder.js'

/** Keep history isolated from authoritative current records and incoming SSE. */
export function createWaveResults({ records, configuration, screenshotModal, receive, kind = 'ripple', readTaskId = () => null, isActive = () => true, showToast = () => {} }) {
  const historyBackup = ref(null)
  const history = ref(null), currentPage = ref(1), pageSize = 10
  const displayRecords = computed(() => history.value ?? records.value)
  const displayRows = computed(() => orderedRecordRows(displayRecords.value, { kind }))
  const totalPages = computed(() => Math.max(1, Math.ceil(displayRecords.value.length / pageSize)))
  const pagedRows = computed(() => displayRows.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))
  const pagedRecords = computed(() => pagedRows.value.map(row => row.record))
  const stopPageWatch = watch(totalPages, pages => { currentPage.value = Math.min(currentPage.value, pages) })
  const modalSync = screenshotModal ? createScreenshotRecordSync({ screenshotModal, readRecords: () => displayRecords.value,
    readTaskId, readScope: () => history.value, isActive }) : null
  let formBeforeHistory = null
  function addRecord(record) {
    if (!isActive() || !record || typeof record !== 'object') return false
    return (receive ? receive({ ...record }) : upsertTestRecord(records.value, { ...record })).changed
  }
  function onLoad(rows) { if (isActive()) { records.value = rows.map(row => ({ ...row })); return true }; return false }
  function loadBackupRecords(rows, params = {}, backupFile = null) {
    if (!isActive() || !Array.isArray(rows)) return
    if (formBeforeHistory === null) formBeforeHistory = configuration.capture()
    configuration.startPreview()
    configuration.withoutPublish(() => configuration.applyLocal(formBeforeHistory))
    configuration.applyBackup(params)
    historyBackup.value = backupFile
    history.value = rows.map(row => ({ ...row })); currentPage.value = 1
    showToast('已载入历史记录；XLSX 导出使用所选历史备份', 'info')
  }
  function restoreBackupRecords() {
    if (formBeforeHistory !== null) configuration.applyLocal(formBeforeHistory)
    configuration.finishPreview()
    formBeforeHistory = null; historyBackup.value = null; history.value = null; currentPage.value = 1
  }
  function dispose() { stopPageWatch(); modalSync?.dispose(); historyBackup.value = null; history.value = null; formBeforeHistory = null }
  return { historyBackup, displayRecords, displayRows, currentPage, pageSize, totalPages, pagedRows, pagedRecords, viewingHistory: computed(() => history.value !== null), addRecord, onLoad,
    loadBackupRecords, restoreBackupRecords, dispose }
}
