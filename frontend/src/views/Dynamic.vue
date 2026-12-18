<template>
  <div class="dynamic test-page">
    <div class="page-header">
      <h1>动态响应测试</h1>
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
      <div v-if="testMode === 'pd'" class="form-row mode-protocol-row">
        <label>快充协议:</label>
        <select aria-label="快充协议" v-model="fastChargeProtocol" class="w-80" @change="saveConfig">
          <option value="pd">PD模式</option>
          <option value="qc">QC模式</option>
          <option value="ufcs">UFCS模式</option>
        </select>
      </div>
      <div class="form-row">
        <label>动态频率</label>
        <input v-model.number="freqHz" type="number" min="0.1" max="1000" step="1" class="w-70" aria-label="动态频率 (Hz)" @change="saveConfig">
        <span class="unit">Hz</span>
        <label>占空比</label>
        <input v-model.number="dutyPct" type="number" min="0.1" max="99.9" step="0.1" class="w-70" aria-label="动态占空比 (%)" @change="saveConfig">
        <span class="unit">%</span>
      </div>
    </div>

    <!-- 适配器模式: 额定电流 -->
    <div v-if="testMode === 'adapter'" class="card">
      <h2 class="card-title">适配器模式</h2>
      <div class="form-row">
        <label>额定电流</label>
        <input aria-label="额定电流 (A)" v-model.number="ratedCurrent" type="number" step="0.1" min="0.1" class="w-70" @input="onRatedCurrentChange">
        <span class="unit">A</span>
      </div>
    </div>

    <!-- PD模式: 各电压电流跳变对 -->
    <div v-if="testMode === 'pd' && fastChargeProtocol === 'pd'" class="card">
      <h2 class="card-title">
        <span>快充模式 (PD) - 各电压电流跳变对 (勾选要测试的电压)</span>
      </h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>额定功率:</label>
        <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" @change="pdAutoFillByPower">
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
            <th scope="col">勾选</th>
            <th scope="col">PD电压</th>
            <th scope="col">起始电流(A)</th>
            <th scope="col">目标电流(A)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in pdDynamicRows" :key="i">
            <td><input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="saveConfig"></td>
            <td>{{ row.v }}V</td>
            <td><input :aria-label="`${row.v}V 起始电流 (A)`" v-model.number="row.low" type="number" step="any" min="0" class="pd-cell-input" @change="saveConfig"></td>
            <td><input :aria-label="`${row.v}V 目标电流 (A)`" v-model.number="row.high" type="number" step="any" min="0" class="pd-cell-input" @change="saveConfig"></td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    <!-- QC模式: 各电压电流跳变对 -->
    <div v-if="testMode === 'pd' && fastChargeProtocol === 'qc'" class="card">
      <h2 class="card-title">
        <span>快充模式 (QC 2.0) - 各电压电流跳变对 (勾选要测试的电压)</span>
      </h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>额定功率:</label>
        <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" @change="qcAutoFillByPower">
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
            <th scope="col">勾选</th>
            <th scope="col">QC电压</th>
            <th scope="col">起始电流(A)</th>
            <th scope="col">目标电流(A)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in qcDynamicRows" :key="i">
            <td><input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="saveConfig"></td>
            <td>{{ row.v }}V</td>
            <td><input :aria-label="`${row.v}V 起始电流 (A)`" v-model.number="row.low" type="number" step="any" min="0" class="pd-cell-input" @change="saveConfig"></td>
            <td><input :aria-label="`${row.v}V 目标电流 (A)`" v-model.number="row.high" type="number" step="any" min="0" class="pd-cell-input" @change="saveConfig"></td>
          </tr>
        </tbody>
      </table>
      </div>
    </div>

    <!-- UFCS模式: 电流跳变对 -->
    <div v-if="testMode === 'pd' && fastChargeProtocol === 'ufcs'" class="card">
      <h2 class="card-title">
        <span>快充模式 (UFCS) - 电流跳变对</span>
      </h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>UFCS电压:</label>
        <input aria-label="UFCS 电压 (mV)" v-model.number="ufcsVoltage" type="number" step="100" min="3000" max="20000" class="w-80" @change="saveConfig">
        <span class="unit">mV</span>
        <label>起始电流(A)</label>
        <input aria-label="UFCS 起始电流 (A)" v-model.number="ufcsCurLow" type="number" step="any" min="0" class="pd-cell-input" @change="saveConfig">
        <label>目标电流(A)</label>
        <input aria-label="UFCS 目标电流 (A)" v-model.number="ufcsCurHigh" type="number" step="any" min="0" class="pd-cell-input" @change="saveConfig">
      </div>
    </div>

    </fieldset>

    <!-- 测试控制 -->
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="running" @click="startTest">▶ 开始动态响应测试</button>
        <button class="btn btn-red btn-stop" :disabled="!canStop" @click="stopTest">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting" @click="exportXlsx">导出XLSX</button>
      </div>
      <div class="controls-right">
        <span v-if="running" class="running-badge"><span class="running-dot"></span> 测试中</span>
        <span v-if="testDuration" class="test-timer">{{ testDuration }}</span>
        <TestBackups
          type="dynamic"
          label="动态响应测试"
          :running="running"
          @load="loadBackupRecords"
          @clear="restoreBackupRecords"
        />
      </div>
    </div>

    <!-- 示波器实时画面 -->
    <div class="test-wiring"><strong>CH3</strong><span>输出端 · 1× 探头</span></div>
    <ScopeStream />

    <!-- 状态栏 -->
    <div v-if="statusMsg || failureMessages.length" class="status-bar" :class="{ 'status-error': failureMessages.length > 0 }" role="status" aria-live="polite">
      <span class="status-dot"></span>
      <span>{{ statusMsg }}</span>
      <span v-for="reason in failureMessages" :key="reason" class="failure-reason">{{ reason }}</span>
      <span v-if="running && progress.total">{{ progress.current }} / {{ progress.total }} 点</span>
      <span v-if="running && samplingProgress">{{ samplingProgress }}</span>
    </div>

    <!-- 统计摘要 -->
    <div class="stats-panel">
      <div class="stat-item">
        <div class="stat-label">测量点数</div>
        <div class="stat-value cnt">{{ stats.cnt }}</div>
      </div>
      <div class="stat-divider"></div>
        <div class="stat-item">
          <span class="stat-label">平均耗时</span>
          <span class="stat-value" :class="{ 'warn-time': avgPointTime > 15 }">{{ avgPointTime != null ? fmt(avgPointTime, 1) + 's' : '--' }}</span>
        </div>
        <div class="stat-item">
          <span class="stat-label">上点耗时</span>
          <span class="stat-value">{{ lastPointTime != null && lastPointTime >= 0 ? fmt(lastPointTime, 1) + 's' : '--' }}</span>
        </div>
      <div class="stat-item">
        <div class="stat-label">Vmax</div>
        <div class="stat-value max">{{ stats.cnt ? stats.vmax.toFixed(3) : '--' }}</div>
        <div class="stat-unit">V</div>
      </div>
      <div class="stat-divider"></div>
      <div class="stat-item">
        <div class="stat-label">Vmin</div>
        <div class="stat-value min">{{ stats.cnt ? stats.vmin.toFixed(3) : '--' }}</div>
        <div class="stat-unit">V</div>
      </div>
      <div class="stat-divider"></div>
      <div class="stat-item">
        <div class="stat-label">平均 Vpp</div>
        <div class="stat-value avg">{{ stats.cnt ? (stats.avgVpp * 1000).toFixed(1) : '--' }}</div>
        <div class="stat-unit">mV</div>
      </div>
    </div>

    <!-- 数据表格 -->
    <div class="card">
      <h2 class="card-title">
        测试记录 <span class="record-count">{{ displayRecords.length }}</span>
        <span v-if="viewingHistory" class="history-note">历史回放</span>
      </h2>
      <div v-if="displayRecords.length > stats.cnt" class="record-note">{{ displayRecords.length - stats.cnt }} 条无效或缺少测量值的记录未计入统计。</div>
      <div aria-label="测试记录" role="region" tabindex="0" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">序号</th>
              <th scope="col">AC档</th>
              <th scope="col">电流对(A)</th>
              <th scope="col">设定频率(Hz)</th>
              <th scope="col">Vout(V)</th>
              <th scope="col">Vpp(V)</th>
              <th scope="col">Vmax(V)</th>
              <th scope="col">Vmin(V)</th>
              <th scope="col">采集质量 / 原因</th>
              <th scope="col">截图</th>
              <th scope="col">耗时(s)</th>
              <th scope="col">时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="({ record: r, ordinal, sourceIndex }) in pagedRows" :key="`${r.task_id ?? ''}:${r.n}:${sourceIndex}`"
                :class="{ 'row-invalid': measurementQuality(r).failed }">
              <td>{{ ordinal }}</td>
              <td>{{ fmt(r.ac_v, 0) }}V / {{ fmt(r.ac_f, 0) }}Hz</td>
              <td>{{ fmt(r.cur_low, 2) }} → {{ fmt(r.cur_high, 2) }}</td>
              <td>{{ fmt(r.freq_hz, 1) }}</td>
              <td>{{ fmt(r.vout, 3) }}</td>
              <td class="vpp-cell">{{ fmt(r.vpp, 4) }}</td>
              <td>{{ fmt(r.vmax, 4) }}</td>
              <td>{{ fmt(r.vmin, 4) }}</td>
              <td class="quality-cell">
                <span>{{ measurementQuality(r).label }}</span>
                <span v-if="measurementQuality(r).reason" class="failure-reason">{{ measurementQuality(r).reason }}</span>
                <details v-if="measurementQuality(r).details"><summary>采集详情</summary>{{ measurementQuality(r).details }}</details>
              </td>
              <td>
                <button v-if="screenshotState(r).status !== 'empty' && screenshotState(r).status !== 'disabled'" class="thumb-cell" type="button" :aria-label="`查看第${ordinal}条动态响应截图`" @click="openScreenshot(r)" title="查看截图与保存状态">
                  <ScreenshotImage :src="screenshotState(r).source" :status="screenshotState(r).status" :error="screenshotState(r).error" compact lazy alt="动态测试截图预览" />
                </button>
                <span v-else class="no-screenshot">{{ screenshotStatusLabel(screenshotState(r).status) }}</span>
                <div v-if="screenshotState(r).error" class="failure-reason screenshot-failure">{{ screenshotState(r).error }}</div>
                <div v-if="r.screenshot_cycle != null" class="screenshot-cycle">截图对应周期 {{ fmt(r.screenshot_cycle, 0) }}</div>
              </td>
              <td class="dur-cell">{{ r.duration != null ? fmt(r.duration, 2) : '--' }}</td>
              <td class="time-cell">{{ r.timestamp || '--' }}</td>
            </tr>
          </tbody>
          <tbody v-if="pagedRecords.length === 0">
            <tr><td colspan="12" class="empty-row">
              <div>暂无动态响应测试数据</div>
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
      <div ref="screenshotDialog" class="modal-content" role="dialog" aria-modal="true" aria-label="动态响应测试截图" tabindex="-1" @click.stop>
        <div class="modal-header">
          <span>截图 · 记录 ID #{{ screenshotModal.record?.n }}{{ screenshotModal.record?.cycle_view ? ' · 周期 ' + screenshotModal.record.cycle_view : '' }} — {{ screenshotModal.record?.ac_v }}V / {{ screenshotModal.record?.ac_f }}Hz</span>
          <button class="modal-close" type="button" aria-label="关闭截图" @click="closeScreenshot">✕</button>
        </div>
        <div class="modal-body">
          <div class="screenshot-path">路径: {{ screenshotModal.record?.screenshot }}</div>
          <div v-if="screenshotModal.record?.screenshot_measurements || screenshotModal.record?.cycle_view" class="screenshot-cycle modal-measurements">
            截图对应周期 {{ fmt(screenshotModal.record.cycle_view ?? screenshotModal.record.screenshot_cycle, 0) }}：
            Vmin {{ fmt(modalMeasurements.vmin, 4) }}V，Vmax {{ fmt(modalMeasurements.vmax, 4) }}V，Vpp {{ fmt(modalMeasurements.vpp, 4) }}V
          </div>
          <div class="screenshot-preview">
            <ScreenshotImage :src="screenshotUrl" :status="screenshotState(screenshotModal.record || {}).status" :error="screenshotState(screenshotModal.record || {}).error" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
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
import { createDynamicProtocols } from '../features/tests/dynamic/protocols.js'
import { createWaveExecution, measurementNumber, waveFailureMessages } from '../features/tests/ripple/workflow.js'
import { createWaveResults } from '../features/tests/ripple/results.js'
import { measurementQuality, measurementProgress } from '../features/tests/ripple/quality.js'
import { screenshotRecordState, screenshotStatusLabel } from '../features/screenshots/recordState.js'
import '../styles/test-common.css'
import { createDynamicState } from '../features/tests/dynamic/state.js'
import { createDynamicForm } from '../features/tests/dynamic/form.js'
import { createDynamicConfiguration } from '../features/tests/dynamic/configuration.js'
import { createDynamicScreenshot } from '../features/tests/dynamic/screenshot.js'
import { dynamicStats, dynamicDurations } from '../features/tests/dynamic/statistics.js'
import { fmt, screenshotToUrl } from '../features/tests/dynamic/presentation.js'

defineOptions({ name: 'Dynamic' })
const deviceStore = useDeviceStore(), testStore = useTestStore()
const { showToast } = useToast()
let pageDisposed = false
const state = createDynamicState()
const { vfGroups, testMode, ratedCurrent, curLow, curHigh, pdRatedPower, fastChargeProtocol, pdDynamicRows, qcDynamicRows, ufcsVoltage, ufcsCurLow, ufcsCurHigh, freqHz, dutyPct } = state
const form = createDynamicForm({ ...state })
const { publishParams } = useUISync('dynamic', params => configuration.applyShared(params))
const configuration = createDynamicConfiguration({ state, form, publish: publishParams,
  onError: reason => { if (!pageDisposed) { statusMsg.value = reason; showToast(reason, 'error') } },
})
const records = ref([]), samplingProgress = ref('')
const session = useSingleTestSession('dynamic', {
  onRecord: record => resultsController.addRecord(record), reload: loadRecords,
  events: { progress: data => { if (!pageDisposed) samplingProgress.value = measurementProgress(data) } },
})
const { running, statusMsg, testDuration, canStop, progress } = session
const { openScreenshot, closeScreenshot, screenshotModal, screenshotUrl } = createDynamicScreenshot({ screenshotToUrl })
const screenshotDialog = ref(null)
useDialogFocus(() => screenshotModal.value.show, screenshotDialog, { onEscape: closeScreenshot })
const resultsController = createWaveResults({ records, configuration, screenshotModal, kind: 'dynamic', receive: record => recordState.receive(record), readTaskId: () => testStore.task.id, isActive: () => !pageDisposed, showToast })
const { displayRecords, currentPage, pageSize, totalPages, pagedRows, pagedRecords, viewingHistory, loadBackupRecords, restoreBackupRecords } = resultsController
const recordState = useTestRecords('dynamic', { records, isActive: () => !pageDisposed, onLoad: resultsController.onLoad })
const { startTest, stopTest } = createWaveExecution({ kind: 'dynamic', label: '动态响应测试', form, session, records, currentPage,
  devices: () => deviceStore.devices, discardBackup: restoreBackupRecords, captureParams: configuration.capture, onReset: () => { samplingProgress.value = ''; closeScreenshot() }, isActive: () => !pageDisposed })
const stats = computed(() => dynamicStats(displayRecords.value))
const failureMessages = computed(() => waveFailureMessages('dynamic', testStore).filter(message => !statusMsg.value.includes(message)))
const pointDurations = computed(() => dynamicDurations(displayRecords.value))
const avgPointTime = computed(() => pointDurations.value.average)
const lastPointTime = computed(() => pointDurations.value.last)
const { exporting, exportXlsx } = useTestExport('dynamic', showToast, { backup: () => resultsController.historyBackup.value })
const saveConfig = configuration.save
const screenshotState = screenshotRecordState
const modalMeasurements = computed(() => screenshotModal.value.record?.cycle_view ? screenshotModal.value.record : screenshotModal.value.record?.screenshot_measurements || {})

function onRatedCurrentChange() {
  const full = measurementNumber(ratedCurrent.value)
  if (full == null || full <= 0) return
  curLow.value = Math.round(full * .1 * 1000) / 1000; curHigh.value = Math.round(full * .9 * 1000) / 1000; saveConfig()
}
const { pdAutoFillByPower, qcAutoFillByPower } = createDynamicProtocols(state, saveConfig)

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
</script>

<style scoped>
.parameter-fields { border: 0; padding: 0; margin: 0; min-width: 0; }
.parameter-fields:disabled { opacity: .75; }
/* ── 页面容器 ── */
.dynamic {
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}

.vpp-cell { font-weight: 700; color: var(--accent-hover); }
.failure-reason { display: block; color: var(--danger); white-space: normal; overflow-wrap: anywhere; }
.status-bar { flex-wrap: wrap; gap: 8px 12px; white-space: normal; overflow-wrap: anywhere; }
.quality-cell { min-width: 180px; max-width: 360px; font-size: 12px; white-space: normal; overflow-wrap: anywhere; }
.quality-cell details { color: var(--text-secondary); margin-top: 5px; }
.quality-cell summary { cursor: pointer; }
.record-note { margin: 0 0 12px; line-height: 1.6; white-space: normal; }
.test-wiring { display: flex; align-items: center; gap: 10px; margin: 0 0 12px; color: var(--text-secondary); font-size: 13px; }
.test-wiring strong { color: var(--accent); }
.history-note { margin-left: 8px; color: var(--warning); font-size: 12px; }
.screenshot-failure { max-width: 180px; font-size: 12px; margin-top: 5px; }
.screenshot-cycle { font-size: 12px; color: var(--text-secondary); margin-top: 5px; white-space: normal; }
.modal-measurements { margin: 0 0 12px; font-size: 12px; color: var(--accent-hover); overflow-wrap: anywhere; }
/* 无效读数行 (后端 valid===false: 未触发/超范围): 浅灰标识, 不计入统计, 悬停 title 看原因 */
.row-invalid { color: var(--text-muted, #8389a0); }
.overshoot-cell { color: var(--danger); font-weight: 600; }
.undershoot-cell { color: var(--warning); font-weight: 600; }
.dur-cell { font-size: 12px; color: var(--success); font-weight: 600; font-variant-numeric: tabular-nums; }
.thumb-cell {
  cursor: pointer;
  display: inline-block;
  width: 80px;
  height: 60px;
}
.thumb-cell :deep(.screenshot-loader) { width: 100%; height: 100%; border: 1px solid var(--border-primary); border-radius: var(--radius-control); }
.thumb-placeholder {
  width: 64px;
  height: 44px;
  background: var(--bg-input);
  border: 1px solid var(--border-primary);
  border-radius: var(--radius-control);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  transition: all 0.15s;
}
.thumb-cell:hover .thumb-placeholder {
  border-color: var(--accent);
  box-shadow: 0 0 8px var(--accent-glow);
}
.empty-row {
  text-align: center !important;
  padding: 36px 20px !important;
  color: var(--text-muted, #8389a0);
}

/* ── 截图弹窗 ── */
.screenshot-modal {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.85);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  animation: modal-fadeIn 0.2s ease;
}
@keyframes modal-fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}
.modal-content {
  background: var(--bg-card, #181c28);
  border-radius: var(--radius-dialog);
  max-width: 90vw;
  max-height: 90vh;
  overflow: hidden;
  border: 1px solid rgba(255,255,255,0.08);
  box-shadow: 0 20px 60px rgba(0,0,0,0.5);
}
.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-default);
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary, #e8eaf0);
}
.modal-close {
  background: none;
  border: none;
  color: var(--text-secondary, #8b90a0);
  font-size: 16px;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: var(--radius-control);
  transition: all 0.15s;
}
.modal-close:hover {
  color: var(--danger);
  background: var(--danger-bg);
}
.modal-body {
  padding: 20px;
  max-width: 800px;
}
.screenshot-path {
  font-size: 10.5px;
  color: var(--text-muted, #8389a0);
  margin-bottom: 12px;
  word-break: break-all;
  font-family: 'Consolas', monospace;
  background: var(--bg-input);
  padding: 6px 10px;
  border-radius: var(--radius-control);
}
.screenshot-preview {
  display: flex;
  justify-content: center;
}
.screenshot-preview :deep(img) {
  max-width: 100%;
  max-height: 60vh;
  border-radius: var(--radius-control);
  box-shadow: 0 4px 20px rgba(0,0,0,0.3);
}
.screenshot-fallback {
  text-align: center;
  padding: 40px;
  color: var(--text-muted, #8389a0);
}
.fallback-icon { font-size: 40px; margin-bottom: 12px; opacity: 0.5; }
.fallback-path {
  font-size: 10.5px;
  margin-top: 8px;
  word-break: break-all;
  font-family: 'Consolas', monospace;
}

/* ── 折叠按钮 ── */
.collapse-btn {
  background: none;
  border: none;
  color: var(--text-secondary, #8b90a0);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  padding: 0;
  letter-spacing: 0.8px;
  text-transform: uppercase;
  display: flex;
  align-items: center;
  gap: 4px;
  transition: color 0.15s;
}
.collapse-btn:hover { color: var(--accent, #22d3ee); }


/* ── 响应式 ── */
@media (max-width: 768px) {
  .vf-groups { grid-template-columns: 1fr; }
  .stats-panel {
    flex-wrap: wrap;
    gap: 8px;
  }
  .stat-item { min-width: calc(50% - 20px); }
  .stat-divider { display: none; }
  .controls-card { flex-direction: column; align-items: stretch; }
  .controls-right { justify-content: flex-end; margin-left: 0; }
}

@media (max-width: 480px) {
  .stats-panel { flex-direction: column; }
  .stat-item { min-width: 100%; }
}
.warn-time { color: var(--warning) !important; }
</style>
