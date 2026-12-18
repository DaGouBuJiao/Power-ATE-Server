import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

const DMM_MODEL_NAMES = new Map([
  ['Keysight34461A', 'Keysight 34461A'],
  ['34461A', 'Keysight 34461A'],
  ['Keysight34465A', 'Keysight 34465A'],
  ['34465A', 'Keysight 34465A']
])

export const useDeviceStore = defineStore('device', () => {
  // Instruments supported by the current bench.
  const devices = ref({
    'IT7324':       { connected: false, label: 'IT7324 (AC Source)', info: '' },
    'Chroma66205':  { connected: false, label: 'Chroma66205 (功率计)', info: '' },
    'SDM3065X':     { connected: false, label: 'Keysight 34461A (万用表)', info: '' },
    'IT8514B+':     { connected: false, label: 'IT8514B+ (电子负载)', info: '' },
    'KM003C':       { connected: false, label: 'KM003C (协议诱骗器)', info: '' },
    'IT8512BG+_2': { connected: false, label: 'IT8512BG+ 2 (电子负载)', info: '' },
    'KM003C_2': { connected: false, label: 'KM003C 2 (协议诱骗器)', info: '' },
    'IT8512BG+_3': { connected: false, label: 'IT8512BG+ 3 (电子负载)', info: '' },
    'KM003C_3': { connected: false, label: 'KM003C 3 (协议诱骗器)', info: '' },
    'IT8512BG+_4': { connected: false, label: 'IT8512BG+ 4 (电子负载)', info: '' },
    'KM003C_4': { connected: false, label: 'KM003C 4 (协议诱骗器)', info: '' },
    'Scope':        { connected: false, label: '示波器 (SDS5034X)', info: '' },
    'TekMDO34':     { connected: false, label: 'Tek MDO34 (示波器)', info: '' },
    'TekMDO3024':   { connected: false, label: 'Tek MDO3024 (示波器)', info: '' },
    'TekMSO44':     { connected: false, label: 'Tek MSO44 (示波器)', info: '' },
    'SHX':          { connected: false, label: 'SH-X (温度仪)', info: '' }
  })
  // 便捷标志: 由 devices 派生 (computed), 消除双源漂移 —— 单一事实来源是 devices 表
  const pdConnected = computed(() => devices.value['KM003C']?.connected ?? false)
  const scopeConnected = computed(() => devices.value['Scope']?.connected ?? false)
  const connInProgress = ref(false)

  /** 显式置位连接进行中标志 (组件在发起请求前同步调用, 防连点竞态) */
  function setConnInProgress(val) {
    connInProgress.value = !!val
  }

  /** 批量更新设备状态 (来自 /api/connect 的 results 数组) */
  function setResults(results) {
    if (!Array.isArray(results)) return
    results.forEach(d => {
      if (devices.value[d.name]) {
        devices.value[d.name].connected = !!d.ok
        devices.value[d.name].info = d.info || ''
      }
    })
    // 连接结果驱动结束态: 无论成败都复位连接中标志 (覆盖无回调/异常路径)
    connInProgress.value = false
  }

  /** 更新单台设备状态 */
  function updateStatus(name, ok, info = '') {
    if (devices.value[name]) {
      devices.value[name].connected = !!ok
      devices.value[name].info = info
    }
  }

  function updateModels(models) {
    if (!models || typeof models !== 'object') return
    const acModel = typeof models.IT7324 === 'string' ? models.IT7324.trim() : ''
    if (acModel) {
      devices.value.IT7324.label = `${acModel} (AC Source)`
    }
    const dmmModel = typeof models.SDM3065X === 'string' ? models.SDM3065X.trim() : ''
    if (dmmModel) {
      devices.value.SDM3065X.label = `${DMM_MODEL_NAMES.get(dmmModel) ?? dmmModel} (万用表)`
    }
  }

  /** 全部断开 */
  function setAllDisconnected() {
    Object.keys(devices.value).forEach(name => {
      devices.value[name].connected = false
      devices.value[name].info = ''
    })
    connInProgress.value = false
  }

  return {
    devices, pdConnected, scopeConnected, connInProgress,
    setConnInProgress, setResults, updateStatus, updateModels, setAllDisconnected
  }
})
