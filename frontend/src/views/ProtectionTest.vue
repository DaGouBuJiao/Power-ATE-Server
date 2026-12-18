<template>
  <div class="test-page protection-page">
    <div class="page-header"><h1>{{ title }}</h1></div>
    <section class="card">
      <h2 class="card-title">电子负载 — 测试模式</h2>
      <fieldset :disabled="busy" class="parameter-grid">
        <div class="form-row">
          <div role="group" aria-label="电子负载测试模式" class="mode-group">
            <button type="button" :aria-pressed="form.protocol === 'adapter'" :class="['mode-btn', form.protocol === 'adapter' && 'active']" @click="form.protocol = 'adapter'">适配器模式</button>
            <button type="button" :aria-pressed="form.protocol !== 'adapter'" :class="['mode-btn', form.protocol !== 'adapter' && 'active']" @click="form.protocol = fastProtocol">快充模式</button>
          </div>
        </div>
        <div v-if="form.protocol !== 'adapter'" class="form-row">
          <label for="protection-protocol">快充协议:</label>
          <select id="protection-protocol" v-model="form.protocol" class="w-80">
            <option value="pd">PD模式</option><option value="qc">QC模式</option><option value="ufcs">UFCS模式</option>
          </select>
        </div>
        <label v-if="form.protocol === 'qc'">测试电压 (V)
          <select v-model.number="form.rated_voltage"><option v-for="voltage in [5, 9, 12, 20]" :key="voltage" :value="voltage">{{ voltage }}</option></select>
        </label>
        <label v-if="!supportsAuto">额定输出电流 (A)
          <input v-model.number="form.rated_current" type="number" min="0.01" step="0.1">
        </label>
      </fieldset>
    </section>
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="busy" @click="start">▶ 开始{{ type === 'brown' ? 'Brown-in/out测试' : '输出短路测试' }}</button>
        <button class="btn btn-red btn-stop" :disabled="!canStop" @click="session.stop">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting || !displayRecords.length || (busy && !!historyFile)" @click="exportXlsx">导出XLSX</button>
      </div>
      <div class="controls-right">
        <TestBackups :type="type" :label="title" :running="busy" :selected-file="historyFile" @load="loadBackupRecords" @clear="restoreCurrentRecords" />
      </div>
    </div>
    <div v-if="displayStatus" class="status-bar" role="status"><span class="status-dot"></span>{{ displayStatus }}</div>
    <p v-if="error" class="error-text" role="alert">{{ error }}</p>
    <section class="card">
      <h2 class="card-title">测试记录 <span class="record-count">共 {{ displayRecords.length }} 条</span>
        <span v-if="historyFile" class="history-note">历史回放</span>
      </h2>
      <div v-if="displayRecords.length" class="mobile-records">
        <article v-for="{ record, sourceIndex, ordinal } in visible" :key="sourceIndex" class="record-card">
          <div class="record-heading"><strong>#{{ ordinal }}</strong><strong>{{ protectionResult(record) }}</strong></div>
          <div v-if="type === 'brown'" class="record-measurements"><span>Brown-in <strong>{{ measurement(record.brown_in_v, 'V', brownVoltage) }}</strong></span><span>Brown-out <strong>{{ measurement(record.brown_out_v, 'V', brownVoltage) }}</strong></span></div>
          <div v-else class="record-measurements">
            <span>{{ display(record.ac_v) }} V / {{ display(record.ac_f) }} Hz<strong v-if="record.pre_short_load">{{ record.pre_short_load }}</strong></span>
            <span>60 秒平均 Pin <strong>{{ measurement(record.pin_avg_w, 'W') }}</strong></span>
            <span v-if="hasOwn(record, 'vds_peak_v')">原边 Vds 峰值 <strong>{{ measurement(record.vds_peak_v, 'V', brownVoltage) }}</strong></span>
          </div>
          <button v-if="type === 'short_power' && screenshotRecordState(record).source" type="button" class="btn btn-outline btn-sm shot-mobile" @click="openScreenshot(record)">查看波形</button>
          <p v-if="record.timestamp" class="record-meta">{{ record.timestamp }}</p>
          <p v-if="protectionFailureReason(record)" class="error-text">{{ protectionFailureReason(record) }}</p>
        </article>
      </div>
      <div v-if="displayRecords.length" aria-label="测试记录" role="region" tabindex="0" class="table-wrap desktop-records">
        <table>
          <thead><tr><th scope="col">序号</th><th v-for="column in columns" :key="column[0]" scope="col">{{ column[1] }}</th><th v-if="type === 'short_power'" scope="col">波形</th><th scope="col">结果</th><th scope="col">时间</th></tr></thead>
          <tbody>
            <tr v-for="{ record, sourceIndex, ordinal } in visible" :key="sourceIndex">
              <td>{{ ordinal }}</td>
              <td v-for="[key, , format = display] in columns" :key="key">{{ format(record[key]) }}</td>
              <td v-if="type === 'short_power'">
                <button v-if="screenshotRecordState(record).source" type="button" class="shot-thumb" :aria-label="`查看第 ${ordinal} 点短路波形`" @click="openScreenshot(record)"><ScreenshotImage :src="screenshotRecordState(record).source" compact lazy alt="短路波形" /></button>
                <span v-else>—</span>
              </td>
              <td class="result-cell">{{ protectionResult(record) }}<p v-if="protectionFailureReason(record)" class="error-text">{{ protectionFailureReason(record) }}</p></td>
              <td class="time-cell">{{ display(record.timestamp) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="!displayRecords.length" class="hint">暂无测试记录</p>
      <div v-if="pages > 1" class="pagination">
        <button class="btn btn-outline" :disabled="page <= 1" @click="page--">上一页</button>
        <span>{{ page }} / {{ pages }}</span>
        <button class="btn btn-outline" :disabled="page >= pages" @click="page++">下一页</button>
      </div>
    </section>
    <div v-if="screenshotModal.show" class="screenshot-modal" @click.self="closeScreenshot">
      <section ref="screenshotDialog" class="protection-shot-dialog" role="dialog" aria-modal="true" aria-labelledby="short-power-waveform-title" tabindex="-1">
        <header class="shot-header"><strong id="short-power-waveform-title">{{ screenshotModal.record.pre_short_load }} · {{ display(screenshotModal.record.ac_v) }} V / {{ display(screenshotModal.record.ac_f) }} Hz</strong><button class="btn btn-outline btn-sm" type="button" @click="closeScreenshot">关闭</button></header>
        <ScreenshotImage :src="screenshotUrl" alt="输出短路原边 Vds 波形" />
      </section>
    </div>
  </div>
</template>
<script setup>
import { computed,onMounted,onUnmounted,reactive,ref,watch } from 'vue'
import '../styles/test-common.css'
import { useUISync } from '../composables/useUISync.js'
import { brownVoltage, protectionResult, protectionFailureReason } from '../features/tests/protectionPresentation.js'
import { orderedRecordRows } from '../features/tests/recordOrder.js'
import TestBackups from '../components/TestBackups.vue'
import { useToast } from '../composables/useToast.js'
import { useRoute } from 'vue-router'
import ScreenshotImage from '../components/ScreenshotImage.vue'
import { createScreenshotModal } from '../features/screenshots/modal.js'
import { screenshotRecordState } from '../features/screenshots/recordState.js'
import { useDialogFocus } from '../composables/useDialogFocus.js'
import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { useTestRecords } from '../features/tests/useTestRecords.js'
import { useTestExport } from '../features/tests/useTestExport.js'
import { createParameterStorage } from '../features/tests/parameterStorage.js'
const route=useRoute(), type=route.meta.canonicalTestType || route.path.slice(1)
const title=type==='brown'?'Brown-in/out测试':'输出短路测试'
const storage=createParameterStorage(type)
const saved = storage.load()
const form=reactive({ auto_rated:true,protocol:'pd',rated_voltage:20,rated_current:3.25,frequency:50,step_voltage:1,max_voltage:90,brown_in_limit:85,brown_out_limit:75,ac_points:[{voltage:90,frequency:60},{voltage:264,frequency:50}],...saved })
const hasOwn = (value, key) => Object.prototype.hasOwnProperty.call(value, key)
if (saved && !hasOwn(saved, 'auto_rated')) form.auto_rated = false
const { publishParams } = useUISync(type, value => {
  // Legacy snapshots with explicit ratings represent manual configuration.
  if (!hasOwn(value, 'auto_rated') && (hasOwn(value, 'rated_voltage') || hasOwn(value, 'rated_current'))) form.auto_rated = false
  for (const key of Object.keys(form)) {
    if (hasOwn(value, key)) form[key] = value[key]
  }
})
watch(form, value => { storage.save(value); publishParams(JSON.parse(JSON.stringify(value))) }, { deep: true })
onUnmounted(()=>storage.flush())
const supportsAuto = computed(() => ['pd', 'ufcs'].includes(form.protocol))
const fastProtocol = ref(form.protocol === 'adapter' ? 'pd' : form.protocol)
watch(() => form.protocol, value => { if (value !== 'adapter') fastProtocol.value = value })
const records=ref([]),page=ref(1),controller=useTestRecords(type,{records}),{error}=controller
const history = ref(null)
const historyFile = computed(() => history.value?.file || '')
const displayRecords = computed(() => history.value?.rows ?? records.value)
const { showToast } = useToast()
const screenshotDialog = ref(null)
const { screenshotModal, screenshotUrl, openScreenshot, closeScreenshot } = createScreenshotModal()
useDialogFocus(() => screenshotModal.value.show, screenshotDialog, { onEscape: closeScreenshot })
function loadBackupRecords(rows, _params, file) {
  if (busy.value || !Array.isArray(rows) || !file) return
  history.value = { rows, file }
  page.value = 1
}
function restoreCurrentRecords() { history.value = null; page.value = 1 }
const session=useSingleTestSession(type,{onRecord:controller.receive,reload:controller.load,onDone:controller.load})
const { busy, isCurrent, canStop, statusMsg } = session
const { exporting, exportXlsx } = useTestExport(type, showToast, { backup: () => historyFile.value })
const displayStatus = computed(() => {
  if (busy.value && !isCurrent.value) return '其他测试正在运行或收尾'
  return statusMsg.value || (busy.value ? '正在运行或收尾' : '')
})
const columns = type === 'brown' ? [['brown_in_v', 'Brown-in (V)', brownVoltage], ['brown_out_v', 'Brown-out (V)', brownVoltage]]
  : [['ac_v', 'AC (V)'], ['ac_f', '频率 (Hz)'], ['pre_short_load', '工况'], ['pin_avg_w', '60 秒平均 Pin (W)'], ['vds_peak_v', '原边 Vds 峰值 (V)', brownVoltage]]
const pageSize = 10
const displayRows = computed(() => orderedRecordRows(displayRecords.value, { kind: type }))
const pages = computed(() => Math.max(1, Math.ceil(displayRows.value.length / pageSize)))
const visible = computed(() => displayRows.value.slice((page.value - 1) * pageSize, page.value * pageSize))
watch(pages,value=>{page.value=Math.min(page.value,value)})
function display(value) { return value == null || (typeof value === 'number' && !Number.isFinite(value)) ? '—' : String(value) }
function measurement(value, unit, format = display) {
  const formatted = format(value)
  return formatted === '—' ? formatted : `${formatted} ${unit}`
}
async function start() {
  if (busy.value) return
  const automatic = supportsAuto.value
  if (!automatic && (!Number.isFinite(form.rated_current) || form.rated_current <= 0)) {
    return session.rejectStart('请填写有效的额定输出电流')
  }
  if (form.protocol === 'qc' && ![5, 9, 12, 20].includes(form.rated_voltage)) return session.rejectStart('请选择有效的测试电压')
  const payload = automatic ? { protocol: form.protocol, auto_rated: true }
    : form.protocol === 'adapter' ? { protocol: 'adapter', auto_voltage: true, auto_rated: false, rated_current: form.rated_current }
      : { protocol: form.protocol, auto_rated: false, rated_voltage: form.rated_voltage, rated_current: form.rated_current }
  if (type === 'short_power') {
    Object.assign(payload, { ac_points: [{ voltage: 90, frequency: 60 }, { voltage: 264, frequency: 50 }], integration_seconds: 60 })
  }
  restoreCurrentRecords()
  session.begin()
  try {
    const response = await session.postStart(payload)
    session.announceStart(response, '测试已启动')
    await controller.load()
  } catch (failure) { session.failStart(failure) }
}
onMounted(controller.load)
</script>
<style scoped>
.protection-page { max-width: 1200px; padding: 16px; margin: 0 auto; }
.parameter-grid { border: 0; margin: 0; padding: 0; min-width: 0; }
.parameter-grid > label { display: inline-flex; align-items: center; gap: 8px; margin: 8px 16px 0 0; color: var(--text-secondary); font-size: 13px; }
.parameter-grid input:not([type="checkbox"]) { width: 100px; }
.test-page td.result-cell { white-space: normal; max-width: 320px; overflow-wrap: anywhere; }
.result-cell .error-text { margin: 3px 0 0; }
.history-note { color: var(--warning); font-size: 12px; }
.mobile-records { display: none; }
.record-card { padding: 16px 0; border-bottom: 1px solid var(--border-default); }
.record-card:last-child { border-bottom: 0; padding-bottom: 0; }
.record-heading, .record-measurements { display: flex; justify-content: space-between; gap: 12px; }
.record-measurements { flex-wrap: wrap; margin-top: 14px; }
.record-measurements span { display: flex; flex-direction: column; gap: 5px; }
.record-meta { color: var(--text-secondary); line-height: 1.6; font-size: 13px; }
.record-card .error-text { overflow-wrap: anywhere; }
.shot-thumb { display: inline-block; width: 100px; padding: 0; border: 0; background: none; cursor: pointer; }
.shot-mobile { margin-top: 12px; }
.protection-shot-dialog { width: min(1040px, 94vw); max-height: 92vh; overflow: auto; background: var(--bg-card); border: 1px solid var(--border-default); border-radius: 12px; padding: 12px; }
.shot-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
.protection-shot-dialog :deep(img) { display: block; max-width: 100%; max-height: 78vh; width: auto; height: auto; margin: 0 auto; object-fit: contain; }
@media (max-width: 600px) { .protection-page { padding: 12px; } .desktop-records { display: none; } .mobile-records { display: block; } }
</style>
