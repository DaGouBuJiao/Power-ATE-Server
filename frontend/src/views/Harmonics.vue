<template>
  <div class="test-page harmonics-page">
    <div class="page-header"><h1>{{ definition.label }}</h1></div>
    <section class="card">
      <h2 class="card-title">测试工况</h2>
      <form id="harmonics-config" novalidate @submit.prevent="start">
        <fieldset :disabled="busy" class="config-fields">
          <div class="form-row">
            <div class="mode-group" role="group" aria-label="测试模式">
              <button type="button" class="mode-btn" :class="{ active: form.protocol === 'adapter' }"
                :aria-pressed="form.protocol === 'adapter'" @click="form.protocol = 'adapter'">适配器模式</button>
              <button type="button" class="mode-btn" :class="{ active: form.protocol === 'pd' }"
                :aria-pressed="form.protocol === 'pd'" @click="form.protocol = 'pd'">PD 模式</button>
            </div>
          </div>
          <div class="config-values">
            <label>
              输入电压 (V)
              <input v-model.number="form.ac_v" type="number" step="any" :min="HARMONICS_LIMITS.ac_v[0]" :max="HARMONICS_LIMITS.ac_v[1]" required>
            </label>
            <label>
              输入频率 (Hz)
              <input v-model.number="form.ac_f" type="number" step="any" :min="HARMONICS_LIMITS.ac_f[0]" :max="HARMONICS_LIMITS.ac_f[1]" required>
            </label>
            <label v-if="form.protocol === 'pd'">
              PD 固定档位
              <select v-model.number="form.voltage">
                <option v-for="voltage in HARMONICS_PD_VOLTAGES" :key="voltage" :value="voltage">{{ voltage }} V</option>
              </select>
            </label>
            <label>
              负载电流 (A)
              <input v-model.number="form.current_a" type="number" step="any" :min="HARMONICS_LIMITS.current_a[0]" :max="form.protocol === 'pd' ? HARMONICS_PD_MAX_CURRENT : HARMONICS_LIMITS.current_a[1]" required>
            </label>
          </div>
        </fieldset>
      </form>
    </section>

    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" type="submit" form="harmonics-config" :disabled="busy || clearing">▶ 开始谐波测试</button>
        <button class="btn btn-red btn-stop" type="button" :disabled="!canStop" @click="session.stop">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" type="button" :disabled="exporting || !displayRecords.length || (busy && !!historyFile)" @click="exportXlsx">导出XLSX</button>
      </div>
      <div class="controls-right">
        <span v-if="testDuration" class="test-timer">⏱ {{ testDuration }}</span>
        <TestBackups :type="type" :label="definition.label" :running="busy || clearing" :selected-file="historyFile"
          @load="loadBackupRecords" @clear="restoreCurrentRecords" />
      </div>
    </div>
    <div v-if="displayStatus" class="status-bar" role="status"><span class="status-dot"></span>{{ displayStatus }}</div>

    <section class="card">
      <div class="records-header">
        <h2 class="card-title">测试记录 <span class="record-count">共 {{ displayRecords.length }} 条</span>
          <span v-if="historyFile" class="history-label">历史回放</span>
        </h2>
        <button v-if="records.length && !historyFile" class="btn btn-outline btn-sm" type="button" :disabled="busy || clearing" @click="clearCurrentRecords">清空</button>
      </div>
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
      <p v-if="loading && !displayRecords.length" class="hint" role="status">正在读取测试记录…</p>
      <p v-else-if="!displayRecords.length && !error" class="hint">暂无测试记录</p>
      <div v-if="displayRecords.length" class="table-wrap" role="region" aria-label="谐波测试记录" tabindex="0">
        <table>
          <thead>
            <tr>
              <th scope="col">序号</th><th scope="col">AC 档</th><th scope="col">输出档位</th>
              <th scope="col">负载 (A)</th><th scope="col">Pin (W)</th><th scope="col">PF</th>
              <th scope="col">THDI (%)</th><th scope="col">采集质量</th><th scope="col">时间</th>
              <th scope="col">谐波明细</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(record, index) in displayRecords" :key="index" :class="{ 'selected-record': index === selectedIndex }">
              <td>{{ record.n ?? index + 1 }}</td>
              <td>{{ valueText(record.ac_v) }} V / {{ valueText(record.ac_f) }} Hz</td>
              <td>{{ record.pd_v > 0 ? `PD ${record.pd_v} V` : '适配器' }}</td>
              <td>{{ valueText(record.current_a, 3) }}</td>
              <td>{{ valueText(record.pin_w, 3) }}</td>
              <td>{{ valueText(record.pf, 4) }}</td>
              <td>{{ valueText(record.thdi_pct, 2) }}</td>
              <td>{{ record.valid === true ? '有效' : '无效' }}</td>
              <td>{{ record.timestamp || '—' }}</td>
              <td>
                <button type="button" class="btn btn-outline btn-sm" :aria-pressed="index === selectedIndex"
                  :aria-label="`查看第 ${record.n ?? index + 1} 点谐波明细`" @click="selectedRecordIndex = index">查看</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <template v-if="selectedRecord">
        <p v-if="selectedRecord.quality_reason" class="error-text">{{ selectedRecord.quality_reason }}</p>
        <div v-if="detailRows.length" class="harmonic-detail">
          <h3 class="card-title">第 {{ selectedRecord.n ?? selectedIndex + 1 }} 点 · 输入电流谐波</h3>
          <figure v-if="hasSpectrum" class="spectrum">
            <figcaption>2–40 次谐波 · 相对基波 (%)</figcaption>
            <div class="spectrum-scroll">
              <div class="spectrum-frame" aria-hidden="true">
                <div class="spectrum-axis"><span>{{ scale }}</span><span>0</span></div>
                <div class="spectrum-bars">
                  <div v-for="row in spectrumRows" :key="row.order" class="spectrum-column"
                    :title="`${row.order} 次：${valueText(row.percent_fundamental, 3)}%`">
                    <span v-if="row.percent_fundamental != null" class="spectrum-bar" :style="{ height: spectrumHeight(row) }"></span>
                    <span v-if="row.order === 2 || row.order % 5 === 0" class="spectrum-tick">{{ row.order }}</span>
                  </div>
                </div>
              </div>
            </div>
          </figure>
          <div class="table-wrap detail-table" role="region" aria-label="各次输入电流谐波有效值与基波占比" tabindex="0">
            <table>
              <thead><tr><th scope="col">次数</th><th scope="col">有效值 (A RMS)</th><th scope="col">相对基波 (%)</th></tr></thead>
              <tbody>
                <tr v-for="row in detailRows" :key="row.order">
                  <td>{{ row.order === 1 ? '1（基波）' : row.order }}</td>
                  <td>{{ valueText(row.current_a, 6) }}</td>
                  <td>{{ valueText(row.percent_fundamental, 3) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import TestBackups from '../components/TestBackups.vue'
import { useConfirm } from '../composables/useConfirm.js'
import { useToast } from '../composables/useToast.js'
import { useUISync } from '../composables/useUISync.js'
import { harmonicRows, harmonicsConfig, HARMONICS_LIMITS, HARMONICS_PD_MAX_CURRENT, HARMONICS_PD_VOLTAGES } from '../features/tests/harmonicsModel.js'
import { createParameterStorage } from '../features/tests/parameterStorage.js'
import { recordOrderNumber } from '../features/tests/recordOrder.js'
import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { useTestExport } from '../features/tests/useTestExport.js'
import { useTestRecords } from '../features/tests/useTestRecords.js'
import '../styles/test-common.css'

const type = 'harmonics'
const storage = createParameterStorage(type)
const form = reactive({ protocol: 'adapter', ac_v: 220, ac_f: 50, voltage: 20, current_a: '' })
function applyParams(params) {
  for (const key of Object.keys(form)) {
    if (params && Object.prototype.hasOwnProperty.call(params, key)) form[key] = params[key]
  }
}
applyParams(storage.load())
const { publishParams } = useUISync(type, applyParams)
watch(form, value => {
  const snapshot = { ...value }
  storage.save(snapshot)
  publishParams(snapshot)
})
onUnmounted(storage.flush)

const controller = useTestRecords(type)
const { records, loading, clearing, error } = controller
const session = useSingleTestSession(type, {
  onRecord: controller.receive,
  reload: controller.load,
  onDone: controller.load,
})
const { definition, busy, isCurrent, canStop, statusMsg, testDuration } = session
const displayStatus = computed(() => busy.value && !isCurrent.value ? '其他测试正在运行或收尾' : statusMsg.value)

const history = ref(null)
const historyFile = computed(() => history.value?.file || '')
const displayRecords = computed(() => history.value?.rows ?? records.value)
const selectedRecordIndex = ref(null)
const selectedIndex = computed(() => selectedRecordIndex.value != null && selectedRecordIndex.value < displayRecords.value.length
  ? selectedRecordIndex.value : displayRecords.value.length - 1)
const selectedRecord = computed(() => displayRecords.value[selectedIndex.value])
const detailRows = computed(() => {
  const rows = selectedRecord.value?.harmonics
  return Array.isArray(rows) && rows.length ? harmonicRows(rows) : []
})
const spectrumRows = computed(() => detailRows.value.slice(1))
const hasSpectrum = computed(() => spectrumRows.value.some(row => row.percent_fundamental != null))
const scale = computed(() => Math.max(1, Math.ceil(Math.max(...spectrumRows.value.map(row => row.percent_fundamental ?? 0)))))
function spectrumHeight(row) { return Math.max(0, row.percent_fundamental) / scale.value * 100 + '%' }
function valueText(value, digits = null) {
  const number = recordOrderNumber(value)
  if (number == null) return '—'
  if (digits == null) return String(number)
  if (number !== 0 && Math.abs(number) < 10 ** -digits) return number.toExponential(2)
  return number.toFixed(digits)
}

const { showToast } = useToast()
const { confirm } = useConfirm()
const { exporting, exportXlsx } = useTestExport(type, showToast, { backup: () => historyFile.value })
function loadBackupRecords(rows, _params, file) {
  if (busy.value || clearing.value || !Array.isArray(rows) || !file) return
  history.value = { rows, file }
  selectedRecordIndex.value = null
}
function restoreCurrentRecords() {
  history.value = null
  selectedRecordIndex.value = null
}
async function clearCurrentRecords() {
  if (busy.value || clearing.value || historyFile.value) return
  if (await confirm('清空当前谐波测试记录？')) {
    if (await controller.clear()) selectedRecordIndex.value = null
  }
}
async function start() {
  if (busy.value || clearing.value) return
  const { config, error: invalid } = harmonicsConfig(form)
  if (invalid) return session.rejectStart(invalid)
  restoreCurrentRecords()
  session.begin()
  try {
    const response = await session.postStart(config)
    if (response.ok !== true) throw new Error(response.error || '启动请求未被接受')
    session.announceStart(response, '谐波测试已启动')
    await controller.load()
  } catch (failure) {
    session.failStart(failure)
  }
}
onMounted(controller.load)
</script>

<style scoped>
.harmonics-page { max-width: 1200px; padding: 16px; margin: 0 auto; }
.config-fields { min-width: 0; padding: 0; margin: 0; border: 0; }
.config-values { display: flex; align-items: end; gap: 10px 20px; flex-wrap: wrap; }
.config-values label { display: flex; gap: 5px; flex-direction: column; font-size: 13px; color: var(--text-secondary); }
.config-values input, .config-values select { width: 108px; }
.records-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; margin-bottom: 12px; }
.records-header .card-title { margin-bottom: 0; }
.history-label { color: var(--warning); font-size: 12px; }
.selected-record { background: var(--accent-bg); }
.harmonic-detail { margin-top: 18px; }
.spectrum { margin: 0 0 16px; }
.spectrum figcaption { color: var(--text-secondary); font-size: 13px; margin-bottom: 8px; }
.spectrum-scroll { overflow-x: auto; }
.spectrum-frame { min-width: 405px; display: flex; gap: 8px; padding-bottom: 20px; font: 11px var(--font-mono); color: var(--text-secondary); }
.spectrum-axis { display: flex; flex-direction: column; justify-content: space-between; text-align: right; }
.spectrum-bars { flex: 1; display: grid; grid-template-columns: repeat(39, minmax(0, 1fr)); gap: 2px; height: 115px; border-block: 1px solid var(--border-default); }
.spectrum-column { position: relative; display: flex; justify-content: center; align-items: flex-end; }
.spectrum-bar { width: min(12px, 90%); background: var(--accent); border-radius: 2px 2px 0 0; }
.spectrum-tick { position: absolute; top: 100%; padding-top: 3px; }
.detail-table { max-height: 24rem; overflow: auto; }
.detail-table th { position: sticky; top: 0; background: var(--bg-elevated); }
@media (max-width: 600px) { .harmonics-page { padding: 12px; } }
</style>
