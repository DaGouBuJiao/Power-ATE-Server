import { ref, onMounted, onUnmounted, getCurrentInstance } from 'vue'
import { useDeviceStore } from '../stores/device.js'
import { useToast } from './useToast.js'

// ── 模块级单例状态 ──
const connected = ref(false)
const reconnectCount = ref(0)
const maxReconnects = 5
const reconnectDelays = [1000, 2000, 3000, 5000, 8000]

let eventSource = null
let reconnectTimer = null
let connecting = false
let errorHandled = false          // 防止 onerror 多次触发叠加
let activeCount = 0               // 引用计数：追踪有多少组件正在使用
let visibilityHandler = null
let storesReady = false
let _deviceStore = null
let _showToast = null

// 回调注册表: eventType -> Set<callback>
const listeners = {}
function dispatch(type, parsed, raw) {
  listeners[type]?.forEach(callback => {
    try { callback(parsed, raw) } catch (error) { console.error(`SSE listener error [${type}]:`, error) }
  })
}

const EVENT_TYPES = [
  'status', 'error', 'progress', 'data', 'done', 'measurement',
  'short_power_data', 'brown_data', 'energy_efficiency_data', 'energy_efficiency_checkpoint', 'harmonics_data', 'ripple_data', 'dynamic_data', 'ocp_data', 'short_data',
  'primary_vds_data', 'secondary_vds_data', 'zvs_data', 'cs_data',
  'cpscan_data', 'freecombo_data', 'device_status', 'record', 'meas',
  'test_status', 'aging_data', 'params_sync', 'records_sync', 'case_progress',
  'camera_frame', 'scope_frame', 'ui_sync',
  'waveform_lab_status', 'waveform_lab_capture', 'waveform_lab_file', 'waveform_data',
  // 修复166续70 (#4): 后端队列溢出兜底事件 (drop-oldest 后通知前端整表重拉);
  // 原 port_switch/heartbeat 幽灵事件名 (后端无生产者/前端无订阅) 已移除
  'stale'
]

function _safeParse(s) {
  try { return JSON.parse(s) } catch { return null }
}

/** 延迟初始化 Pinia store（需在组件挂载后调用） */
function _initStores() {
  if (storesReady) return
  _deviceStore = useDeviceStore()
  _showToast = useToast().showToast
  storesReady = true
}

// ── 内部事件处理 ──

// 仪器连接状态 (device_status) 只更新状态灯, **不弹任何 Toast**。
// 用户 2026-09-04 明示: 右上角不要再弹"已断连/正在重连/重连失败/已恢复连接"这类
// 仪器连接通知 —— 设备抖动时刷屏。断连信息由顶栏/设备面板的状态灯承载。
// (此前先做过"一段周期只弹一次"再改成"5 分钟冷却", 仍嫌打扰, 最终全部取消。)
function _handleDevStatus(data) {
  if (!data) return
  _deviceStore.updateModels(data.device_models)
  // 启动自动检测的批量结果 (无单设备 name): 只刷新状态灯
  if (Array.isArray(data.results)) {
    data.results.forEach(r => {
      const key = r.name === 'SiglentSDS' ? 'Scope' : r.name
      _deviceStore.updateStatus(key, !!r.ok)
    })
    return
  }
  // CM 注册名 SiglentSDS 映射到 UI 键 Scope (与后端 dev_status 同步口径一致)
  const devName = data.name === 'SiglentSDS' ? 'Scope' : (data.name || '未知设备')
  const state = (data.state || '').toUpperCase()
  const online = !!(data.reconnected || data.connected || state === 'CONNECTED')
  _deviceStore.updateStatus(devName, online)
}

function _setupEventListeners(src) {
  src.addEventListener('device_status', (e) => {
    _handleDevStatus(_safeParse(e.data))
  })

  src.addEventListener('error', (e) => {
    const data = _safeParse(e.data)
    // 修复166续70 (#4): 后端 error 载荷是 {title, detail}; 旧读 data.msg 永远
    // 为空 → 全局错误弹窗只显示"标题: "。detail 优先, msg 兜底兼容。
    if (data) _showToast((data.title || '错误') + ': ' + (data.detail || data.msg || ''), 'error')
  })

  // 续70 (#4): stale = 该客户端队列曾溢出, 部分中间事件被丢弃 (最新数据不受影响)。
  // 全局提示 + 转发给订阅方 (视图可 onMessage('stale') 整表重拉兜底)。
  src.addEventListener('stale', () => {
    _showToast('部分实时数据未送达，正在自动补拉', 'warning')
  })

  EVENT_TYPES.forEach(type => {
    src.addEventListener(type, (e) => {
      dispatch(type, _safeParse(e.data), e.data)
    })
  })
}

// ── 连接 / 断开 ──

function connect() {
  if (connecting || (eventSource && eventSource.readyState === EventSource.OPEN)) return
  _initStores()
  connecting = true
  errorHandled = false

  try {
    eventSource = new EventSource('/api/stream')
  } catch (e) {
    connecting = false
    _showToast?.('SSE 连接创建失败', 'error')
    return
  }

  eventSource.onopen = () => {
    connected.value = true
    reconnectCount.value = 0
    connecting = false
    dispatch('__open__', {})
  }

  eventSource.onerror = (e) => {
    // 跳过后端发送的 error 命名事件（MessageEvent 有 data 属性）
    if (e && typeof e.data !== 'undefined') return
    connected.value = false
    // 浏览器内置重连期间 (CONNECTING) 不干预
    if (eventSource && eventSource.readyState !== EventSource.CLOSED) return
    // 防止 onerror 多次触发叠加
    if (errorHandled) return
    errorHandled = true

    if (eventSource) { eventSource.close(); eventSource = null }
    connecting = false

    if (reconnectCount.value < maxReconnects) {
      const delay = reconnectDelays[reconnectCount.value] || 8000
      reconnectCount.value++
      _showToast?.(`SSE 断线，${delay / 1000}秒后重连 (${reconnectCount.value}/${maxReconnects})`, 'warning')
      if (reconnectTimer) clearTimeout(reconnectTimer)
      reconnectTimer = setTimeout(connect, delay)
    } else {
      _showToast?.('SSE 重连失败，请刷新页面', 'error', 0)
    }
  }

  _setupEventListeners(eventSource)
}

function disconnect() {
  if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null }
  if (eventSource) { eventSource.close(); eventSource = null }
  connected.value = false
  connecting = false
}

// ── 页面可见性优化 ──

function _onVisibilityChange() {
  if (document.visibilityState === 'visible' && !connected.value) {
    reconnectCount.value = 0
    connect()
  }
}

/**
 * SSE 管理器（全局单例）
 *
 * 特性:
 * - 自动连接 /api/stream (EventSource)
 * - 断线自动重连（最多 5 次，间隔递增 1s→2s→3s→5s→8s）
 * - 页面回前台自动重连
 * - device_status 事件只更新 deviceStore 状态灯
 * - error 事件自动 Toast 通知
 * - 其他事件通过 onMessage() 订阅
 *
 * 用法:
 *   // App.vue（根组件，自动管理生命周期）
 *   const { connected: sseConnected, reconnectCount } = useSSE()
 *
 *   // 子组件订阅事件
 *   const { onMessage } = useSSE()
 *   const off = onMessage('meas', (data) => { ... })
 *   onUnmounted(off)
 */
export function useSSE() {
  if (getCurrentInstance()) {
    onMounted(() => {
      activeCount++
      if (activeCount === 1) {
        connect()
        visibilityHandler = _onVisibilityChange
        document.addEventListener('visibilitychange', visibilityHandler)
      }
    })

    onUnmounted(() => {
      activeCount = Math.max(0, activeCount - 1)
      if (activeCount === 0) {
        disconnect()
        if (visibilityHandler) {
          document.removeEventListener('visibilitychange', visibilityHandler)
          visibilityHandler = null
        }
      }
    })

  }

  /**
   * 订阅 SSE 事件
   * @param {string} eventType 事件类型 (meas, data, done, status, ...)
   * @param {Function} callback 回调函数 (parsedData, rawData) => {}
   * @returns {Function} 取消订阅函数
   */
  function onMessage(eventType, callback) {
    if (!listeners[eventType]) listeners[eventType] = new Set()
    listeners[eventType].add(callback)
    return () => { listeners[eventType]?.delete(callback) }
  }

  return { connected, reconnectCount, connect, disconnect, onMessage }
}
