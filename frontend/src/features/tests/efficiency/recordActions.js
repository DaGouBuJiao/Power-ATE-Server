import { ref } from 'vue'
import { efficiencyNumber } from '../efficiencyPresentation.js'
import { orderedRecordRows } from '../recordOrder.js'
import { isEfficiencyNoLoad, efficiencyNoLoadDisplayRecord } from '../../../utils/efficiencyNoLoad.js'

const numericFields = ['n', 'ac_v', 'ac_f', 'pd_v', 'eff', 'pin', 'vout', 'iout', 'pout', 'cur', 'thd', 'pf']
const eventFields = new Set(['task_id', 'task_type', 'record_type'])
const clone = value => JSON.parse(JSON.stringify(value))

// Normalize UI numbers and remove only the top-level SSE envelope. Timestamp
// and every persisted measurement/quality field still participate in identity.
export function efficiencyRecordIdentity(row) {
  const normalized = { ...row }
  for (const field of eventFields) delete normalized[field]
  for (const field of numericFields) {
    const value = normalized[field]
    normalized[field] = efficiencyNumber(value)
  }
  function ordered(value) {
    if (Array.isArray(value)) return value.map(ordered)
    if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().filter(key => value[key] !== undefined).map(key => [key, ordered(value[key])]))
    return value
  }
  return JSON.stringify(ordered(normalized))
}

export function efficiencyRecordIndices(observed, raw) {
  const indices = observed.map(row => {
    const identity = efficiencyRecordIdentity(row)
    const matches = raw.flatMap((value, index) => efficiencyRecordIdentity(value) === identity ? [index] : [])
    if (matches.length !== 1) throw new Error('记录已变化或正在预览历史备份，请刷新当前记录后重试')
    return matches[0]
  })
  if (new Set(indices).size !== indices.length) throw new Error('所选记录存在重复，未修改服务器数据')
  return indices
}

/** Serialized revision-checked writes; pending deletion is only a local overlay. */
export function createEfficiencyRecordActions({ confirm, records, replaceRecords, showToast, get, post, copyTextToClipboard, selectedIds, allSelected, pagedRecords, statusMsg, readDisplayRows = () => orderedRecordRows(records.value), isBusy = () => false, readTaskId = () => null, timers = globalThis }) {
  const ctxMenu = ref({ visible: false, x: 0, y: 0, row: null })
  const undoToast = ref({ visible: false, text: '', records: [] })
  let pending = null, undoTimer = null, disposed = false, queue = Promise.resolve()
  let queuedRefresh = null
  let liveGeneration = 0, liveTaskId = readTaskId()
  const liveUpdates = new Map()

  function visibleNumber(row, supplied) {
    if (Number.isInteger(supplied) && supplied > 0) return supplied
    const identity = efficiencyRecordIdentity(row)
    return readDisplayRows().find(entry => entry.record === row || efficiencyRecordIdentity(entry.record) === identity)?.ordinal
  }
  const recordLabel = (row, number) => number == null ? '记录 ID #' + row.n : '记录 #' + number

  function noteLiveRecord(row) {
    if (disposed || !row || row.n == null) return
    const taskId = readTaskId()
    if (taskId !== liveTaskId) { liveUpdates.clear(); liveTaskId = taskId }
    liveUpdates.set(String(row.n), { generation: ++liveGeneration, taskId, row: clone(row) })
    if (liveUpdates.size > 10000) liveUpdates.delete(liveUpdates.keys().next().value)
  }

  function clearTimer() { if (undoTimer !== null) timers.clearTimeout(undoTimer); undoTimer = null }
  function enqueue(operation, afterDispose = false, isRefresh = false) {
    // A write admitted between two readers is a barrier, even before it starts.
    if (!isRefresh) queuedRefresh = null
    const result = queue.then(() => disposed && !afterDispose ? false : operation())
    queue = result.catch(() => {})
    return result
  }
  function reportFailure(label, error) {
    const message = label + ': ' + (error?.message || '服务器未接受请求')
    if (!disposed) statusMsg.value = message
    showToast(message, 'error')
    return false
  }
  function reportBackupWarning(result) {
    if (result.backup_saved !== false && !result.warning) return false
    const message = result.warning || '记录已修改，但自动备份未保存；服务重启后可能丢失，请勿重复提交本次操作'
    if (!disposed) statusMsg.value = message
    // A pending deletion accepted before SPA navigation may finish afterwards.
    // The global toast survives navigation; no disposed page refs are revived.
    showToast(message, 'warning', 0)
    return true
  }
  function validateSnapshot(value) {
    if (!value || !Array.isArray(value.records) || !/^[a-f0-9]{64}$/.test(value.revision || '')) throw new Error('服务器未返回可校验的记录快照')
    return value
  }
  function overlay(rows) {
    if (!pending) return rows
    const hidden = new Set(pending.entries.map(entry => efficiencyRecordIdentity(entry.rec)))
    return rows.filter(row => !hidden.has(efficiencyRecordIdentity(row)))
  }
  function acceptRecords(rows) {
    if (disposed) return
    selectedIds.value = new Set()
    replaceRecords(overlay(rows))
  }
  async function readSnapshot() { return validateSnapshot(await get('/api/snapshot')) }
  async function refreshInternal() {
    const taskId = readTaskId()
    const generation = liveGeneration
    const snapshot = await readSnapshot()
    if (disposed || taskId !== readTaskId()) return snapshot
    const rows = snapshot.records.slice()
    // Live points/retries received after this GET started are newer.
    for (const entry of liveUpdates.values()) {
      if (entry.generation <= generation || entry.taskId !== taskId) continue
      const row = entry.row
      const index = rows.findIndex(value => String(value.n) === String(row.n))
      if (index < 0) rows.push(row)
      else rows[index] = row
    }
    acceptRecords(rows)
    return snapshot
  }
  function refresh() {
    if (disposed) return enqueue(() => false, false, true)
    if (queuedRefresh) return queuedRefresh
    const result = enqueue(() => {
      // Merge only the same not-yet-started read. An in-flight GET can contain
      // an older snapshot: later SSE or post-write refreshes need a new GET.
      if (queuedRefresh === result) queuedRefresh = null
      return refreshInternal().catch(error => reportFailure('记录刷新失败', error))
    }, false, true)
    queuedRefresh = result
    return result
  }
  function closeCtxMenu() { if (!disposed) ctxMenu.value.visible = false }
  function onRowContextmenu(event, row, displayNumber) { if (!disposed) ctxMenu.value = { visible: true, x: event.clientX, y: event.clientY, row, displayNumber } }
  function finishPending() {
    pending = null; clearTimer()
    if (!disposed) undoToast.value = { visible: false, text: '', records: [] }
  }
  async function flushPending() {
    if (!pending) return new Map()
    const deletion = pending
    deletion.phase = 'committing'; clearTimer()
    const taskId = deletion.taskId
    try {
      if (isBusy()) throw new Error('测试运行中不能修改记录')
      if (taskId !== readTaskId()) throw new Error('任务已变化，请刷新记录后重试')
      const snapshot = await readSnapshot()
      if (taskId !== readTaskId()) throw new Error('任务已变化，请刷新记录后重试')
      const indices = efficiencyRecordIndices(deletion.entries.map(entry => entry.rec), snapshot.records)
      const response = await post('/api/record/delete', { indices, expected_revision: snapshot.revision })
      if (response?.ok !== true) throw new Error(response?.error || '删除请求未被接受')
      const result = validateSnapshot(response)
      // Our successful deletion renumbers retained rows. Rebase a second
      // queued action using that transaction, never an arbitrary n/index.
      const removed = new Set(indices), retained = snapshot.records.filter((_, index) => !removed.has(index))
      const rebased = new Map(retained.map((row, index) => [efficiencyRecordIdentity(row), result.records[index]]))
      finishPending()
      if (!disposed && taskId === readTaskId()) acceptRecords(result.records)
      reportBackupWarning(result)
      return rebased
    } catch (error) {
      finishPending()
      if (!disposed) { try { await refreshInternal() } catch { /* Report the original mutation cause. */ } }
      return reportFailure('删除失败，服务器记录未确认修改', error)
    }
  }
  async function mutate(label, path, observed, values = {}, displayNumber) {
    const rebased = await flushPending()
    if (rebased === false || disposed) return false
    const row = rebased.get(efficiencyRecordIdentity(observed)) || observed
    const taskId = readTaskId()
    try {
      if (isBusy()) throw new Error('测试运行中不能修改记录')
      const snapshot = await readSnapshot()
      if (disposed) return false
      if (taskId !== readTaskId()) throw new Error('任务已变化，请刷新记录后重试')
      const [index] = efficiencyRecordIndices([row], snapshot.records)
      const response = await post(path, { index, ...values, expected_revision: snapshot.revision })
      if (response?.ok !== true) throw new Error(response?.error || '修改请求未被接受')
      const result = validateSnapshot(response)
      if (!disposed && taskId === readTaskId()) {
        acceptRecords(result.records)
        if (!reportBackupWarning(result)) showToast(label + recordLabel(row, displayNumber), 'success')
      } else if (disposed) reportBackupWarning(result)
      return true
    } catch (error) {
      if (!disposed) { try { await refreshInternal() } catch { /* Report the original cause. */ } }
      return reportFailure(label + '失败', error)
    }
  }
  async function ctxEditCell() {
    const row = ctxMenu.value.row && clone(ctxMenu.value.row)
    const displayNumber = row && visibleNumber(row, ctxMenu.value.displayNumber)
    closeCtxMenu()
    if (!row || disposed) return false
    if (isEfficiencyNoLoad(row)) return reportFailure('编辑失败', new Error('空载仅测输入功耗，效率不适用'))
    const input = await confirm('编辑效率值 (%):', { confirmText: '保存', input: { placeholder: '0-100', value: row.eff != null ? String(row.eff) : '' } })
    if (input == null || disposed) return false
    const value = efficiencyNumber(input)
    if (value == null || value < 0 || value > 100) return reportFailure('编辑失败', new Error('效率必须是 0–100 的有限数值'))
    return enqueue(() => mutate('已编辑', '/api/record/edit', row, { field: 'eff', value }, displayNumber))
  }
  function ctxDuplicateRow() {
    const row = ctxMenu.value.row && clone(ctxMenu.value.row)
    const displayNumber = row && visibleNumber(row, ctxMenu.value.displayNumber)
    closeCtxMenu()
    return row ? enqueue(() => mutate('已插入副本', '/api/record/duplicate', row, {}, displayNumber)) : Promise.resolve(false)
  }
  function ctxCopyRow() { const { row, displayNumber } = ctxMenu.value; closeCtxMenu(); return row ? copyRow(row, displayNumber) : Promise.resolve(false) }
  function ctxDeleteRow() { const { row, displayNumber } = ctxMenu.value; closeCtxMenu(); return row ? deleteWithUndo(row, displayNumber) : Promise.resolve(false) }
  function deleteWithUndo(value, suppliedNumber) {
    const originals = Array.isArray(value) ? value : [value]
    const displayNumber = originals.length === 1 ? visibleNumber(originals[0], suppliedNumber) : null
    const observed = clone(Array.isArray(value) ? value : [value])
    return enqueue(async () => {
      const rebased = await flushPending()
      if (rebased === false || disposed || !observed.length) return false
      const rows = observed.map(row => rebased.get(efficiencyRecordIdentity(row)) || row)
      const taskId = readTaskId()
      try {
        if (isBusy()) throw new Error('测试运行中不能修改记录')
        const snapshot = await readSnapshot()
        if (disposed) return false
        if (taskId !== readTaskId()) throw new Error('任务已变化，请刷新记录后重试')
        efficiencyRecordIndices(rows, snapshot.records)
        pending = { phase: 'pending', taskId, entries: rows.map(rec => ({ rec, idx: records.value.findIndex(row => efficiencyRecordIdentity(row) === efficiencyRecordIdentity(rec)) })) }
        const count = rows.length
        undoToast.value = { visible: true, text: count === 1 ? '已删除' + recordLabel(rows[0], displayNumber) : '已删除 ' + count + ' 条记录', records: pending.entries }
        acceptRecords(records.value)
        undoTimer = timers.setTimeout(() => { undoTimer = null; enqueue(flushPending) }, 5000)
        return true
      } catch (error) { return reportFailure('删除失败', error) }
    })
  }
  function undoDelete() {
    if (disposed || pending?.phase !== 'pending') { if (!disposed) showToast('删除已提交，无法撤销', 'error'); return false }
    const rows = records.value.slice(), entries = pending.entries.slice().sort((a, b) => a.idx - b.idx)
    finishPending()
    for (const { rec, idx } of entries) {
      if (rows.some(row => String(row.n) === String(rec.n))) continue
      rows.splice(Math.max(0, Math.min(idx, rows.length)), 0, rec)
    }
    acceptRecords(rows); showToast('已撤销删除', 'success')
    return true
  }
  function dismissUndo() { return enqueue(flushPending) }
  function toggleSelect(id) { const value = new Set(selectedIds.value); if (value.has(id)) value.delete(id); else value.add(id); selectedIds.value = value }
  function toggleSelectAll() { const value = new Set(selectedIds.value); pagedRecords.value.forEach(row => allSelected.value ? value.delete(row.n) : value.add(row.n)); selectedIds.value = value }
  function batchDelete() { return selectedIds.value.size ? deleteWithUndo(records.value.filter(row => selectedIds.value.has(row.n))) : Promise.resolve(false) }
  async function copyRow(row, displayNumber = visibleNumber(row)) {
    row = efficiencyNoLoadDisplayRecord(row)
    const text = [displayNumber, row.ac_v, row.ac_f, row.pd_v, row.cur, row.pin, row.vout, row.iout, row.pout, row.eff, row.thd, row.pf].map(value => value == null ? '' : value).join('\t')
    let copied = false
    try { copied = await copyTextToClipboard(text) } catch { /* Report both capability failures visibly. */ }
    if (!disposed) { statusMsg.value = copied ? '已复制行 #' + displayNumber : '复制失败，请检查浏览器剪贴板权限'; showToast(statusMsg.value, copied ? 'success' : 'error') }
    return copied
  }
  function dispose() {
    if (disposed) return queue
    disposed = true; clearTimer()
    // SPA unmount commits accepted pending deletion without reviving page refs.
    return enqueue(flushPending, true)
  }
  return { onRowContextmenu, closeCtxMenu, ctxEditCell, ctxCopyRow, ctxDuplicateRow, ctxDeleteRow, deleteWithUndo, undoDelete, dismissUndo, toggleSelect, toggleSelectAll, batchDelete, copyRow, ctxMenu, undoToast, acceptRecords, noteLiveRecord, refresh, dispose }
}
