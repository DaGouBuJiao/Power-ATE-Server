import { ref, onMounted, onUnmounted } from 'vue'
import { useToast } from './useToast'
import { createHttpClient } from '../api/http.js'
import { createHealthMonitor } from '../features/shell/healthMonitor.js'

// ── 模块级单例状态 ──
const quality = ref('green')     // green | yellow | red
const uptime = ref('')
const latency = ref(null)
const healthError = ref('')

let activeCount = 0
let visibilityHandler = null
let failCount = 0
let storesReady = false
let _showToast = null
const healthClient = createHttpClient({ timeout: 5000, retries: 0 })
const monitor = createHealthMonitor({
  client: healthClient,
  onSample(data, elapsed) {
    latency.value = elapsed
    healthError.value = ''
    failCount = 0
    quality.value = elapsed > 2000 ? 'yellow' : 'green'
    if (data.uptime_str) uptime.value = data.uptime_str
    else if (data.uptime != null) uptime.value = String(data.uptime)
  },
  onFailure(error) {
    latency.value = null
    healthError.value = error.code === 'request_timeout' ? 'HTTP 超时' : 'HTTP 异常'
    quality.value = 'red'
    failCount++
    _checkFailThreshold()
  },
})

function _initStores() {
  if (storesReady) return
  _showToast = useToast().showToast
  storesReady = true
}

function _checkFailThreshold() {
  if (failCount >= 3) {
    _showToast?.('服务器连接异常，请检查网络', 'error')
    failCount = 0
  }
}

function _start() {
  _initStores()
  monitor.start()
}

function _stop() {
  monitor.stop()
}

function _onVisibilityChange() {
  if (document.visibilityState === 'visible') {
    _start()
  } else {
    _stop()
  }
}

/**
 * 心跳检测（全局单例）
 *
 * 特性:
 * - 每 15 秒调用 /api/health
 * - 连接质量指示: green(正常) / yellow(>2s) / red(失败)
 * - 3 次连续失败 → Toast 告警
 * - 页面不可见时暂停心跳
 *
 * 用法:
 *   // 在 App.vue 中
 *   const { quality, uptime, latency } = useHeartbeat()
 */
export function useHeartbeat() {
  onMounted(() => {
    activeCount++
    if (activeCount === 1) {
      if (document.visibilityState !== 'hidden') _start()
      visibilityHandler = _onVisibilityChange
      document.addEventListener('visibilitychange', visibilityHandler)
    }
  })

  onUnmounted(() => {
    activeCount = Math.max(0, activeCount - 1)
    if (activeCount === 0) {
      _stop()
      if (visibilityHandler) {
        document.removeEventListener('visibilitychange', visibilityHandler)
        visibilityHandler = null
      }
    }
  })

  return { quality, uptime, latency, healthError }
}
