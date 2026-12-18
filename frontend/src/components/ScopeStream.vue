<template>
  <div class="scope-stream-card">
    <div class="scope-header">
      <h2 class="scope-title">示波器实时画面</h2>
      <div class="scope-controls">
        <span class="scope-status" :class="statusClass" role="status">{{ statusText }}</span>
        <button type="button" class="btn-scope" :class="enabled ? 'btn-stop' : 'btn-start'" :aria-pressed="enabled" :aria-label="enabled ? '停止示波器实时画面' : '开启示波器实时画面'" @click="toggle">
          {{ enabled ? '停止' : '开始' }}
        </button>
      </div>
    </div>
    <div :class="['scope-image-container', { 'has-frame': showImg && imgSrc }]">
      <img
        v-show="showImg && imgSrc"
        ref="imgEl"
        :src="imgSrc"
        alt="示波器画面"
        @load="onImgLoad"
        @error="onImgError"
      />
      <div v-if="!showImg || !imgSrc" class="scope-placeholder">
        <span v-html="placeholderHtml"></span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, onActivated, onDeactivated, nextTick } from 'vue'
import { useAPI } from '../composables/useAPI'
import { useDeviceStore } from '../stores/device'
import { useTestStore } from '../stores/test'
import { useSSE } from '../composables/useSSE'
import { MOBILE_WORKSPACE } from '../features/shell/mobileWorkspace.js'

const { post } = useAPI()

const deviceStore = useDeviceStore()
const testStore = useTestStore()
const { onMessage } = useSSE()

const scopeConnected = computed(() => deviceStore.scopeConnected)
const running = computed(() => testStore.running)

const enabled = ref(!MOBILE_WORKSPACE)
const imgSrc = ref('')
const loaded = ref(false)
const errorCount = ref(0)
const lastLoadAt = ref(0)  // 最近一次新帧到达时间 (冻结检测基准)
const imgEl = ref(null)

let retryTimer = null
let watchdogTimer = null
let wasActive = false  // keep-alive 切走前是否在推流
let wasStreamingOnHidden = false  // 标签页切后台前是否在推流 (修复60)

// ── SSE 帧通道 (修复61): 帧并入 SSE 通道, 每页面长连接从 3 降为 1 ──
// 摄像头/示波器帧由后端 /api/stream 以 camera_frame/scope_frame 事件推送 (base64),
// 不再占用独立 MJPEG 连接, 避免 Chrome 同站点 6 TCP 连接上限被多标签页流占满。
let offFrames = null          // 取消订阅函数
let viewerId = ''             // 帧订阅租约 id (组件实例级)
let leaseTimer = null         // 租约续约定时器

// 帧订阅租约: 后端据此启停截图生产者 (scope 截图占 USB 锁, 无人看时必须停)
function reportViewer(on) {
  if (!viewerId) viewerId = 'v' + Math.random().toString(36).slice(2) + Date.now().toString(36)
  post('/api/stream/viewers', { viewer: viewerId, stream: 'scope', on }).catch(() => {})
}

function onScopeFrame(data) {
  if (!data || !data.b64) return
  try {
    const bin = atob(data.b64)
    const bytes = new Uint8Array(bin.length)
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
    const blob = new Blob([bytes], { type: data.mime || 'image/jpeg' })
    const url = URL.createObjectURL(blob)
    const old = imgSrc.value
    imgSrc.value = url
    if (old) URL.revokeObjectURL(old)
  } catch (e) { /* 单帧解析失败忽略, 等下一帧 */ }
}

// —— 计算是否应该显示 img ——
const showImg = computed(() => enabled.value && scopeConnected.value)

// —— placeholder 文案 ——
const placeholderHtml = computed(() => {
  if (!enabled.value) {
    return '已关闭实时显示<br><span class="ph-sub">点击"开始"重新开启</span>'
  }
  if (!scopeConnected.value) {
    return '示波器未连接<br><span class="ph-sub">请先在设备页连接示波器</span>'
  }
  if (running.value) {
    return '测试运行中 (实时画面更新中...)'
  }
  if (errorCount.value > 0) {
    return '加载失败, 正在重试...<br><span class="ph-sub">请检查示波器连接</span>'
  }
  return '正在加载示波器画面...<br><span class="ph-sub">首次加载约需 1~2 秒</span>'
})

const statusText = computed(() => {
  if (!enabled.value) return '已关闭'
  if (!scopeConnected.value) return '未连接'
  if (running.value) return '测试中'
  if (loaded.value) return '实时'
  if (errorCount.value > 0) return '重试中'
  return '加载中...'
})

const statusClass = computed(() => {
  if (!enabled.value || !scopeConnected.value) return 'status-off'
  if (running.value) return 'status-warn'
  if (loaded.value) return 'status-live'
  return 'status-loading'
})

// —— 启停 SSE 帧订阅 ——
function startStream() {
  if (offFrames) return  // 已在订阅
  errorCount.value = 0
  loaded.value = false
  offFrames = onMessage('scope_frame', onScopeFrame)
  reportViewer(true)
  if (leaseTimer) { clearInterval(leaseTimer); leaseTimer = null }
  leaseTimer = setInterval(() => reportViewer(true), 30000)
}

function stopStream(force = false) {
  // 取消帧订阅并释放租约 (force=true 时无论状态如何都强制清理, keep-alive 切走场景)
  if (offFrames || force) {
    if (offFrames) { offFrames(); offFrames = null }
    reportViewer(false)
  }
  if (leaseTimer) { clearInterval(leaseTimer); leaseTimer = null }
  if (imgSrc.value) {
    // 先移除 src 属性再清空值, 释放 blob URL
    if (imgEl.value) imgEl.value.removeAttribute('src')
    const old = imgSrc.value
    imgSrc.value = ''
    if (old.startsWith('blob:')) URL.revokeObjectURL(old)
  }
  loaded.value = false
  if (retryTimer) { clearTimeout(retryTimer); retryTimer = null }
}

function toggle() {
  enabled.value = !enabled.value
}

// —— img 事件 ——
function onImgLoad() {
  loaded.value = true
  errorCount.value = 0
  lastLoadAt.value = Date.now()
}

// —— 重试调度: SSE 模式下 blob URL 不会加载失败, 重试由 EventSource 自动重连承担 (修复61) ——
// 保留仅作向后兼容 (理论上不再触发)
function scheduleRetry() {
  if (offFrames) return  // SSE 帧模式下不重连 MJPEG
  const delay = Math.min(2000 * Math.pow(2, Math.min(errorCount.value - 1, 4)), 30000)
  retryTimer = setTimeout(() => {
    retryTimer = null
    if (!imgSrc.value && showImg.value) {
      imgSrc.value = '/api/scope/stream?t=' + Date.now()
    }
  }, delay)
}

function onImgError() {
  loaded.value = false
  errorCount.value++
  if (offFrames) return  // SSE 帧模式下不重连 MJPEG (修复61)
  // 清空 src 以断开当前失败的连接, 延迟后重试
  imgSrc.value = ''
  // 持续重试不停止 (修复50: 外网断线自愈, 不再 5 次后永久停)
  scheduleRetry()
}

// —— 画面冻结检测 (修复50): 内网穿透静默掐断长连接时不触发 img error, 画面冻结但状态仍显实时 ——
// MJPEG 每帧到达都会触发 img onload, 以最近一次新帧为基准, 超过阈值无新帧视为断线。
// scope 节拍 1.5-3s, 20s 无新帧 = 7-13 个节拍余量 (修复55: 原 10s 在外网高 RTT/拥塞时
// 帧传输排队易误判, 触发连环重连风暴; 放宽阈值 + 重连间隔防护双保险)。
const STALE_MS = 20000
const STALE_RECONNECT_GAP = 15000  // watchdog 两次强制重连的最小间隔 (防重连风暴, 修复55)
let lastReconnectAt = 0
function checkStale() {
  if (document.hidden) return  // 后台标签页浏览器节能节流帧到达慢属正常, 不判断线 (修复55)
  if (!imgSrc.value || !loaded.value) return
  if (Date.now() - lastLoadAt.value > STALE_MS) {
    // 距上次强制重连不足间隔时只累计错误不动作: 网络瞬时拥塞时帧迟到但连接未断,
    // 15s 后帧恢复则 onload 清零计数; 真断线时 15s 后继续检测重连 (自愈能力保留)
    if (Date.now() - lastReconnectAt < STALE_RECONNECT_GAP) {
      errorCount.value++
      return
    }
    lastReconnectAt = Date.now()
    errorCount.value++
    loaded.value = false
    // SSE 帧模式: 帧停说明 SSE 断线, 由 EventSource 自动重连恢复, 不手动连 MJPEG (修复61)
    if (offFrames) return
    // 断开旧连接后立即重连
    if (imgEl.value) imgEl.value.removeAttribute('src')
    imgSrc.value = ''
    imgSrc.value = '/api/scope/stream?t=' + Date.now()
  }
}

// —— 监听条件变化自动启停 ——
watch(showImg, async (shouldShow) => {
  if (shouldShow) {
    await nextTick()
    startStream()
  } else {
    stopStream()
  }
}, { immediate: true })

// —— 标签页切后台时暂停帧订阅, 切回时自动恢复 (修复60/61) ——
// SSE 帧通道下后台标签页取消订阅即可 (SSE 连接本身常驻, 每页面仅 1 长连接,
// 不再占满 Chrome 同站点 6 TCP 连接池); 后端采集不中断, 恢复时立即有画面。
function onVisibilityChange() {
  if (document.hidden) {
    wasStreamingOnHidden = !!offFrames
    stopStream(true)
  } else if (wasStreamingOnHidden && showImg.value) {
    wasStreamingOnHidden = false
    nextTick(() => startStream())
  }
}

// —— 组件卸载时清理 ——
onMounted(() => {
  watchdogTimer = setInterval(checkStale, 5000)
  document.addEventListener('visibilitychange', onVisibilityChange)
})

onUnmounted(() => {
  stopStream(true)
  document.removeEventListener('visibilitychange', onVisibilityChange)
  if (watchdogTimer) { clearInterval(watchdogTimer); watchdogTimer = null }
})

// —— keep-alive 页面切走时断开流, 切回时重连 ——
onDeactivated(() => {
  wasActive = !!offFrames
  stopStream(true)
})

onActivated(async () => {
  if (wasActive && showImg.value) {
    await nextTick()
    startStream()
  }
})
</script>

<style scoped>
.scope-stream-card { min-width: 0; background: var(--bg-card); border-radius: var(--radius-card); padding: 16px; border: 1px solid var(--border-default); margin-bottom: 10px; }
.scope-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
.scope-title { margin: 0; font-size: 13px; line-height: 20px; font-weight: 600; color: var(--text-secondary); letter-spacing: 0; }
.scope-controls { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.scope-status { display: inline-flex; align-items: center; min-height: 24px; font-size: 13px; line-height: 20px; padding: 2px 8px; border-radius: var(--radius-control); }
.scope-status.status-live { color: var(--success); background: var(--success-bg); }
.scope-status.status-off { color: var(--text-secondary); background: var(--bg-elevated); }
.scope-status.status-loading { color: var(--info); background: var(--info-bg); }
.scope-status.status-warn { color: var(--warning); background: var(--warning-bg); }
.scope-controls > .btn-scope { display: inline-flex; align-items: center; justify-content: center; box-sizing: border-box; height: var(--control-height); min-height: var(--control-height); min-width: 64px; width: auto; padding: 5px 12px; border: 1px solid transparent; border-radius: var(--radius-control); font-family: var(--font-sans); font-size: 13px; line-height: 20px; font-weight: 500; cursor: pointer; white-space: nowrap; transition: background var(--dur-fast), border-color var(--dur-fast); }
.scope-controls > .btn-scope.btn-start { background: var(--button-success, var(--success-strong)); color: #fff; }
.scope-controls > .btn-scope.btn-stop { background: var(--button-danger, var(--danger-strong)); color: #fff; }
.scope-controls > .btn-scope.btn-start:hover { background: var(--button-success-hover, var(--success-strong)); }
.scope-controls > .btn-scope.btn-stop:hover { background: var(--button-danger-hover, var(--danger-strong)); }
.scope-controls > .btn-scope:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.scope-image-container { position: relative; width: 100%; min-height: 260px; max-height: 260px; display: flex; align-items: center; justify-content: center; background: var(--bg-input); border: 1px solid var(--border-default); border-radius: var(--radius-control); overflow: hidden; }
.scope-image-container.has-frame { background: #000; }
.scope-image-container img { max-width: 100%; max-height: 260px; display: block; object-fit: contain; }
.scope-placeholder { color: var(--text-secondary); font-size: 13px; text-align: center; padding: 20px; line-height: 1.8; }
.scope-placeholder :deep(.ph-sub) { font-size: 13px; }
@media (max-width: 480px) {
  .scope-stream-card { padding: 12px; }
  .scope-header { gap: 10px; }
  .scope-controls { margin-left: auto; }
  .scope-image-container { min-height: 200px; max-height: 200px; }
  .scope-image-container img { max-height: 200px; }
}
</style>
