<template>
  <div class="energy-efficiency test-page">
    <div class="page-header"><h1>七级能效测试</h1></div>

    <section class="card">
      <h2 class="card-title">产品参数</h2>
      <div v-if="standardsError" class="error-text" role="alert">{{ standardsError }} <button class="btn btn-sm" @click="loadStandards">重试</button></div>
      <fieldset :disabled="busy">
        <div class="form-row">
          <label>输出类型 <select v-model="form.product.output_type" aria-label="输出类型" @change="changeOutputType">
            <option value="fixed">单路固定输出</option><option value="adjustable">单口 PD 固定电压档位</option><option value="multiport">多口输出</option>
          </select></label>
          <label>产品用途 <select v-model="form.product.use_case" aria-label="产品用途">
            <option value="general">通用外置电源</option><option value="dc_ceiling_fan">直流吊扇专用</option>
            <option value="lighting">照明专用</option><option value="medical">医疗专用</option>
            <option value="industrial">工业专用</option><option value="other">其他用途</option>
          </select></label>
        </div>
        <div v-if="form.product.output_type === 'fixed'" class="form-row">
          <label>额定输出 <input v-model.number="form.product.rated_output_voltage" aria-label="额定输出电压 (V)" type="number" min="0.01" step="0.1" class="w-80"> <span class="unit">V</span></label>
          <label><input v-model.number="form.product.rated_output_current" aria-label="额定输出电流 (A)" type="number" min="0.001" step="0.1" class="w-80"> <span class="unit">A</span></label>
          <span class="rated-power">{{ energyFormat(ratedPower) }} W</span>
        </div>
        <EnergyMultiportSettings v-else-if="form.product.output_type === 'multiport'" :product="form.product" />
        <template v-else>
          <EnergyPdSettings v-model="form.product.output_profiles" />
          <div class="form-row profile-actions">
            <label>法规 USB-PD 定义 <select v-model="form.product.usb_pd_eligible" aria-label="USB-PD 定义适用性">
              <option :value="null">未确认</option><option :value="true">符合 USB-PD 定义</option><option :value="false">不符合</option>
            </select></label>
          </div>
        </template>
        <div class="form-row">
          <label>测量位置 <select v-model="form.product.measurement_point" aria-label="测量位置">
            <option value="cable_end">成品输出线缆末端</option><option value="usb_receptacle">USB 输出插座</option><option value="board">电源裸板输出端</option>
          </select></label>
          <label>随附输出线缆 <select v-model="form.product.output_cable_supplied" aria-label="厂家是否随附输出线缆">
            <option :value="true">厂家配线</option><option :value="false">厂家不配线</option>
          </select></label>
        </div>
        <div class="form-row">
          <label class="chk-label"><input v-model="form.rapidMode" type="checkbox"> 极速模式</label>
          <span v-if="form.rapidMode" class="hint">缩短测量流程，仅供调试</span>
        </div>
      </fieldset>
    </section>

    <section v-if="noLoadPending || noLoadConfirming || noLoadNotice || noLoadError" class="card no-load-card" aria-label="标准空载阶段" aria-live="polite">
      <div class="section-head"><h2 class="card-title">空载测量 <span v-if="noLoadPending?.state === 'waiting'" class="record-count">等待断开输出连接</span></h2>
        <button class="btn btn-outline" :disabled="noLoadLoading || noLoadConfirming" @click="refreshCheckpoint(true)">刷新空载状态</button></div>
      <template v-if="noLoadPending?.state === 'waiting'">
        <p>带载测量已结束。空载前请确认 <strong>DUT 输出端完全没有任何连接</strong>：拔掉 POWER-Z、电子负载，并断开输出电压测量线、万用表、示波器探头及其他测量/信号线。仅保留 AC 输入和输入功率计连接。</p>
        <p>确认输出端完全无连接后点击下方按钮，空载阶段只测交流输入有功功率 Pin。等待期间测试仍占用仪器，可停止测试。</p>
        <p v-if="noLoadPending.km003c_before_disconnect">断线前 KM003C 仪表端电压：{{ energyKmSample(noLoadPending.km003c_before_disconnect) }}。此读数不能证明 DUT 输出已断开。</p>
        <p v-if="noLoadPending.ac_groups?.length" class="hint">空载输入条件：<span v-for="(group, index) in noLoadPending.ac_groups" :key="index">{{ index ? '；' : '' }}{{ energyFormat(group.ac_v, 0) }} V / {{ energyFormat(group.ac_f, 0) }} Hz</span></p>
        <p v-if="noLoadRemaining !== null" class="hint">剩余确认时间：{{ Math.floor(noLoadRemaining / 60) }} 分 {{ noLoadRemaining % 60 }} 秒；超时将停止本次测试。</p>
        <button class="btn btn-blue no-load-confirm" :disabled="!canConfirmNoLoad" @click="noLoadCheckpoint.confirmDisconnected">{{ noLoadConfirming ? '正在提交确认…' : '已从 DUT 端断开输出，开始空载测量' }}</button>
      </template>
      <p v-if="noLoadNotice" role="status">{{ noLoadNotice }}</p>
      <p v-if="noLoadError" class="error-text" role="alert">{{ noLoadError }}</p>
    </section>

    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="!canStart" @click="startTest">▶ 开始七级能效测试</button>
        <button class="btn btn-red btn-stop" :disabled="!canStop" @click="session.stop">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting || !displayRecords.length || (busy && !!historyFile)" @click="exportXlsx">导出XLSX</button>
      </div>
      <div class="controls-right">
        <TestBackups :type="ENERGY_TEST_TYPE" label="七级能效测试" :running="busy" :selected-file="historyFile" @load="loadBackupRecords" @clear="restoreCurrentRecords" />
      </div>
    </div>
    <div v-if="displayStatus" class="status-bar" role="status"><span class="status-dot"></span>{{ displayStatus }}</div>
    <p v-if="recordsError" class="error-text" role="alert">{{ recordsError }}</p>

    <EnergyStandardResults :assessment="displayAssessment" :selected-ids="historyFile ? [] : standardIds" :standards="standards" :records="displayRecords" :loading="!historyFile && assessmentLoading" :error="displayAssessmentError" />

    <section class="card">
      <h2 class="card-title">七级能效测试记录 <span class="record-count">共 {{ displayRecords.length }} 条</span><span v-if="historyFile" class="history-note">历史回放</span></h2>
      <div v-if="displayRecords.length" class="table-wrap" role="region" aria-label="七级能效测试记录" tabindex="0">
        <table>
          <thead><tr>
            <th scope="col">序号</th><th scope="col">AC (V / Hz)</th><th scope="col">输出档 (V)</th><th v-if="showPorts" scope="col">端口测量</th>
            <th scope="col">负载 (%)</th><th scope="col">Pin (W)</th><th scope="col">Pout (W)</th><th scope="col">效率 (%)</th><th scope="col">PF</th>
            <th v-if="showKm" scope="col">KM003C 电压（切换前 / 积分前 / 后）</th><th scope="col">测量状态</th><th scope="col">时间</th>
          </tr></thead>
          <tbody><tr v-for="{ record, sourceIndex, ordinal } in visibleRecords" :key="sourceIndex">
            <td>{{ ordinal }}</td><td>{{ energyFormat(record.ac_v, 0) }} / {{ energyFormat(record.ac_f, 0) }}</td>
            <td>{{ record.combination_id || energyOutputLabel(record) }}</td><td v-if="showPorts">{{ energyPortResults(record) }}</td>
            <td>{{ energyFormat(record.load_percent, 0) }}</td><td>{{ energyFormat(record.pin, 3) }}</td>
            <td>{{ isEnergyNoLoadRecord(record) ? '—' : energyFormat(record.pout, 3) }}</td><td>{{ isEnergyNoLoadRecord(record) || record.load_percent === 0 ? '—' : energyFormat(record.eff) }}</td>
            <td>{{ energyFormat(record.pf, 3) }}</td><td v-if="showKm">{{ energyKmObservation(record) }}</td>
            <td class="reason-cell">{{ energyRecordStatus(record) }}</td><td class="time-cell">{{ record.timestamp || '—' }}</td>
          </tr></tbody>
        </table>
      </div>
      <p v-else class="hint">暂无测试记录</p>
      <div v-if="recordPages > 1" class="pagination"><button class="btn btn-outline" :disabled="recordPage <= 1" @click="recordPage--">上一页</button><span>{{ recordPage }} / {{ recordPages }}</span><button class="btn btn-outline" :disabled="recordPage >= recordPages" @click="recordPage++">下一页</button></div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useAPI } from '../composables/useAPI.js'
import { useUISync } from '../composables/useUISync.js'
import { useConfirm } from '../composables/useConfirm.js'
import { useToast } from '../composables/useToast.js'
import { useTestStore } from '../stores/test.js'
import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { useTestRecords } from '../features/tests/useTestRecords.js'
import { useTestExport } from '../features/tests/useTestExport.js'
import { orderedRecordRows } from '../features/tests/recordOrder.js'
import { createEnergyConfiguration } from '../features/tests/energyEfficiency/configuration.js'
import { createEnergyAssessment } from '../features/tests/energyEfficiency/assessment.js'
import { createEnergyNoLoadCheckpoint } from '../features/tests/energyEfficiency/noLoadCheckpoint.js'
import { ENERGY_TEST_TYPE, buildEnergyRequest, energyFormat, isEnergyNoLoadRecord, energyRecordStatus, energyKmObservation, energyKmSample, energyOutputLabel, selectableEnergyStandards } from '../features/tests/energyEfficiency/model.js'
import EnergyStandardResults from '../features/tests/energyEfficiency/EnergyStandardResults.vue'
import EnergyPdSettings from '../features/tests/energyEfficiency/EnergyPdSettings.vue'
import EnergyMultiportSettings from '../features/tests/energyEfficiency/EnergyMultiportSettings.vue'
import TestBackups from '../components/TestBackups.vue'
import '../styles/test-common.css'

defineOptions({ name: 'EnergyEfficiency' })
const { get, post } = useAPI(), { confirm } = useConfirm(), { showToast } = useToast()
const store = useTestStore()
const configuration = createEnergyConfiguration({ publish: value => publishParams(value) })
const { form } = configuration
configuration.load()
const { publishParams } = useUISync(ENERGY_TEST_TYPE, configuration.apply)
const standards = ref([]), standardsError = ref('')
const standardIds = computed(() => standards.value.map(standard => standard.id))
const records = ref([]), history = ref(null), recordPage = ref(1)
const historyFile = computed(() => history.value?.file || '')
const displayRecords = computed(() => history.value?.rows ?? records.value)
const showPorts = computed(() => displayRecords.value.some(record => (record.ports || record.port_results)?.length))
const showKm = computed(() => displayRecords.value.some(record => record.km003c_observation))
let disposed = false, standardGeneration = 0, assessmentTimer = null, checkpointTimer = null, checkpointRefreshVersion = 0
const ratedPower = computed(() => form.product.rated_output_voltage * form.product.rated_output_current)
function energyPortResults(record) {
  const ports = record.ports || record.port_results
  if (!Array.isArray(ports) || !ports.length) return '—'
  return ports.map(port => `${port.port_id}: ${energyFormat(port.voltage_v ?? port.voltage, 3)} V / ${energyFormat(port.current_a ?? port.current, 3)} A / ${energyFormat(port.power_w ?? port.pout ?? (Number.isFinite(port.voltage) && Number.isFinite(port.current) ? port.voltage * port.current : null), 3)} W`).join('；')
}
function changeOutputType() {
  if (form.product.measurement_point !== 'board') form.product.measurement_point = form.product.output_type === 'adjustable' ? 'usb_receptacle' : 'cable_end'
}
const assessmentReader = createEnergyAssessment({ get, readRecords: () => records.value, readTaskId: () => store.task.id })
const { assessment, error: assessmentError, loading: assessmentLoading } = assessmentReader
const displayAssessment = computed(() => history.value ? history.value.assessment : assessment.value)
const displayAssessmentError = computed(() => history.value
  ? (history.value.assessment ? '' : '服务未返回这份历史备份的能效判定')
  : assessmentError.value)
const recordController = useTestRecords(ENERGY_TEST_TYPE, { records })
const { error: recordsError } = recordController
const noLoadCheckpoint = createEnergyNoLoadCheckpoint({ get, post, readTask: () => store.task, readNow: () => store.now, applyTask: task => store.applyStatus({ task }) })
const { pending: noLoadPending, confirming: noLoadConfirming, loading: noLoadLoading, error: noLoadError, canConfirm: canConfirmNoLoad, notice: noLoadNotice, statusMessage: noLoadStatus, remainingSeconds: noLoadRemaining } = noLoadCheckpoint
watch([() => store.task.id, () => store.task.type, () => store.task.state], () => { noLoadCheckpoint.taskChanged(); refreshCheckpoint() })
watch(records, () => {
  assessmentReader.invalidate(); clearTimeout(assessmentTimer)
  assessmentTimer = setTimeout(() => { assessmentTimer = null; if (!disposed) assessmentReader.load() }, 400)
}, { deep: true, flush: 'sync' })
const session = useSingleTestSession(ENERGY_TEST_TYPE, {
  onRecord: row => { if (!disposed) recordController.receive(row) },
  reload: () => { refreshResults(); refreshCheckpoint() }, onDone: () => { refreshResults(); refreshCheckpoint() },
  events: { energy_efficiency_checkpoint: () => refreshCheckpoint() },
})
const { busy, isCurrent, canStop, statusMsg } = session
const canStart = computed(() => !busy.value && standardIds.value.length > 0)
const displayStatus = computed(() => {
  if (busy.value && !isCurrent.value) return '其他测试正在运行或收尾'
  return statusMsg.value || (busy.value ? noLoadStatus.value || '正在运行或收尾' : '')
})
const { exporting, exportXlsx } = useTestExport(ENERGY_TEST_TYPE, showToast, { backup: () => historyFile.value })
const pageSize = 10
const displayRows = computed(() => orderedRecordRows(displayRecords.value, { kind: ENERGY_TEST_TYPE }))
const recordPages = computed(() => Math.max(1, Math.ceil(displayRows.value.length / pageSize)))
const visibleRecords = computed(() => displayRows.value.slice((recordPage.value - 1) * pageSize, recordPage.value * pageSize))
watch(recordPages, pages => { recordPage.value = Math.min(recordPage.value, pages) })
function loadBackupRecords(rows, _params, file, _timestamp, savedAssessment) {
  if (busy.value || !Array.isArray(rows) || !file) return
  history.value = { rows, file, assessment: savedAssessment ?? null }
  recordPage.value = 1
}
function restoreCurrentRecords() { history.value = null; recordPage.value = 1 }
async function loadStandards() {
  const current = ++standardGeneration
  standardsError.value = ''
  try {
    const response = await get('/api/energy_efficiency/standards')
    if (disposed || current !== standardGeneration) return
    if (response?.ok !== true || !Array.isArray(response.standards) || !response.standards.length) throw new Error(response?.error || '标准列表为空')
    const available = selectableEnergyStandards(response.standards)
    if (!available.length) throw new Error('没有可用的能效标准')
    standards.value = available
  } catch (error) { if (!disposed && current === standardGeneration) standardsError.value = '标准加载失败：' + error.message }
}
async function refreshResults() {
  if (disposed) return false
  const loaded = await recordController.load()
  if (loaded && !disposed) { clearTimeout(assessmentTimer); assessmentTimer = null; await assessmentReader.load() }
  return loaded
}
async function refreshCheckpoint(clearError = false) {
  if (disposed) return false
  const current = ++checkpointRefreshVersion
  clearTimeout(checkpointTimer); checkpointTimer = null
  try { return await noLoadCheckpoint.load({ clearError }) }
  finally {
    if (!disposed && current === checkpointRefreshVersion && store.running && store.task.type === ENERGY_TEST_TYPE) {
      checkpointTimer = setTimeout(() => { checkpointTimer = null; refreshCheckpoint() }, 2000)
    }
  }
}
async function startTest() {
  if (!canStart.value) return
  if (records.value.length && !await confirm('开始新七级能效测试将替换本页现有记录。普通效率记录保留。确定继续？')) return
  if (disposed || !canStart.value) return
  let config
  try { config = buildEnergyRequest(form, standardIds.value) } catch (error) { session.rejectStart(error.message); return }
  const previous = records.value.slice()
  restoreCurrentRecords()
  session.begin(); recordController.resetLocal(); assessmentReader.invalidate()
  try {
    const response = await session.postStart(config)
    if (disposed) return
    if (response?.ok !== true) throw new Error(response?.error || '启动请求未被接受')
    session.announceStart(response, '七级能效测试已启动，正在按标准计划采集')
  } catch (error) {
    if (!disposed) { records.value = previous; session.failStart(error); await refreshResults() }
  }
}
onMounted(async () => { refreshCheckpoint(); await loadStandards(); if (!disposed) await refreshResults() })
onUnmounted(() => { disposed = true; standardGeneration++; checkpointRefreshVersion++; clearTimeout(assessmentTimer); clearTimeout(checkpointTimer); configuration.dispose(); assessmentReader.dispose(); noLoadCheckpoint.dispose() })
</script>

<style scoped>
.energy-efficiency { max-width: 1200px; padding: 16px; margin: 0 auto; }
fieldset { border: 0; padding: 0; margin: 0; min-width: 0; }
.rated-power { font-size: 13px; color: var(--accent); font-weight: 600; }
.hint { line-height: 1.7; }
.section-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
.section-head .card-title { margin: 0; }
.profile-actions { margin-top: 12px; }
.test-page td.reason-cell { white-space: normal; min-width: 150px; overflow-wrap: anywhere; }
.history-note { color: var(--warning); font-size: 12px; }
.error-text { color: var(--danger); font-size: 13px; line-height: 1.7; }
.no-load-card { border-color: var(--accent) !important; }
.no-load-card p { color: var(--text-secondary); font-size: 13px; line-height: 1.7; }
.no-load-card .error-text { color: var(--danger); }
.no-load-confirm { white-space: normal !important; }
@media (max-width: 640px) {
  .energy-efficiency { padding: 12px; }
  .test-page .card { padding: 14px; }
  .test-page .form-row label { max-width: 100%; }
  .test-page .form-row select { max-width: 100%; }
}
</style>
