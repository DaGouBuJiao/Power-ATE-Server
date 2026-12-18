import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useAPI } from '../../composables/useAPI.js'
import { useSSE } from '../../composables/useSSE.js'
import { useTestStore } from '../../stores/test.js'
import { getTestDefinition, canonicalTestType } from './registry.js'
import { formatTaskDuration, matchesTask, taskEventHandler, taskCompletionMessage } from './taskModel.js'

/** Views own domain forms and charts; this owns task lifecycle and events. */
export function useSingleTestSession(type, options = {}) {
  const definition = getTestDefinition(type)
  const store = useTestStore()
  const { post } = useAPI()
  const { onMessage } = useSSE()
  const statusMsg = ref('')
  const stopPending = computed(() => store.stopPending)
  const progress = ref({ current: 0, n: 0, total: 0 })
  const busy = computed(() => store.running)
  const isCurrent = computed(() => !store.task.type || canonicalTestType(store.task.type) === definition.type)
  const canStop = computed(() => busy.value && isCurrent.value && store.task.state !== 'stopping' && !stopPending.value)
  const testDuration = computed(() => busy.value && isCurrent.value ? formatTaskDuration(store.task.start_time, store.now, definition.type === 'aging') : '')
  const off = []
  const belongs = value => matchesTask(value, store.task, definition.type)
  watch(() => store.stopMessage, message => { if (message && isCurrent.value) statusMsg.value = message })
  function begin() { store.begin(definition.type); progress.value = { current: 0, n: 0, total: 0 }; statusMsg.value = '正在启动' + definition.label }
  function accepted(response) {
    if (store.task.state === 'starting' && isCurrent.value) store.applyStatus(response.task ? response : { running: true, test_type: definition.type })
  }
  function announceStart(response, message) {
    accepted(response)
    if (busy.value && isCurrent.value) statusMsg.value = message
  }
  function failStart(error) { store.setError(error, definition.type); statusMsg.value = store.requestError.message }
  function rejectStart(message, title = '参数校验失败') { store.recordRequestFailure(definition.type, title, message); statusMsg.value = message; return false }
  async function stop() {
    if (!canStop.value) return false
    return store.requestStop()
  }
  function finish(data = {}) {
    if (!belongs(data)) return
    store.complete(data)
    statusMsg.value = taskCompletionMessage(store.task)
    options.onDone?.(data)
  }
  onMounted(() => {
    off.push(onMessage('status', (parsed, raw) => {
      if (!isCurrent.value && busy.value) return
      statusMsg.value = typeof parsed === 'string' ? parsed : parsed?.message || raw || ''
    }))
    off.push(onMessage('progress', data => {
      if (!data || !belongs(data) || (!isCurrent.value && busy.value)) return
      progress.value = { ...data, current: data.current ?? data.n ?? 0, n: data.current ?? data.n ?? 0, total: data.total || 0 }
    }))
    off.push(onMessage(definition.event, taskEventHandler(() => store.task, definition.type, data => options.onRecord?.(data))))
    for (const [event, callback] of Object.entries(options.events || {})) off.push(onMessage(event, taskEventHandler(() => store.task, definition.type, callback)))
    off.push(onMessage('done', data => { if (data) finish(data) }))
    off.push(onMessage('error', data => { if (data && belongs(data) && isCurrent.value) statusMsg.value = `${data.title || '错误'}: ${data.detail || data.msg || ''}` }))
    off.push(onMessage('stale', () => options.reload?.()))
    off.push(onMessage('__open__', () => options.reload?.()))
  })
  onUnmounted(() => { off.forEach(fn => fn()) })
  return { definition, statusMsg, running: busy, busy, isCurrent, canStop, stopPending, progress, testDuration,
    begin, accepted, announceStart, failStart, rejectStart, stop, finish, postStart: config => post(definition.runApi, config) }
}
