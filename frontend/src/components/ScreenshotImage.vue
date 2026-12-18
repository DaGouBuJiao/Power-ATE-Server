<template>
  <div ref="root" :class="['screenshot-loader', { 'screenshot-compact': compact }]" :data-status="displayStatus">
    <img
      v-if="state.request && !pending && !captureFailed && !disabled && !skipped"
      v-show="state.status === 'ready'"
      :key="state.request.key"
      :src="state.request.url"
      :alt="alt"
      @load="state.request.onLoad"
      @error="state.request.onError"
    >
    <div v-if="pending || captureFailed || disabled || skipped || state.status !== 'ready'" class="screenshot-load-state" role="status" aria-live="polite">
      <span v-if="pending">{{ compact ? '保存中…' : '截图正在保存，文件就绪后会显示预览' }}</span>
      <span v-else-if="captureFailed">{{ compact ? '采集失败' : '截图采集失败' }}</span>
      <span v-else-if="disabled">{{ compact ? '未截图' : '本次未启用截图' }}</span>
      <span v-else-if="skipped">{{ compact ? '未采集' : '本点未采集截图' }}</span>
      <span v-else-if="state.status === 'failed'">{{ compact ? '加载失败' : '截图加载失败，文件可能尚未就绪或不可访问' }}</span>
      <span v-else-if="state.status === 'retrying'">{{ compact ? '重试中…' : '截图暂未就绪，正在重试…' }}</span>
      <span v-else-if="state.status === 'empty'">{{ compact ? '📷' : '没有可预览的截图地址' }}</span>
      <span v-else>{{ compact ? '加载中…' : '正在加载截图…' }}</span>
      <span v-if="error && !compact" class="screenshot-error">{{ error }}</span>
      <button v-if="state.status === 'failed' && !pending && !captureFailed && !disabled && !skipped" type="button" class="screenshot-retry" @click.stop="loader.retry()">重试加载</button>
    </div>
    <div v-else-if="!compact" class="screenshot-ready" role="status">截图已加载</div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { createScreenshotLoadController } from '../features/screenshots/loadController.js'

const props = defineProps({
  src: { type: String, default: '' }, alt: { type: String, default: '示波器截图' },
  compact: { type: Boolean, default: false }, lazy: { type: Boolean, default: false },
  active: { type: Boolean, default: true },
  status: { type: String, default: '' }, error: { type: String, default: '' },
})
const declaredStatus = computed(() => props.status.toLowerCase())
const pending = computed(() => ['pending', 'queued', 'capturing', 'saving'].includes(declaredStatus.value))
const captureFailed = computed(() => ['failed', 'error'].includes(declaredStatus.value))
const disabled = computed(() => declaredStatus.value === 'disabled')
const skipped = computed(() => declaredStatus.value === 'skipped')
const root = ref(null)
const state = shallowRef({ status: 'empty', request: null })
const displayStatus = computed(() => pending.value ? 'saving' : captureFailed.value ? 'capture-failed' : disabled.value ? 'disabled' : skipped.value ? 'skipped' : state.value.status)
const loader = createScreenshotLoadController({ onChange: next => { state.value = next } })
let observer = null, activated = !props.lazy
function sync() {
  if (props.active && activated && !pending.value && !captureFailed.value && !disabled.value && !skipped.value) loader.setSource(props.src)
  else loader.clear()
}
watch(() => [props.src, props.active, props.status], sync, { immediate: true })
onMounted(() => {
  if (!props.lazy) return
  if (typeof IntersectionObserver === 'undefined') { activated = true; sync(); return }
  observer = new IntersectionObserver(entries => {
    if (!entries.some(entry => entry.isIntersecting)) return
    activated = true
    observer.disconnect()
    observer = null
    sync()
  })
  observer.observe(root.value)
})
onBeforeUnmount(() => { observer?.disconnect(); loader.dispose() })
</script>

<style scoped>
.screenshot-loader { text-align: center; max-width: 100%; }
.screenshot-loader img { max-width: 100%; max-height: 60vh; border-radius: var(--radius-control); }
.screenshot-load-state { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 40px; color: var(--text-muted, #8389a0); font-size: 13px; }
.screenshot-ready { margin-top: 6px; color: var(--text-muted, #8389a0); font-size: 11px; }
.screenshot-error { max-width: 100%; overflow-wrap: anywhere; color: var(--danger, var(--warning)); }
.screenshot-retry { color: var(--text-primary, #e8eaf0); background: var(--bg-input, #202833); border: 1px solid var(--border-primary, #334155); border-radius: var(--radius-control); padding: 5px 10px; cursor: pointer; font-size: 12px; }
.screenshot-retry:hover { border-color: var(--accent, #00c4e8); }
.screenshot-compact { overflow: hidden; }
.screenshot-compact img { display: block; width: 100%; height: 100%; object-fit: cover; border-radius: var(--radius-control); }
.screenshot-compact .screenshot-load-state { width: 100%; height: 100%; padding: 0; justify-content: center; gap: 4px; font-size: 10px; background: var(--bg-input); }
.screenshot-compact .screenshot-retry { font-size: 10px; padding: 2px 5px; }
</style>
