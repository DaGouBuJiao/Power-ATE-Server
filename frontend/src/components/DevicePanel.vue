<template>
  <div class="device-panel card" :aria-busy="deviceStore.connInProgress">
    <div class="panel-heading">
      <h2 class="card-title">设备连接</h2>
      <div class="panel-tools">
        <span class="connection-summary" role="status">{{ deviceStore.connInProgress ? '设备操作中…' : `${connectedCount} / ${deviceCount} 已连接` }}</span>
        <button type="button" class="btn btn-outline btn-sm" :disabled="deviceStore.connInProgress || serialLoading" @click="loadSerialPorts">{{ serialLoading ? '读取串口中…' : '刷新串口' }}</button>
      </div>
    </div>
    <div v-if="serialError" class="connection-error serial-error" role="alert">{{ serialError }}</div>

    <!-- 设备状态网格 -->
    <div class="dev-grid" role="list" aria-label="仪器连接状态">
      <div
        v-for="(dev, name) in deviceStore.devices"
        :key="name"
        :class="['dev-item', { connected: dev.connected }]"
        role="listitem"
      >
        <div :class="['dev-indicator', dev.connected ? 'on' : 'off']" aria-hidden="true"></div>
        <div class="dev-info">
          <div class="dev-name" :title="dev.label">{{ dev.label }}</div>
          <div :class="['dev-status', dev.connected ? 'on' : 'off']">
            {{ dev.connected ? '已连接' : '未连接' }}
          </div>
          <div v-if="isExtraChannel(name)" class="serial-binding">
            <label :for="`serial-${name}`">串口</label>
            <input :id="`serial-${name}`" :aria-label="`${dev.label}串口`" :value="channelPort(name)" @input="editChannelPort(name, $event.target.value)" list="serial-port-options" :title="channelPort(name)" :placeholder="dev.connected ? '未保存串口' : '选择或输入串口'" :readonly="dev.connected" :disabled="deviceStore.connInProgress">
            <button type="button" class="btn btn-blue btn-sm" :disabled="deviceStore.connInProgress || serialLoading || !channelPort(name) || dev.connected" @click="connectChannel(name)">{{ connectionAction === name ? '连接中...' : '连接' }}</button>
          </div>
          <p v-if="channelError?.name === name && !dev.connected" class="channel-error" role="alert">{{ channelError.message }}</p>
          <details v-if="typeof dev.info === 'string' && dev.info" class="dev-details">
            <summary>连接信息</summary>
            <p>{{ dev.info }}</p>
          </details>
        </div>
      </div>
    </div>
    <datalist id="serial-port-options"><option v-for="port in serialOptions" :key="port.value" :value="port.value">{{ port.label }}</option></datalist>
    <div v-if="!deviceCount" class="device-empty" role="status">暂无设备</div>

    <!-- 智能插座 (台架总电源, 修复166续94): 未配置时后端返回 enabled=false, 整卡隐藏 -->
    <div v-if="plug && plug.enabled" class="plug-card">
      <div :class="['dev-indicator', plug.connected ? 'on' : 'off']" aria-hidden="true"></div>
      <div class="plug-main">
        <div class="dev-name">智能插座 (台架总电源)</div>
        <div class="plug-state">
          <span :class="['dev-status', plug.connected ? 'on' : 'off']">{{ plugStateText }}</span>
          <span v-if="plug.connected && plug.power != null" class="plug-power">
            {{ fmtNum(plug.voltage) }}V · {{ fmtNum(plug.power) }}W
          </span>
        </div>
        <div v-if="plug.alert" class="plug-alert" role="alert">{{ plug.alert }}</div>
      </div>
      <div class="plug-actions">
        <button class="btn btn-gray" :disabled="plugBusy || !!plug.recovering" @click="plugReconnect">{{ plugReconnectBusy || plug.recovering ? '重连中…' : '重连' }}</button>
        <button class="btn btn-blue" :disabled="plugBusy || !plug.connected" @click="plugSwitch(true)">通电</button>
        <button class="btn btn-red" :disabled="plugBusy || !plug.connected" @click="plugSwitch(false)">断电</button>
        <button class="btn btn-cycle" :disabled="plugBusy || !plug.connected" @click="plugCycle">
          {{ plugCycleBusy ? '重启中...' : '整机重启' }}
        </button>
      </div>
    </div>

    <!-- 连接/断开按钮 -->
    <div class="dev-actions">
      <button
        class="btn btn-blue"
        :disabled="deviceStore.connInProgress"
        @click="doConnect"
      >{{ connectLabel }}</button>
      <button
        class="btn btn-red"
        :disabled="deviceStore.connInProgress"
        @click="doDisconnect"
      >{{ disconnectLabel }}</button>
    </div>
    <div v-if="connectionError" class="connection-error" role="alert">{{ connectionError }}</div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, onActivated, onDeactivated, ref } from 'vue'
import { useDeviceStore } from '../stores/device'
import { useAPI } from '../composables/useAPI'
import { useToast } from '../composables/useToast'
import { createHttpClient } from '../api/http'

const deviceStore = useDeviceStore()
const deviceCount = computed(() => Object.keys(deviceStore.devices).length)
const connectedCount = computed(() => Object.values(deviceStore.devices).filter(device => device.connected).length)
const { get, post } = useAPI()
const { showToast } = useToast()
const connectionError = ref(''), connectionAction = ref(''), channelError = ref(null)
const serialError = ref(''), serialLoading = ref(false), serialOptions = ref([])
const savedBindings = ref({}), bindingDrafts = ref({})
const isExtraChannel = name => ['IT8514B+', 'KM003C', 'SHX'].includes(name) || /^(IT8512BG\+|KM003C)_[234]$/.test(name)
function channelPort(name) {
  const saved = savedBindings.value[name] || ''
  return deviceStore.devices[name]?.connected ? saved : (bindingDrafts.value[name] ?? saved)
}
function editChannelPort(name, value) {
  if (deviceStore.devices[name]?.connected) return
  const port = value.trim()
  if (port === (savedBindings.value[name] || '')) delete bindingDrafts.value[name]
  else bindingDrafts.value[name] = port
  if (channelError.value?.name === name) channelError.value = null
}
async function loadSerialPorts() {
  if (serialLoading.value || deviceStore.connInProgress) return
  serialLoading.value = true
  serialError.value = ''
  try {
    const result = await get('/api/serial/ports')
    if (!result?.ok || !Array.isArray(result.ports)) throw new Error(result?.error || '串口列表不可用')
    serialOptions.value = result.ports.map(port => ({ value: port.stable_paths?.[0] || port.device, label: [port.description, port.serial_number].filter(Boolean).join(" · ") })).filter(port => port.value)
    savedBindings.value = result.bindings || {}
  } catch (error) { serialError.value = '串口读取失败：' + error.message }
  finally { serialLoading.value = false }
}
async function connectChannel(name) {
  const port = channelPort(name)
  if (deviceStore.connInProgress || serialLoading.value || deviceStore.devices[name]?.connected || !port) return
  deviceStore.setConnInProgress(true)
  connectionAction.value = name
  channelError.value = null
  try {
    const result = await post('/api/connect', { device: name, port })
    deviceStore.updateStatus(name, result?.ok === true, result?.info || result?.error || '')
    if (result?.ok === true) {
      savedBindings.value[name] = port
      delete bindingDrafts.value[name]
    } else channelError.value = { name, message: result?.error || result?.info || '连接未确认' }
  } catch (error) { channelError.value = { name, message: error.message } }
  finally { connectionAction.value = ''; deviceStore.setConnInProgress(false) }
}

const plugRecoveryAPI = createHttpClient({ timeout: 120000 })

// —— 智能插座 (台架总电源): 独立 3s 轮询, 组件卸载即停; 未配置时 enabled=false 不渲染
const plug = ref(null)
const plugBusy = ref(false)
const plugReconnectBusy = ref(false)
const plugCycleBusy = ref(false)
let plugTimer = null

function fmtNum(v) {
  return (v == null || isNaN(v)) ? '--' : Number(v).toFixed(v >= 100 ? 0 : 1)
}
const plugStateText = computed(() => {
  if (!plug.value) return ''
  if (!plug.value.connected) return '离线'
  return plug.value.on === 1 ? '通电' : (plug.value.on === 0 ? '断电' : '已连接')
})

async function fetchPlug() {
  try {
    const r = await get('/api/plug/status')
    plug.value = r && r.ok !== undefined ? r : null
  } catch (e) {
    // 轮询失败静默 (服务重启间隙), 保留上次快照
  }
}

async function plugSwitch(on) {
  if (plugBusy.value) return
  plugBusy.value = true
  try {
    const r = await post(on ? '/api/plug/on' : '/api/plug/off', {})
    showToast(r && r.ok ? (on ? '已通电' : '已断电') : ('操作失败: ' + ((r && r.info || r && r.error) || '未知')), r && r.ok ? 'success' : 'error')
  } catch (e) {
    showToast('插座请求异常: ' + e.message, 'error')
  } finally {
    plugBusy.value = false
    fetchPlug()
  }
}

async function plugCycle() {
  if (plugBusy.value) return
  if (!window.confirm('将切断插座供电 10 秒后重新上电 (台架全部仪器断电重启)。确认执行?')) return
  plugBusy.value = true
  plugCycleBusy.value = true
  try {
    const r = await post('/api/plug/cycle', { off_sec: 10 })
    showToast(r && r.ok ? '整机重启完成 (已恢复供电)' : ('整机重启异常: ' + ((r && r.error || r && r.info) || '未知')), r && r.ok ? 'success' : 'error')
  } catch (e) {
    showToast('整机重启请求异常: ' + e.message, 'error')
  } finally {
    plugCycleBusy.value = false
    plugBusy.value = false
    fetchPlug()
  }
}

async function plugReconnect() {
  if (plugBusy.value || plug.value?.recovering) return
  plugBusy.value = true
  plugReconnectBusy.value = true
  try {
    const result = await plugRecoveryAPI.post('/api/plug/reconnect', {})
    showToast(result?.ok ? '插座通信已恢复' : (result?.error || result?.info || '通信恢复未确认'), result?.ok ? 'success' : 'error')
  } catch (error) {
    showToast('插座通信重连失败：' + error.message, 'error')
  } finally {
    plugReconnectBusy.value = false
    plugBusy.value = false
    fetchPlug()
  }
}

function resumePlugStatus() {
  if (plugTimer) return
  fetchPlug()
  plugTimer = setInterval(fetchPlug, 3000)
}
function pausePlugStatus() {
  if (plugTimer) clearInterval(plugTimer)
  plugTimer = null
}
onMounted(() => { resumePlugStatus(); loadSerialPorts() })
onActivated(resumePlugStatus)
onDeactivated(pausePlugStatus)
onUnmounted(pausePlugStatus)

const connectLabel = computed(() =>
  connectionAction.value === 'connect' ? '连接中...' : '全部连接'
)
const disconnectLabel = computed(() =>
  connectionAction.value === 'disconnect' ? '断开中...' : '全部断开'
)

// —— 连接/断开操作 (组件内聚): leading-edge guard + store 同步置位防连点竞态,
//    连接结果由状态灯展示，失败原因保留在按钮旁；插座主动操作保留独立提示。 ——
async function doConnect() {
  if (deviceStore.connInProgress) return
  deviceStore.setConnInProgress(true)
  connectionAction.value = 'connect'
  channelError.value = null
  connectionError.value = ''
  try {
    const r = await post('/api/connect', {})
    if (r && Array.isArray(r.results) && r.results.length) {
      deviceStore.setResults(r.results)  // store 内末尾复位 connInProgress
      const failed = r.results.filter(d => d.ok !== true)
      if (failed.length) connectionError.value = '连接未全部成功：' + failed.map(d =>
        `${deviceStore.devices[d.name]?.label || d.name || '未知设备'}：${d.error || d.info || '未确认连接成功'}`
      ).join('；')
    } else {
      connectionError.value = '连接失败：' + (r?.error || '服务器未返回有效的连接结果')
    }
  } catch (e) {
    connectionError.value = '连接异常：' + e.message
  } finally {
    connectionAction.value = ''
    deviceStore.setConnInProgress(false)  // 幂等复位 (覆盖无 results/异常路径)
  }
}

async function doDisconnect() {
  if (deviceStore.connInProgress) return
  deviceStore.setConnInProgress(true)
  connectionAction.value = 'disconnect'
  connectionError.value = ''
  try {
    const r = await post('/api/disconnect', {})
    if (r?.ok === true) deviceStore.setAllDisconnected()
    else connectionError.value = '断开未确认：' + (r?.error || '服务器未确认全部设备断开')
  } catch (e) {
    connectionError.value = '断开异常：' + e.message
  } finally {
    connectionAction.value = ''
    deviceStore.setConnInProgress(false)  // 幂等复位 (覆盖异常路径)
  }
}
</script>

<style scoped>
.device-panel { background: var(--bg-card); border-radius: var(--radius-card); padding: 20px; border: 1px solid var(--border-default); margin-bottom: 14px; max-width: 100%; box-sizing: border-box; }
.panel-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
.panel-heading .card-title { margin: 0; font-size: 14px; line-height: 22px; }
.panel-tools { display: flex; justify-content: flex-end; align-items: center; flex-wrap: wrap; gap: 8px; }
.connection-summary { color: var(--text-secondary); font-size: 13px; line-height: 20px; text-align: right; font-variant-numeric: tabular-nums; }
.dev-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); align-items: start; gap: 10px; min-width: 0; }
.dev-item { display: flex; align-items: flex-start; gap: 10px; min-width: 0; min-height: 88px; padding: 14px; border: 1px solid var(--border-default); border-radius: var(--radius-card); background: var(--bg-elevated); transition: border-color var(--dur-fast); }
.dev-item.connected { border-color: var(--border-primary); }
.dev-item:hover { border-color: var(--border-primary); }
.dev-indicator { flex: 0 0 auto; width: 8px; height: 8px; margin-top: 6px; border-radius: 50%; }
.dev-indicator.on { background: var(--success); }
.dev-indicator.off { background: var(--danger); }
.dev-info { flex: 1; min-width: 0; }
.dev-name { font-size: 13px; font-weight: 600; line-height: 20px; color: var(--text-primary); margin-bottom: 5px; overflow-wrap: anywhere; }
.dev-status { font-size: 13px; font-weight: 400; line-height: 20px; }
.dev-status.on { color: var(--success); }
.dev-status.off { color: var(--text-secondary); }
.dev-details { margin-top: 8px; color: var(--text-secondary); font-size: 13px; line-height: 20px; }
.dev-details summary { cursor: pointer; width: fit-content; }
.dev-details summary::marker { color: var(--text-muted); }
.dev-details p { margin: 8px 0 0; padding-top: 8px; border-top: 1px solid var(--border-default); font-size: 13px; line-height: 1.6; white-space: pre-wrap; overflow-wrap: anywhere; }
.device-empty { padding: 20px; text-align: center; color: var(--text-secondary); font-size: 13px; border: 1px dashed var(--border-default); border-radius: var(--radius-control); }
.plug-card { margin-top: 18px; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 16px; border: 1px solid var(--border-default); border-radius: var(--radius-card); background: var(--bg-elevated); }
.plug-card .dev-indicator { margin-top: 0; }
.plug-main { flex: 1; min-width: 180px; }
.plug-state { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; }
.plug-power { font-size: 13px; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
.plug-alert { margin-top: 8px; padding: 8px 10px; border-radius: var(--radius-control); color: var(--warning); background: var(--warning-bg); font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; }
.plug-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.plug-actions .btn { min-height: var(--control-height); padding: 5px 12px; border-radius: var(--radius-control); font-size: 13px; }
.btn-cycle { background: var(--bg-card); border: 1px solid var(--border-default); color: var(--text-primary); }
.btn-cycle:hover:not(:disabled) { border-color: var(--warning); }
.serial-binding { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; font-size: 12px; }
.serial-binding input { min-width: 0; width: 140px; max-width: 100%; min-height: 38px; padding: 8px 10px; box-sizing: border-box; border: 1px solid var(--border-default); border-radius: var(--radius-control, 12px); background: var(--bg-input); color: var(--text-primary); font: inherit; font-size: 13px; }
.serial-binding input[readonly] { color: var(--text-secondary); }
.channel-error { margin: 6px 0 0; font-size: 13px; color: var(--danger); overflow-wrap: anywhere; }
.dev-actions { display: flex; flex-wrap: wrap; gap: 8px; padding-top: 18px; margin-top: 18px; border-top: 1px solid var(--border-default); }
.dev-actions .btn { min-height: var(--control-height); min-width: 104px; border-radius: var(--radius-control); }
.device-panel .btn-blue { background: var(--button-primary, var(--accent-strong)); color: #fff; }
.device-panel .btn-red { background: var(--button-danger, var(--danger-strong)); color: #fff; }
.connection-error { margin-top: 12px; padding: 10px 12px; border: 1px solid var(--danger); border-radius: var(--radius-control); background: var(--danger-bg); color: var(--danger); font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; }
.serial-error { margin: 0 0 12px; }
.dev-details summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; border-radius: 2px; }
@media (max-width: 900px) { .dev-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 540px) {
  .device-panel { padding: 16px; }
  .panel-heading { align-items: baseline; gap: 12px; }
  .dev-grid { grid-template-columns: minmax(0, 1fr); }
  .dev-item { min-height: 76px; padding: 12px 14px; }
  .plug-main { min-width: 0; }
  .plug-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); width: 100%; }
  .dev-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .dev-actions .btn { min-width: 0; }
}
</style>
