<template>
  <div class="ripple test-page">
    <div class="page-header">
    <h1>纹波测试</h1>
    </div>

    <fieldset class="parameter-fields" :disabled="running || viewingHistory">
    <!-- AC 电压/频率组 -->
    <div class="card">
      <h2 class="card-title">AC Source — 6组电压/频率配置</h2>
      <div class="vf-groups">
        <div v-for="(g, i) in vfGroups" :key="i" class="form-row vf-row">
          <label class="chk-label vf-label">
            <input type="checkbox" v-model="g.enabled" @change="saveConfig"> 第{{ i + 1 }}组
          </label>
          <input v-model.number="g.v" type="number" placeholder="V" min="0" max="300" class="w-70" @change="saveConfig" :aria-label="`第${i + 1}组 AC 输入电压 (V)`">
          <span class="unit">V</span>
          <input v-model.number="g.f" type="number" placeholder="Hz" min="45" max="65" class="w-55" @change="saveConfig" :aria-label="`第${i + 1}组 AC 输入频率 (Hz)`">
          <span class="unit">Hz</span>
        </div>
      </div>
    </div>

    <!-- 测试模式切换 -->
    <div class="card">
      <h2 class="card-title">电子负载 — 测试模式</h2>
      <div class="form-row">
        <div role="group" aria-label="电子负载测试模式" class="mode-group">
          <button type="button" :aria-pressed="testMode === 'adapter'" :class="['mode-btn', testMode === 'adapter' && 'active']" @click="testMode = 'adapter'; saveConfig()">适配器模式</button>
          <button type="button" :aria-pressed="testMode === 'pd'" :class="['mode-btn', testMode === 'pd' && 'active']" @click="testMode = 'pd'; saveConfig()">快充模式</button>
        </div>
      </div>
      <div v-if="testMode === 'pd'" class="form-row" style="margin-top: 6px;">
        <label>快充协议:</label>
        <select aria-label="快充协议" v-model="fastChargeProtocol" class="w-80" @change="onFastChargeProtocolChange">
          <option value="pd">PD模式</option>
          <option value="qc">QC模式</option>
          <option value="ufcs">UFCS模式</option>
        </select>
      </div>
    </div>

    <!-- 适配器模式: 电流点设置 -->
    <div v-if="testMode === 'adapter'" class="card">
      <h2 class="card-title">
        <span>适配器模式 - 负载电流点</span>
      </h2>
      <div class="form-row">
        <label>额定电流</label>
        <input aria-label="额定电流 (A)" v-model.number="ratedCurrent" type="number" step="0.1" min="0.1" class="w-70" @input="autoGenCurrents">
        <span class="unit">A</span>
      </div>
      <div class="form-row cur-points-row">
        <label style="width:42px;">电流点</label>
        <label v-for="(cp, i) in adapterCurrents" :key="i" class="chk-label cur-point-item">
          <input :aria-label="`选择第${i + 1}个电流点`" type="checkbox" v-model="cp.checked" @change="saveConfig">
          <input :aria-label="`第${i + 1}个电流点 (A)`" v-model.number="cp.value" type="number" step="any" class="w-70" @change="saveConfig">A
        </label>
      </div>
    </div>

    <!-- PD模式: PD电流设置表 -->
    <div v-if="testMode === 'pd' && fastChargeProtocol === 'pd'" class="card">
      <h2 class="card-title">
        <span>协议诱骗器 (KM003C) — 电流设置表</span>
      </h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>额定功率:</label>
        <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" class="w-80" @change="autoFillPDPower">
          <option :value="0">自定义</option>
          <option :value="18">18W</option>
          <option :value="20">20W</option>
          <option :value="30">30W</option>
          <option :value="33">33W</option>
          <option :value="45">45W</option>
          <option :value="60">60W</option>
          <option :value="65">65W</option>
          <option :value="100">100W</option>
          <option :value="140">140W</option>
          <option :value="180">180W</option>
          <option :value="240">240W</option>
        </select>
      </div>
      <div class="pd-table-wrap">
      <table class="pd-cur-table">
        <thead>
          <tr>
            <th scope="col">电压</th>
            <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
              <label class="pct-label">
                <input type="checkbox" v-model="pct.checked" @change="onPctCheckChange(j)">
                {{ pct.val === 0 ? '0%' : (pct.val * 100) + '%' }}
              </label>
            </th>
            <th scope="col">满载(A)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, index) in pdGroupRows" :key="row.id || index" :class="{ 'pd-row-disabled': !row.checked }">
            <td>
              <PdVoltageGroup :row="row" :rows="pdGroupRows" :custom="pdRatedPower === 0" @check="checkPdGroup(row, $event)" @change="changePdGroup(row, $event)" @remove="removePdGroup(row)" />
            </td>
            <td v-for="(pct, j) in pdPcts" :key="j">
              <input v-if="pct.val === 0" :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" :value="0" type="number" class="pd-cell-input" readonly>
              <input v-else :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" v-model.number="row.currents[j]" type="number" step="any" class="pd-cell-input" @change="saveConfig">
            </td>
            <td>
              <input :aria-label="`${row.v}V 满载电流 (A)`" v-model.number="row.full" type="number" step="any" class="pd-full-input" @input="rippleAutoFillRow(row)" @change="saveConfig">
            </td>
          </tr>
        </tbody>
      </table>
      </div>
        <button v-if="pdRatedPower === 0" type="button" class="btn btn-sm btn-outline" style="margin-top: 12px" :disabled="!canAddPdGroup" @click="appendPdGroup">增加组数</button>
    </div>

    <!-- QC模式: QC电流设置表 -->
    <div v-if="testMode === 'pd' && fastChargeProtocol === 'qc'" class="card">
      <h2 class="card-title">
        <span>快充协议 (QC 2.0) — 电流设置表</span>
      </h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>额定功率:</label>
        <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" class="w-80" @change="qcAutoFillByPower">
          <option :value="0">自定义</option>
          <option :value="18">18W</option>
          <option :value="20">20W</option>
          <option :value="30">30W</option>
          <option :value="33">33W</option>
          <option :value="45">45W</option>
          <option :value="60">60W</option>
          <option :value="65">65W</option>
          <option :value="100">100W</option>
          <option :value="140">140W</option>
          <option :value="180">180W</option>
          <option :value="240">240W</option>
        </select>
      </div>
      <div class="pd-table-wrap">
      <table class="pd-cur-table">
        <thead>
          <tr>
            <th scope="col">电压</th>
            <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
              <label class="pct-label">
                <input type="checkbox" v-model="pct.checked" @change="onPctCheckChange(j)">
                {{ pct.val === 0 ? '0%' : (pct.val * 100) + '%' }}
              </label>
            </th>
            <th scope="col">满载(A)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in qcRows" :key="i" :class="{ 'pd-row-disabled': !row.checked }">
            <td>
              <label class="chk-label">
                <input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="saveConfig"> {{ row.v }}V
              </label>
            </td>
            <td v-for="(pct, j) in pdPcts" :key="j">
              <input v-if="pct.val === 0" :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" :value="0" type="number" class="pd-cell-input" readonly>
              <input v-else :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" v-model.number="row.currents[j]" type="number" step="any" class="pd-cell-input" @change="saveConfig">
            </td>
            <td>
              <input :aria-label="`${row.v}V 满载电流 (A)`" v-model.number="row.full" type="number" step="any" class="pd-full-input" @input="rippleQCAutoFillRow(row)" @change="saveConfig">
            </td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    <!-- UFCS模式: UFCS电流设置 -->
    <div v-if="testMode === 'pd' && fastChargeProtocol === 'ufcs'" class="card">
      <h2 class="card-title">
        <span>快充协议 (UFCS) — 电流设置</span>
      </h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>UFCS电压:</label>
        <input aria-label="UFCS 电压 (mV)" v-model.number="ufcsVoltage" type="number" step="100" min="3000" max="20000" class="w-80" @change="saveConfig">
        <span class="unit">mV</span>
        <label>满载电流:</label>
        <input aria-label="UFCS 满载电流 (A)" v-model.number="ufcsFullLoad" type="number" step="any" min="0.1" class="w-70" @input="ufcsAutoFillCurrents" @change="saveConfig">
        <span class="unit">A</span>
      </div>
      <div class="pd-table-wrap">
      <table class="pd-cur-table">
        <thead>
          <tr>
            <th scope="col">电压(mV)</th>
            <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
              <label class="pct-label">
                <input type="checkbox" v-model="pct.checked" @change="onPctCheckChange(j)">
                {{ pct.val === 0 ? '0%' : (pct.val * 100) + '%' }}
              </label>
            </th>
            <th scope="col">满载(A)</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>{{ ufcsVoltage }}</td>
            <td v-for="(pct, j) in pdPcts" :key="j">
              <input v-if="pct.val === 0" :aria-label="`UFCS ${pct.val * 100}% 负载电流 (A)`" :value="0" type="number" class="pd-cell-input" readonly>
              <input v-else :aria-label="`UFCS ${pct.val * 100}% 负载电流 (A)`" v-model.number="ufcsCurrents[j]" type="number" step="any" class="pd-cell-input" @change="saveConfig">
            </td>
            <td>
              <input aria-label="UFCS 满载电流 (A)" v-model.number="ufcsFullLoad" type="number" step="any" class="pd-full-input" @input="ufcsAutoFillCurrents" @change="saveConfig">
            </td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    </fieldset>

    <!-- 测试控制 -->
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="running" @click="startTest">▶ 开始纹波测试</button>
        <button class="btn btn-red btn-stop" :disabled="!canStop" @click="stopTest">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting" @click="exportXlsx">导出XLSX</button>
      </div>
      <div class="controls-right">
        <span v-if="testDuration" class="test-timer">⏱ {{ testDuration }}</span>
        <TestBackups
          type="ripple"
          label="纹波测试"
          :running="running"
          @load="loadBackupRecords"
          @clear="restoreBackupRecords"
        />
      </div>
    </div>

    <!-- 示波器接线约定: 通道固定 CH3, 后端 RIPPLE_SCOPE_CHANNEL 与此文案必须一致 -->
    <div class="scope-ch-note">
      <span class="scope-ch-badge">CH3</span>
      <span>输出端 · <strong>1× 探头</strong></span>
    </div>

    <!-- 示波器实时画面 -->
    <ScopeStream />

    <!-- 状态栏 -->
    <div v-if="statusMsg || failureMessages.length" class="status-bar" :class="{ 'status-error': failureMessages.length > 0 }" role="status" aria-live="polite">
      <span>{{ statusMsg }}</span>
      <span v-for="reason in failureMessages" :key="reason" class="failure-reason">{{ reason }}</span>
      <span v-if="running && progress.total">{{ progress.current }} / {{ progress.total }} 点</span>
      <span v-if="running && samplingProgress">{{ samplingProgress }}</span>
    </div>

    <!-- 统计摘要 -->
    <div class="stats-panel">
      <div class="stat-item"><div class="stat-label">点数</div><div class="stat-value cnt">{{ stats.cnt }}</div></div>
      <div class="stat-item"><div class="stat-label">最大纹波(mV)</div><div class="stat-value max">{{ stats.cnt ? (stats.max * 1000).toFixed(1) : '--' }}</div></div>
      <div class="stat-item"><div class="stat-label">最小纹波(mV)</div><div class="stat-value min">{{ stats.cnt ? (stats.min * 1000).toFixed(1) : '--' }}</div></div>
      <div class="stat-item"><div class="stat-label">平均纹波(mV)</div><div class="stat-value avg">{{ stats.cnt ? (stats.sum / stats.cnt * 1000).toFixed(1) : '--' }}</div></div>
    </div>

    <!-- 数据表格 -->
    <div class="card">
      <h2 class="card-title">
        测试记录 <span class="record-count">共 {{ displayRecords.length }} 条</span>
        <span v-if="viewingHistory" class="history-note">历史回放</span>
      </h2>
      <div v-if="displayRecords.length > stats.cnt" class="record-note">{{ displayRecords.length - stats.cnt }} 条无效或缺少测量值的记录未计入统计。</div>
      <div aria-label="测试记录" role="region" tabindex="0" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">序号</th>
              <th scope="col">AC档</th>
              <th scope="col" v-if="hasPDV">PD_V</th>
              <th scope="col">I_set(A)</th>
              <th scope="col">Vout(V)</th>
              <th scope="col">纹波Vpp(mV)</th>
              <th scope="col">采集质量 / 原因</th>
              <th scope="col">截图</th>
              <th scope="col">时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="({ record: r, ordinal, sourceIndex }) in pagedRows" :key="`${r.task_id ?? ''}:${r.n}:${sourceIndex}`" :class="{ 'row-invalid': measurementQuality(r).failed }">
              <td>{{ ordinal }}</td>
              <td>{{ fmt(r.ac_v, 0) }}V / {{ fmt(r.ac_f, 0) }}Hz</td>
              <td v-if="hasPDV">{{ fmt(r.pd_v, 1) }}V</td>
              <td>{{ fmt(r.cur, 2) }}</td>
              <td>{{ fmt(r.vout, 3) }}</td>
              <td class="vpp-cell">{{ millivolts(r.vpp) }}</td>
              <td class="quality-cell">
                <span>{{ measurementQuality(r).label }}</span>
                <span v-if="measurementQuality(r).reason" class="failure-reason">{{ measurementQuality(r).reason }}</span>
                <details v-if="measurementQuality(r).details"><summary>采集详情</summary>{{ measurementQuality(r).details }}</details>
              </td>
              <td>
                <button v-if="screenshotState(r).status !== 'empty' && screenshotState(r).status !== 'disabled'" class="thumb-cell" type="button" :aria-label="`查看第${ordinal}条纹波截图`" @click="openScreenshot(r)" title="查看截图与保存状态">
                  <ScreenshotImage :src="screenshotState(r).source" :status="screenshotState(r).status" :error="screenshotState(r).error" class="thumb-img" compact lazy alt="纹波截图预览" />
                </button>
                <span v-else class="no-screenshot">{{ screenshotStatusLabel(screenshotState(r).status) }}</span>
                <div v-if="screenshotState(r).error" class="failure-reason screenshot-failure">{{ screenshotState(r).error }}</div>
              </td>
              <td class="time-cell">{{ r.timestamp || '--' }}</td>
            </tr>
          </tbody>
          <tbody v-if="pagedRecords.length === 0">
            <tr><td :colspan="hasPDV ? 9 : 8" class="empty-row">
              <div aria-hidden="true" class="empty-icon">📋</div>
              <div>暂无纹波测试数据</div>
            </td></tr>
          </tbody>
        </table>
      </div>
      <!-- 分页 -->
      <div v-if="displayRecords.length > pageSize" class="pagination">
        <button class="btn btn-gray btn-sm" :disabled="currentPage <= 1" @click="currentPage--">上一页</button>
        <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
        <button class="btn btn-gray btn-sm" :disabled="currentPage >= totalPages" @click="currentPage++">下一页</button>
      </div>
    </div>

    <!-- 截图放大弹窗 -->
    <div v-if="screenshotModal.show" class="screenshot-modal" @click="closeScreenshot" @keydown.esc.stop.prevent="closeScreenshot">
      <div ref="screenshotDialog" class="modal-content" role="dialog" aria-modal="true" aria-label="纹波测试截图" tabindex="-1" @click.stop>
        <div class="modal-header">
          <span>截图 · 记录 ID #{{ screenshotModal.record?.n }} — {{ screenshotModal.record?.ac_v }}V / {{ screenshotModal.record?.ac_f }}Hz</span>
          <button class="modal-close" type="button" aria-label="关闭截图" @click="closeScreenshot">✕</button>
        </div>
        <div class="modal-body">
          <div class="screenshot-path">路径: {{ screenshotModal.record?.screenshot }}</div>
          <div class="screenshot-preview">
            <ScreenshotImage :src="screenshotUrl" :status="screenshotState(screenshotModal.record || {}).status" :error="screenshotState(screenshotModal.record || {}).error" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import PdVoltageGroup from '../components/PdVoltageGroup.vue'
import { usePdVoltageGroups } from '../composables/usePdVoltageGroups.js' 
import ScreenshotImage from '../components/ScreenshotImage.vue'
import ScopeStream from '../components/ScopeStream.vue'
import TestBackups from '../components/TestBackups.vue'
import { useDialogFocus } from '../composables/useDialogFocus.js'
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useDeviceStore } from '../stores/device.js'
import { useTestStore } from '../stores/test.js'
import { useToast } from '../composables/useToast.js'
import { useUISync } from '../composables/useUISync.js'
import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { useTestRecords } from '../features/tests/useTestRecords.js'
import { useTestExport } from '../features/tests/useTestExport.js'
import { createRippleProtocols } from '../features/tests/ripple/protocols.js'
import { createWaveExecution, measurementNumber, waveFailureMessages } from '../features/tests/ripple/workflow.js'
import { createWaveResults } from '../features/tests/ripple/results.js'
import { measurementQuality, measurementProgress } from '../features/tests/ripple/quality.js'
import { screenshotRecordState, screenshotStatusLabel } from '../features/screenshots/recordState.js'
import '../styles/test-common.css'
import { createRippleState, PD_PCTS } from '../features/tests/ripple/state.js'
import { createRippleForm } from '../features/tests/ripple/form.js'
import { createRippleConfiguration } from '../features/tests/ripple/configuration.js'
import { createRippleScreenshot } from '../features/tests/ripple/screenshot.js'
import { rippleStats } from '../features/tests/ripple/statistics.js'
import { fmt, screenshotToUrl } from '../features/tests/ripple/presentation.js'


defineOptions({ name: 'Ripple' })
const deviceStore = useDeviceStore(), testStore = useTestStore()
const { showToast } = useToast()
let pageDisposed = false
const state = createRippleState()
const { vfGroups, testMode, ratedCurrent, adapterCurrents, pdRows, pdPcts, pdRatedPower, fastChargeProtocol, qcRows, ufcsVoltage, ufcsFullLoad, ufcsCurrents } = state
const form = createRippleForm({ ...state, PD_PCTS })
const { publishParams } = useUISync('ripple', params => configuration.applyShared(params))
const configuration = createRippleConfiguration({ state, form, publish: publishParams,
  onError: reason => { if (!pageDisposed) { statusMsg.value = reason; showToast(reason, 'error') } },
})
const records = ref([]), samplingProgress = ref('')
const session = useSingleTestSession('ripple', {
  onRecord: record => resultsController.addRecord(record), reload: loadRecords,
  events: { progress: data => { if (!pageDisposed) samplingProgress.value = measurementProgress(data) } },
})
const { running, statusMsg, testDuration, canStop, progress } = session
const { openScreenshot, closeScreenshot, screenshotModal, screenshotUrl } = createRippleScreenshot({ screenshotToUrl })
const screenshotDialog = ref(null)
useDialogFocus(() => screenshotModal.value.show, screenshotDialog, { onEscape: closeScreenshot })
const resultsController = createWaveResults({ records, configuration, screenshotModal, kind: 'ripple', receive: record => recordState.receive(record), readTaskId: () => testStore.task.id, isActive: () => !pageDisposed, showToast })
const { displayRecords, currentPage, pageSize, totalPages, pagedRows, pagedRecords, viewingHistory, loadBackupRecords, restoreBackupRecords } = resultsController
const recordState = useTestRecords('ripple', { records, isActive: () => !pageDisposed, onLoad: resultsController.onLoad })
const { startTest, stopTest } = createWaveExecution({ kind: 'ripple', label: '纹波测试', form, session, records, currentPage,
  devices: () => deviceStore.devices, discardBackup: restoreBackupRecords, captureParams: configuration.capture, onReset: () => { samplingProgress.value = ''; closeScreenshot() }, isActive: () => !pageDisposed })
const stats = computed(() => rippleStats(displayRecords.value))
const failureMessages = computed(() => waveFailureMessages('ripple', testStore).filter(message => !statusMsg.value.includes(message)))
const hasPDV = computed(() => displayRecords.value.some(record => measurementNumber(record.pd_v) != null))
const { exporting, exportXlsx } = useTestExport('ripple', showToast, { backup: () => resultsController.historyBackup.value })
const saveConfig = configuration.save
const screenshotState = screenshotRecordState
const millivolts = value => { const number = measurementNumber(value); return number == null ? '--' : fmt(number * 1000, 1) }

const { autoFillPDPower, qcAutoFillByPower, onFastChargeProtocolChange, rippleAutoFillRow, rippleQCAutoFillRow, onPctCheckChange } = createRippleProtocols(state, saveConfig)
function ufcsAutoFillCurrents() {
  const full = measurementNumber(ufcsFullLoad.value)
  if (full == null || full <= 0) return
  ufcsCurrents.value = PD_PCTS.map(percent => Math.round(full * percent * 1000) / 1000); saveConfig()
}
function autoGenCurrents() {
  const full = measurementNumber(ratedCurrent.value)
  if (full == null || full <= 0) return
  adapterCurrents.value.forEach((point, index) => { point.value = Math.round(full * [0, .25, .5, .75, 1][index] * 1000) / 1000; point.checked = index === 0 || index === 4 })
  saveConfig()
}

async function loadRecords() {
  if (pageDisposed) return false
  const loaded = await recordState.load()
  if (!pageDisposed && recordState.error.value) statusMsg.value = recordState.error.value
  return loaded
}
onMounted(async () => {
  configuration.load()
  if (!pageDisposed) await loadRecords()
})
onUnmounted(() => { pageDisposed = true; configuration.dispose(); resultsController.dispose(); closeScreenshot() })

const { pdGroupRows, canAddPdGroup, changePdGroup, removePdGroup, appendPdGroup, checkPdGroup } = usePdVoltageGroups({ rows: pdRows, power: pdRatedPower, pcts: pdPcts, fullKey: 'full', changed: saveConfig })
</script>

<style scoped>
.parameter-fields { border: 0; padding: 0; margin: 0; min-width: 0; }
.parameter-fields:disabled { opacity: .75; }
.ripple {
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}
.vpp-cell { font-weight: 600; color: var(--accent-hover); }
.row-invalid { color: var(--text-muted); }
.failure-reason { display: block; color: var(--danger); white-space: normal; overflow-wrap: anywhere; }
.status-bar { flex-wrap: wrap; gap: 8px 12px; white-space: normal; overflow-wrap: anywhere; }
.quality-cell { min-width: 160px; max-width: 320px; font-size: 12px; white-space: normal; overflow-wrap: anywhere; }
.quality-cell details { color: var(--text-secondary); margin-top: 5px; }
.quality-cell summary { cursor: pointer; }
.record-note { margin: 0 0 12px; line-height: 1.6; white-space: normal; }
.history-note { margin-left: 8px; color: var(--warning); font-size: 12px; }
.screenshot-failure { max-width: 180px; font-size: 12px; margin-top: 5px; }

/* 示波器通道接线约定提示条 (固定 CH3) */
.scope-ch-note {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin: 12px 0 8px;
  padding: 8px 12px;
  font-size: 13px;
  color: var(--text-secondary, #8b90a0);
  background: var(--bg-input);
  border: 1px solid var(--border-primary);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius-control);
}
.scope-ch-note strong { color: var(--accent-hover); }
.scope-ch-badge {
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 700;
  font-family: 'Consolas', monospace;
  color: var(--bg-input);
  background: var(--accent);
  border-radius: var(--radius-full);
}
.scope-ch-hint { font-size: 12px; color: var(--text-tertiary, #6b7080); }
.thumb-cell {
  cursor: pointer;
  display: inline-block;
  position: relative;
  width: 80px;
  height: 60px;
}
.thumb-img {
  position: absolute;
  inset: 0;
  width: 80px;
  height: 60px;
  object-fit: cover;
  border-radius: var(--radius-control);
  border: 1px solid var(--border-primary);
  transition: all 0.15s;
}
.thumb-cell:hover .thumb-placeholder,
.thumb-cell:hover .thumb-img {
  border-color: var(--accent);
  box-shadow: 0 0 10px var(--accent-glow);
}

.collapse-btn {
  background: none;
  border: none;
  color: var(--text-secondary, #8b90a0);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  padding: 0;
  letter-spacing: 0.6px;
  text-transform: uppercase;
}
.collapse-btn:hover { color: var(--text-primary, #e8eaf0); }


/* PD电流设置表 */

@media (max-width: 768px) {
  .stats-panel { grid-template-columns: repeat(2, 1fr); }
  .pd-table-wrap { overflow-x: auto !important; -webkit-overflow-scrolling: touch; }
}
.mobile-view .pd-table-wrap,
.mobile-view .pd-cur-table {
  overflow-x: auto !important;
  -webkit-overflow-scrolling: touch;
}
</style>
