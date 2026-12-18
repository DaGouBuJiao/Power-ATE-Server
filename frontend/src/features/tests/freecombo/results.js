import { canonicalTestType } from '../registry.js'
import { CASE_LABELS } from '../testCases/catalog.js'
import { upsertTestRecord } from '../../../utils/testRecords.js'

export function recordKind(record) {
  const child = canonicalTestType(record.readings?.case_type || record.readings?.record_type)
  return child && child !== 'freecombo' ? child : canonicalTestType(record.case_type || record.record_type || 'freecombo')
}
export function recordLabel(record) { return CASE_LABELS[recordKind(record)] || '组合步骤' }
export function recordFailure(record) {
  const child = record.readings || {}
  const details = [child.case_error, record.case_error, child.error, record.error, child.failure_reason, record.failure_reason, child.reason, record.reason, child.screenshot_error, record.screenshot_error].map(raw => {
    if (typeof raw === 'string') return raw.trim()
    if (raw && typeof raw === 'object') return String(raw.message || raw.reason || raw.detail || JSON.stringify(raw)).trim()
    return ''
  }).filter(Boolean)
  const unique = [...new Set(details)]
  if (unique.length) {
    return unique.filter(detail => !unique.some(summary =>
      summary !== detail && summary.split(/[;；]/).some(part => {
        const entry = part.trim()
        if (entry === detail) return true
        if (!entry.endsWith(detail)) return false
        return /[:：]$/.test(entry.slice(0, -detail.length).trimEnd())
      })
    )).join('；')
  }
  if (record.case_failed === true || child.case_failed === true) return '用例失败，服务器未提供具体原因'
  return (child.valid ?? record.valid) === false ? '此条记录未通过有效性检查，服务器未提供具体原因' : ''
}
export function recordValidity(record) {
  const child = record.readings || {}, valid = child.valid ?? record.valid
  const failed = child.case_failed === true || record.case_failed === true
  if (record.case_type || child.case_type || failed) {
    const measured = valid === true ? '测量有效' : valid === false ? '测量无效' : '测量状态未提供'
    return measured + (failed ? '；用例失败' : '')
  }
  return valid === true ? '✓' : valid === false ? '✗' : '--'
}
export function recordReadings(record) {
  const metadata = new Set(['n', 'canonical_n', 'case_id', 'case_type', 'case_index', 'case_label', 'case_failed', 'case_error', 'record_type', 'task_id', 'task_type', 'test_type', 'label', 'step_idx', 'instrument', 'action', 'valid', 'timestamp', 'timestamp_epoch', 'screenshot', 'screenshot_status', 'screenshot_error', 'error', 'failure_reason', 'reason', 'retry'])
  return Object.fromEntries(Object.entries(record.readings && typeof record.readings === 'object' ? record.readings : record).filter(([key]) => !metadata.has(key)))
}
export function recordScreenshot(record) { return record.screenshot || record.readings?.screenshot || '' }
/** A typed child belongs to its parent FreeCombo task, never a standalone task. */
export function belongsToComboRecord(record, task) {
  const type = canonicalTestType(record.task?.type || record.task_type || '')
  if (type && type !== 'freecombo') return false
  const id = record.task?.id ?? record.task_id
  return !(id && task.id && id !== task.id && !String(task.id).startsWith('local-'))
}

export function createComboRecords({ records, get, readTask, isActive = () => true, notify = () => {} }) {
  let generation = 0, liveSequence = 0, closed = false
  const live = new Map()
  function receive(record) {
    if (closed || !isActive() || !belongsToComboRecord(record, readTask())) return false
    const result = upsertTestRecord(records.value, record)
    if (result.changed) live.set(String(record.n), { sequence: ++liveSequence, record })
    return result.changed
  }
  function reset() { if (closed) return; generation++; live.clear(); records.value = [] }
  async function load() {
    if (closed || !isActive()) return false
    const current = ++generation, task = readTask().id, baseline = liveSequence
    try {
      const response = await get('/api/freecombo/records')
      if (current !== generation || !isActive() || task !== readTask().id) return false
      if (!Array.isArray(response?.records)) throw new Error('记录响应格式错误')
      const rows = response.records.slice()
      for (const { sequence, record } of live.values()) {
        if (sequence <= baseline) continue
        const index = rows.findIndex(row => String(row.n) === String(record.n))
        if (index < 0) rows.push(record)
        else rows[index] = record
      }
      records.value = rows
      return true
    } catch (error) {
      if (current === generation && isActive()) notify('记录加载失败: ' + error.message)
      return false
    }
  }
  function dispose() { closed = true; generation++; live.clear() }
  return { receive, reset, load, dispose }
}
