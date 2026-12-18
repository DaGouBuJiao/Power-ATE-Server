import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { canonicalTestType } from '../features/tests/registry.js'
import { idleTask, isActiveTask, normalizeTaskStatus, completeTask, formatTaskDuration, requestFailure } from '../features/tests/taskModel.js'
import { createStopController } from '../features/tests/stopController.js'
import { http } from '../api/http.js'
export const useTestStore = defineStore('test', () => {
  const task = ref(idleTask())
  const running = computed(() => isActiveTask(task.value))
  const testStartTime = computed(() => task.value.start_time == null ? null : Number(task.value.start_time) < 1e12 ? Number(task.value.start_time) * 1000 : Number(task.value.start_time))
  const now = ref(Date.now()), currentStep = ref(''), progress = ref(0)
  const progressCounts = ref({ current: 0, total: 0 })
  const results = ref(null), error = ref(null), recordCount = ref(0)
  const requestError = ref(null)
  const stopPending = ref(false), stopMessage = ref('')
  const stopController = createStopController({ post: http.post, pending: stopPending, status: stopMessage,
    canStop: () => running.value && task.value.state !== 'stopping', onAccepted: () => { markStopping(); if (requestError.value?.title === '停止请求失败') requestError.value = null },
    onFailed: failure => recordRequestFailure(task.value.type, '停止请求失败', failure) })
  const testDurationStr = computed(() => running.value ? formatTaskDuration(task.value.start_time, now.value) : '')
  function applyStatus(payload) {
    const previous = task.value
    const next = normalizeTaskStatus(payload, previous)
    if (next.type !== previous.type || next.id !== previous.id) updateProgress()
    task.value = next
  }
  function begin(type) {
    stopController.finishStop(); stopMessage.value = ''
    task.value = { id: 'local-' + Date.now(), type: canonicalTestType(type), state: 'starting', start_time: Date.now() / 1000, errors: 0 }
    error.value = null; requestError.value = null; updateProgress()
  }
  function complete(payload) {
    const next = completeTask(payload, task.value)
    if (next === task.value) return false
    task.value = next; results.value = payload; stopController.finishStop(); stopMessage.value = ''
    if (requestError.value?.title === '停止请求失败' && requestError.value.type === next.type) requestError.value = null
    return true
  }
  function markStopping() { if (running.value) task.value = { ...task.value, state: 'stopping' } }
  function setRunning(value, type) {
    if (value) { if (!running.value) begin(type || task.value.type); task.value = { ...task.value, state: 'running' } }
    else if (running.value) task.value = { ...task.value, state: 'idle' }
  }
  function restoreRunning(startTime, type) { applyStatus({ running: true, test_start_time: startTime, test_type: type }) }
  function recordRequestFailure(type, title, failure) { requestError.value = requestFailure(type, title, failure); error.value = requestError.value.message }
  function setError(failure, type = task.value.type) {
    recordRequestFailure(type, '启动请求失败', failure)
    if (task.value.state === 'starting' && String(task.value.id).startsWith('local-') && task.value.type === canonicalTestType(type)) task.value = idleTask()
  }
  function updateProgress(payload = {}) {
    progressCounts.value = { current: payload.current ?? payload.n ?? 0, total: payload.total ?? 0 }
    progress.value = progressCounts.value.total ? progressCounts.value.current / progressCounts.value.total * 100 : 0
  }
  function reset() { stopController.finishStop(); stopMessage.value = ''; task.value = idleTask(); currentStep.value = ''; progress.value = 0; results.value = null; error.value = null; requestError.value = null; recordCount.value = 0; progressCounts.value = { current: 0, total: 0 } }
  return { task, running, testStartTime, now, currentStep, progress, progressCounts, results, error, requestError, recordCount, testDurationStr, stopPending, stopMessage,
    applyStatus, begin, complete, markStopping, setRunning, restoreRunning, setError, recordRequestFailure, updateProgress, reset,
    tick: () => { now.value = Date.now() }, setStep: value => { currentStep.value = value },
    setProgress: value => { progress.value = value }, setRecordCount: value => { recordCount.value = value },
    setResults: complete, setTestDuration: () => {}, requestStop: stopController.requestStop }
})
