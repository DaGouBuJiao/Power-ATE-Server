import { computed, ref } from 'vue'
import { ENERGY_TEST_TYPE } from './model.js'

const endpoint = '/api/energy_efficiency/no_load_checkpoint'
const taskKey = task => JSON.stringify([task?.id ?? null, task?.type ?? '', task?.state ?? 'idle'])
const checkpointKey = checkpoint => checkpoint ? JSON.stringify([checkpoint.run_id, checkpoint.checkpoint_id]) : ''
const validId = value => typeof value === 'string' && value.length > 0 && value.length <= 128
const active = task => task?.type === ENERGY_TEST_TYPE && ['starting', 'running'].includes(task?.state)

/** Manual disconnect acknowledgement is never inferred from 0 A, VBUS or a refreshed page. */
export function createEnergyNoLoadCheckpoint({ get, post, readTask, applyTask = () => {}, readNow = () => Date.now() }) {
  const pending = ref(null), loading = ref(false), confirming = ref(false)
  const statusMessage = ref('')
  const loadError = ref(''), confirmError = ref(''), confirmedRun = ref('')
  let disposed = false, readVersion = 0, confirmationVersion = 0, inFlight = null, inFlightTask = '', failureContext = null, statusRun = null
  const acceptedKeys = new Set()
  const error = computed(() => confirmError.value || loadError.value)
  const remainingSeconds = computed(() => {
    const deadline = Date.parse(pending.value?.expires_at)
    return Number.isFinite(deadline) ? Math.max(0, Math.ceil((deadline - readNow()) / 1000)) : null
  })
  const canConfirm = computed(() => {
    const task = readTask(), value = pending.value
    return !disposed && !confirming.value && !loading.value && active(task) && value?.state === 'waiting'
      && value.run_id === task.id && !acceptedKeys.has(checkpointKey(value)) && remainingSeconds.value !== 0
  })
  const notice = computed(() => confirmedRun.value && confirmedRun.value === readTask()?.id && active(readTask())
    ? '已确认输出连接断开，正在进行空载测量。测试仍在运行，可停止测试。' : '')

  function normalizePending(value, task) {
    if (value == null) return null
    if (!validId(value.run_id) || !validId(value.checkpoint_id) || value.kind !== 'disconnect_output'
      || !['waiting', 'confirmed'].includes(value.state) || task?.type !== ENERGY_TEST_TYPE || task.id !== value.run_id) {
      throw new Error('空载确认状态与当前任务不一致，请刷新')
    }
    if (value.expires_at != null && !Number.isFinite(Date.parse(value.expires_at))) throw new Error('空载确认截止时间无效，请刷新')
    if (!active(task)) return null
    return { ...value, ac_groups: Array.isArray(value.ac_groups) ? value.ac_groups.map(group => ({ ...group })) : [] }
  }

  function clearConfirmationError() { confirmError.value = ''; failureContext = null }
  function load({ duringConfirm = false, clearError = false } = {}) {
    if (disposed) return Promise.resolve(false)
    if (confirming.value && !duringConfirm) return Promise.resolve(false)
    if (readTask()?.state === 'starting' && String(readTask()?.id || '').startsWith('local-')) return Promise.resolve(false)
    if (clearError) clearConfirmationError()
    const before = taskKey(readTask())
    if (inFlight && inFlightTask === before) return inFlight
    const current = ++readVersion
    inFlightTask = before; loading.value = true
    const request = (async () => {
      try {
        const response = await get(endpoint)
        if (disposed || current !== readVersion || before !== taskKey(readTask())) return false
        if (response?.ok !== true || !response.task || typeof response.task !== 'object'
          || !['idle', 'starting', 'running', 'stopping', 'completed', 'failed', 'cancelled'].includes(response.task.state)) throw new Error(response?.error || '空载状态响应不完整')
        const task = readTask()?.state === 'stopping' && readTask()?.id === response.task.id
          && ['starting', 'running'].includes(response.task.state) ? { ...response.task, state: 'stopping' } : response.task
        let value = normalizePending(response.pending, task)
        if (value && acceptedKeys.has(checkpointKey(value))) value = { ...value, state: 'confirmed' }
        // Apply the authoritative task snapshot only while its request still belongs to the local task.
        applyTask(task)
        if (disposed || current !== readVersion) return false
        if (failureContext && (task.id !== failureContext.run_id || value && checkpointKey(value) !== checkpointKey(failureContext))) clearConfirmationError()
        pending.value = value; loadError.value = ''
        statusMessage.value = typeof task.status_message === 'string' ? task.status_message : ''
        statusRun = task.id
        if (value?.state === 'confirmed') {
          acceptedKeys.add(checkpointKey(value)); confirmedRun.value = value.run_id
        }
        if (confirmedRun.value && confirmedRun.value !== response.task.id) confirmedRun.value = ''
        return true
      } catch (failure) {
        if (!disposed && current === readVersion && before === taskKey(readTask())) {
          pending.value = null; loadError.value = '空载状态读取失败：' + failure.message
        }
        return false
      } finally {
        if (!disposed && current === readVersion) { loading.value = false; inFlight = null; inFlightTask = '' }
      }
    })()
    inFlight = request
    return request
  }

  async function confirmDisconnected() {
    if (!canConfirm.value) return false
    const checkpoint = { ...pending.value }, key = checkpointKey(checkpoint), current = ++confirmationVersion
    const owns = () => !disposed && current === confirmationVersion && readTask()?.id === checkpoint.run_id
      && readTask()?.type === ENERGY_TEST_TYPE && checkpointKey(pending.value) === key && active(readTask())
    confirming.value = true; clearConfirmationError()
    readVersion++; inFlight = null; inFlightTask = ''; loading.value = false
    try {
      const response = await post(endpoint + '/confirm', { run_id: checkpoint.run_id, checkpoint_id: checkpoint.checkpoint_id, disconnected: true })
      if (!owns()) return false
      if (response?.ok !== true || response.accepted !== true || response.checkpoint?.state !== 'confirmed'
        || checkpointKey(response.checkpoint) !== key) throw new Error(response?.error || '服务器未确认本次空载操作')
      acceptedKeys.add(key); confirmedRun.value = checkpoint.run_id
      pending.value = { ...checkpoint, ...response.checkpoint }
      await load({ duringConfirm: true })
      return true
    } catch (failure) {
      if (owns()) {
        confirmError.value = '空载确认未完成：' + failure.message
        failureContext = checkpoint
        // A lost reply may follow acceptance. Read the server state; never replay the POST.
        await load({ duringConfirm: true })
      }
      return false
    } finally { if (!disposed && current === confirmationVersion) confirming.value = false }
  }

  function taskChanged() {
    const task = readTask()
    if (pending.value && (pending.value.run_id !== task?.id || !active(task))) pending.value = null
    if (confirmedRun.value && (confirmedRun.value !== task?.id || !active(task))) confirmedRun.value = ''
    if (failureContext && failureContext.run_id !== task?.id) clearConfirmationError()
    if (!active(task) || statusRun !== task.id) statusMessage.value = ''
  }
  function dispose() { disposed = true; readVersion++; confirmationVersion++; pending.value = null; confirming.value = false; loading.value = false }
  return { pending, loading, confirming, error, canConfirm, notice, statusMessage, remainingSeconds, load, confirmDisconnected, taskChanged, dispose }
}
