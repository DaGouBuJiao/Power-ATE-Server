import { canonicalTestType } from '../registry.js'
import { CASE_TYPES, CASE_LABELS } from '../testCases/catalog.js'
import { belongsToComboRecord } from './results.js'

const STATES = Object.freeze({ running: '测试中', completed: '已完成', failed: '失败', cancelled: '已停止' })
const count = value => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0 ? value : null

/** The case counter is independent from the parent's step counter. */
export function projectCaseProgress(payload) {
  if (!payload || typeof payload !== 'object') return null
  const kind = canonicalTestType(payload.case_type), current = count(payload.current), total = count(payload.total), index = count(payload.case_index)
  if (!CASE_TYPES.includes(kind) || typeof payload.case_id !== 'string' || !payload.case_id || !index || current === null || total === null || !STATES[payload.state]) return null
  return { case_id: payload.case_id, case_index: index, case_type: kind, case_label: typeof payload.case_label === 'string' && payload.case_label ? payload.case_label : CASE_LABELS[kind], current, total, state: payload.state, state_label: STATES[payload.state] }
}

export function createComboCaseProgress({ currentCase, readTask, isActive = () => true }) {
  let closed = false, taskId = readTask().id
  function reset() { if (closed || !isActive()) return; taskId = readTask().id; currentCase.value = null }
  function receive(payload) {
    const task = readTask()
    if (closed || !isActive() || canonicalTestType(task.type) !== 'freecombo' || !belongsToComboRecord(payload, task)) return false
    const progress = projectCaseProgress(payload)
    if (!progress) return false
    if (task.id !== taskId) reset()
    const previous = currentCase.value
    if (previous && progress.case_index < previous.case_index) return false
    if (previous?.case_id === progress.case_id && previous.state !== 'running' && progress.state === 'running') return false
    currentCase.value = progress
    return true
  }
  function dispose() { closed = true }
  return { receive, reset, dispose }
}
