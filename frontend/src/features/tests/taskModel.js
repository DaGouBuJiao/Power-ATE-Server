import { canonicalTestType } from './registry.js'
export const ACTIVE_TASK_STATES = new Set(['starting', 'running', 'stopping'])
export const TASK_LABELS = Object.freeze({ idle: '就绪', starting: '启动中', running: '运行中', stopping: '正在停止', completed: '已完成', failed: '失败', cancelled: '已停止' })
export const idleTask = () => ({ id: null, type: '', state: 'idle', errors: 0, error_details: [], start_time: null })
export const isActiveTask = task => ACTIVE_TASK_STATES.has(task.state)
const owns = (value, key) => Object.prototype.hasOwnProperty.call(value, key)
function field(value, key, payload, legacyKey, fallback) {
  if (owns(value, key)) return value[key]
  if (owns(payload, legacyKey)) return payload[legacyKey]
  return fallback
}
/** Missing identity is supported for old servers; explicit identity must match. */
export function matchesTask(payload = {}, task = idleTask(), type = task.type) {
  // A free-combination record names its child separately from the owning run.
  // Keep the older untyped mixed-record path; use explicit parent identity when it matches this run.
  const parentType = canonicalTestType(payload.task_type)
  const ownsParent = parentType && parentType === canonicalTestType(task.type) && canonicalTestType(type) === parentType
  const incomingType = canonicalTestType(payload.task?.type || (ownsParent ? payload.task_type : payload.test_type))
  const id = payload.task?.id ?? payload.task_id
  if (incomingType && type && incomingType !== canonicalTestType(type)) return false
  return !(id && task.id && id !== task.id && !String(task.id).startsWith('local-'))
}
/** Every page data channel, including legacy aliases, uses the same identity gate. */
export function taskEventHandler(readTask, type, callback) {
  return (data, raw) => { if (data && matchesTask(data, readTask(), type)) callback(data, raw) }
}
export function normalizeTaskStatus(payload = {}, previous = idleTask()) {
  const value = payload.task || {}
  const type = canonicalTestType(field(value, 'type', payload, 'test_type', payload.current_test_type ?? previous.type))
  let state = value.state
  if (!TASK_LABELS[state]) {
    if (payload.running === true) state = previous.state === 'stopping' ? 'stopping' : 'running'
    else if (payload.running === false) state = 'idle'
    else state = previous.state
  }
  const id = field(value, 'id', payload, 'task_id', previous.id)
  const sameTask = id === previous.id && type === previous.type
  const details = value.error_details ?? payload.error_details ?? (sameTask ? previous.error_details : [])
  return { id, type, state,
    errors: Number(value.errors ?? payload.errors ?? (sameTask ? previous.errors : 0)) || 0,
    error_details: normalizeErrorDetails(details),
    start_time: field(value, 'start_time', payload, 'test_start_time', previous.start_time) }
}
function normalizeErrorDetails(details) {
  if (!Array.isArray(details)) return []
  return details.slice(0, 50).filter(value => value && typeof value === 'object').map(value => ({
    phase: typeof value.phase === 'string' ? value.phase.slice(0, 40) : '',
    title: typeof value.title === 'string' ? value.title.slice(0, 200) : '',
    message: typeof value.message === 'string' ? value.message.slice(0, 2000) : '',
  })).filter(value => value.title || value.message)
}
/** Show concrete causes next to the count, including failures during cleanup. */
export function taskErrorMessages(task) {
  if (!task.errors && task.state !== 'failed') return []
  const messages = normalizeErrorDetails(task.error_details).map(value => {
    const phase = value.phase === 'cleanup' ? '收尾' : ''
    const cause = [value.title, value.message !== value.title ? value.message : ''].filter(Boolean).join('：')
    return phase ? phase + '：' + cause : cause
  })
  return messages.length ? messages : ['未提供异常详情，请查看本次运行日志']
}
export function taskCompletionMessage(task) {
  const label = { failed: '测试失败', cancelled: '测试已停止', completed: '测试完成' }[task.state] || '测试完成'
  const errors = Number(task.errors) || 0
  const causes = taskErrorMessages(task)
  return label + (errors ? ` (${errors} 个异常)` : '') + (causes.length ? '：' + causes.join('；') : '')
}
/** A rejected request is separate from the server task, which may still run. */
export function requestFailure(type, title, error) {
  const raw = typeof error === 'string' ? error : error?.message
  const reason = typeof raw === 'string' && raw.trim() ? raw : '请求失败，服务器未提供具体原因'
  const status = Number(error?.status)
  const context = status === 401 ? '登录会话已失效，请重新登录'
    : status === 403 ? '请求权限不足，请检查登录状态'
      : status === 409 ? '当前任务或操作冲突'
        : error instanceof TypeError ? '网络通信失败，无法确认服务器是否收到请求' : ''
  return { type: canonicalTestType(type), title: String(title || '请求失败').slice(0, 200),
    message: [context, reason, error?.code ? '错误码 ' + error.code : ''].filter(Boolean).join('：').slice(0, 2000) }
}
export function completeTask(payload = {}, previous = idleTask()) {
  if (!matchesTask(payload, previous)) return previous
  const value = normalizeTaskStatus(payload, previous)
  value.state = ['completed', 'failed', 'cancelled'].includes(payload.task?.state) ? payload.task.state : 'completed'
  value.errors = Number(payload.task?.errors ?? payload.errors) || 0
  return value
}
export function formatTaskDuration(startTime, now = Date.now(), hours = false) {
  if (startTime == null) return ''
  const start = Number(startTime) < 1e12 ? Number(startTime) * 1000 : Number(startTime)
  const seconds = Math.max(0, Math.floor((now - start) / 1000))
  const pad = value => String(value).padStart(2, '0')
  return hours ? `${pad(Math.floor(seconds / 3600))}:${pad(Math.floor(seconds / 60) % 60)}:${pad(seconds % 60)}`
    : `${pad(Math.floor(seconds / 60))}:${pad(seconds % 60)}`
}
