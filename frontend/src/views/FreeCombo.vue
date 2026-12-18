<template>
  <div class="freecombo test-page">
    <div class="page-header">
      <h1>自由组合测试</h1>
    </div>

    <!-- 项目库 -->
    <fieldset class="card fc-editor" :disabled="running || validating">
      <h2 class="card-title"><span class="card-icon" aria-hidden="true">📁</span> 测试项目</h2>
      <div class="form-row">
        <input aria-label="测试项目名称" :disabled="projectPending" v-model="projName" type="text" class="w-200" placeholder="项目名称">
        <button class="btn btn-sm btn-blue" :disabled="projectPending" @click="saveProject">保存</button>
        <select aria-label="加载测试项目" :disabled="projectPending" v-model="loadName" class="w-200" @change="loadProject">
          <option value="">— 加载已存项目 —</option>
          <option v-for="(v, k) in projects" :key="k" :value="k">{{ k }} ({{ v.length }}步)</option>
        </select>
        <button class="btn btn-sm btn-gray" @click="deleteProject" :disabled="!loadName || projectPending">删除</button>
        <button class="btn btn-sm btn-gray" @click="renameProject" :disabled="!loadName || projectPending">重命名</button>
        <button v-if="cachedCount" :disabled="projectPending" class="btn btn-sm btn-outline" @click="importCache">导入本地缓存 ({{ cachedCount }})</button>
        <span style="flex:1"></span>
        <button class="btn btn-sm btn-outline" @click="exportProjects">导出JSON</button>
        <button class="btn btn-sm btn-outline" @click="$refs.importFile.click()">导入JSON</button>
        <input ref="importFile" type="file" accept=".json" style="display:none" @change="importProjects">
      </div>
    </fieldset>

    <!-- 步骤序列 -->
    <fieldset class="card fc-editor" :disabled="running || validating || projectPending">
      <h2 class="card-title">
        <span aria-hidden="true" class="card-icon">🧩</span> 步骤序列 <span class="record-count">{{ steps.length }}</span>
        <span style="flex:1"></span>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'action')">+ 动作</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'delay')">+ 延时</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'wait_until')">+ 等待条件</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'loop')">+ 循环</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'sweep')">+ 扫描</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'wait_stable')">+ 稳定判据</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'judge')">+ 判定</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'recover_wait')">+ 恢复等待</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'compute')">+ 计算</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'record')">+ 记录</button>
        <button class="btn btn-sm btn-outline" @click="add(steps, 'sampler')">+ 定时采样</button>
        <button class="btn btn-sm btn-gray" @click="clearAll" :disabled="!steps.length">清空</button>
      </h2>

      <div class="fc-case-toolbar">
        <span class="fc-meta">测试用例</span>
        <button v-for="entry in caseCatalog" :key="entry.case_type" type="button" class="btn btn-sm btn-outline" @click="addCase(steps, entry.case_type)">+ {{ entry.label }}</button>
        <span v-if="catalogLoading" class="fc-meta" role="status">正在加载测试用例目录…</span>
        <span v-if="catalogError" class="fc-error" role="alert">{{ catalogError }}</span>
        <button v-if="catalogError" type="button" class="btn btn-sm btn-outline" @click="loadCaseCatalog">重试目录</button>
      </div>

      <div v-if="!steps.length" class="fc-empty">暂无步骤，添加测试用例或动作开始编排</div>

      <FreeComboSequence :steps="steps" :catalog="CATALOG" :case-catalog="caseCatalog" />
    </fieldset>

    <!-- 控制栏 -->
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" @click="startTest" :disabled="running || validating || projectPending || !steps.length">{{ validating ? '正在校验…' : '▶ 开始自由组合测试' }}</button>
        <button class="btn btn-red btn-stop" @click="stopTest" :disabled="!canStop">停止测试</button>
        <button class="btn btn-sm btn-green btn-export-xlsx" :disabled="exporting" @click="exportXlsx">导出XLSX</button>
      </div>
      <div class="controls-right">
        <span v-if="running" class="running-badge"><span class="running-dot"></span>运行中</span>
        <span class="test-timer" v-if="progress.total">{{ progress.n }}/{{ progress.total }}</span>
        <TestBackups type="freecombo" label="自由组合测试" :running="running" :selected-file="historyBackup?.file ?? ''"
          @load="loadBackupRecords" @clear="restoreBackupRecords" />
      </div>
    </div>

    <div class="status-bar" role="status" aria-live="polite"><span class="status-dot" aria-hidden="true"></span>{{ statusMsg || '就绪' }}</div>
    <div v-if="currentCase" class="status-bar fc-case-progress" role="status" aria-live="polite" :data-case-id="currentCase.case_id" :data-case-state="currentCase.state">
      用例 {{ currentCase.case_index }}：{{ currentCase.case_label }} · {{ currentCase.current }} / {{ currentCase.total }} 点 · {{ currentCase.state_label }}
    </div>
    <div v-if="failureReasons.length" class="fc-error fc-failure-reasons" role="alert"><div v-for="(reason, index) in failureReasons" :key="index">{{ reason }}</div></div>

    <!-- 结果 -->
    <div class="card">
      <h2 class="card-title"><span aria-hidden="true" class="card-icon">📋</span> 执行记录 <span class="record-count">{{ displayRecords.length }}</span></h2>
      <div v-if="historyBackup" class="fc-history">
        <span class="fc-meta">历史回放 {{ historyBackup.timestamp }}</span>
        <button type="button" class="btn btn-sm btn-outline" @click="restoreBackupRecords">恢复当前数据</button>
      </div>
      <div aria-label="自由组合执行记录" role="region" tabindex="0" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">序号</th><th scope="col">步骤 / 类型</th><th scope="col">标签</th><th scope="col">仪器 / 动作</th><th scope="col">读数</th><th scope="col">结果 / 原因</th><th scope="col">截图</th><th scope="col">时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="{ record: r, ordinal, sourceIndex } in pagedRows" :key="`${sourceIndex}-${r.n}`" :data-record-type="recordKind(r)">
              <td>{{ ordinal }}</td>
              <td>{{ r.step_idx ?? r.case_index ?? '--' }}<div class="fc-meta">{{ recordLabel(r) }}</div></td>
              <td>{{ r.case_label || r.label || '--' }}</td>
              <td>{{ r.instrument || '--' }}<div class="fc-meta">{{ r.action || (r.case_type ? '完整测试用例' : '--') }}</div></td>
              <td class="fc-readings"><div>{{ fmtReadings(recordReadings(r)) }}</div></td>
              <td><span>{{ recordValidity(r) }}</span><div v-if="recordFailure(r)" class="fc-error fc-record-error">{{ recordFailure(r) }}</div></td>
              <td>
                <button v-if="screenshotRecordState(r).status !== 'empty'" type="button" class="fc-shot" :title="screenshotStatusLabel(screenshotRecordState(r).status)" @click="openScreenshot(r)"><ScreenshotImage :src="screenshotRecordState(r).source" :status="screenshotRecordState(r).status" :error="screenshotRecordState(r).error" compact lazy /></button>
                <span v-else class="fc-meta">未生成截图</span>
              </td>
              <td class="time-cell">{{ r.timestamp || r.readings?.timestamp || '--' }}</td>
            </tr>
          </tbody>
          <tbody v-if="!displayRecords.length">
            <tr><td colspan="8" class="empty-row">暂无执行记录</td></tr>
          </tbody>
        </table>
      </div>
      <div v-if="displayRecords.length > 10" class="pagination">
        <button class="btn btn-gray btn-sm" :disabled="currentPage <= 1" @click="currentPage--">上一页</button>
        <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
        <button class="btn btn-gray btn-sm" :disabled="currentPage >= totalPages" @click="currentPage++">下一页</button>
      </div>
    </div>

    <div v-if="screenshotModal.show" class="screenshot-modal" @click.self="closeScreenshot" @keydown.esc.stop.prevent="closeScreenshot">
      <div ref="screenshotDialog" class="screenshot-content" role="dialog" aria-modal="true" aria-label="测试用例截图" tabindex="-1">
        <div class="screenshot-header"><span>{{ recordLabel(screenshotModal.record) }} · {{ screenshotModal.record.case_label || screenshotModal.record.label || '' }} · 记录 ID #{{ screenshotModal.record.n }}</span><button class="close-btn" type="button" aria-label="关闭截图" @click="closeScreenshot">✕</button></div>
        <div class="screenshot-body"><ScreenshotImage :src="screenshotRecordState(screenshotModal.record).source" :status="screenshotRecordState(screenshotModal.record).status" :error="screenshotRecordState(screenshotModal.record).error" /><div v-if="recordScreenshot(screenshotModal.record)" class="screenshot-path">路径：{{ recordScreenshot(screenshotModal.record) }}</div></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { fmtReadings, add, serializeSteps } from '../features/tests/freecombo/model.js'
import { createComboRecords, recordKind, recordLabel, recordReadings, recordFailure, recordValidity, recordScreenshot } from '../features/tests/freecombo/results.js'
import { createComboCaseProgress } from '../features/tests/freecombo/caseProgress.js'
import { createTestCase, readTestCaseCatalog, requestedCase } from '../features/tests/testCases/catalog.js'

import { useComboProjects } from '../features/tests/useComboProjects.js'
import { CATALOG } from '../features/tests/freeComboCatalog.js'

import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { useTestExport } from '../features/tests/useTestExport.js'

import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { useAPI } from '../composables/useAPI.js'
import { useSSE } from '../composables/useSSE.js'
import { useTestStore } from '../stores/test.js'
import { taskErrorMessages } from '../features/tests/taskModel.js'
import { createScreenshotModal } from '../features/screenshots/modal.js'
import { useDialogFocus } from '../composables/useDialogFocus.js'
import { createScreenshotRecordSync } from '../features/screenshots/recordSync.js'
import { screenshotRecordState, screenshotStatusLabel } from '../features/screenshots/recordState.js'


import FreeComboSequence from '../components/FreeComboSequence.vue'
import ScreenshotImage from '../components/ScreenshotImage.vue'
import TestBackups from '../components/TestBackups.vue'
import '../styles/test-common.css'

const route = useRoute(), store = useTestStore(), { get, post } = useAPI()
let disposed = false
const session = useSingleTestSession('freecombo', { onRecord: (data) => { recordState.receive(data) }, reload: loadRecords, onDone: loadRecords, events: { case_progress: data => caseProgress.receive(data) } })
const { running, statusMsg, canStop, progress } = session


// ── 步骤目录 (仪器→动作→参数); 与后端 _fc_dispatch / bp_test._FC_INSTRUMENTS 一致 ──


// ── 状态 ──
const steps = ref([])
const validating = ref(false), caseCatalog = ref([]), catalogLoading = ref(false), catalogError = ref('')
const records = ref([])
const historyBackup = ref(null)
const displayRecords = computed(() => historyBackup.value?.records ?? records.value)
const currentCase = ref(null)
const caseProgress = createComboCaseProgress({ currentCase, readTask: () => store.task, isActive: () => !disposed })
const currentPage = ref(1)
const totalPages = computed(() => Math.max(1, Math.ceil(displayRecords.value.length / 10)))
const pagedRows = computed(() => displayRecords.value.slice((currentPage.value - 1) * 10, currentPage.value * 10)
  .map((record, index) => ({ record, sourceIndex: (currentPage.value - 1) * 10 + index, ordinal: (currentPage.value - 1) * 10 + index + 1 })))
watch(totalPages, total => { currentPage.value = Math.min(currentPage.value, total) })
let recordReadError = ''
const recordState = createComboRecords({ records, get, readTask: () => store.task, isActive: () => !disposed, notify: message => { recordReadError = message; statusMsg.value = message } })
const { onMessage } = useSSE()
const offRecordsSync = onMessage('records_sync', data => { if (data?.test_type === 'freecombo') return loadRecords() })
watch(() => store.task.id, (id, previous) => {
  if (disposed || id === previous) return
  caseProgress.reset()
  if (store.task.type !== 'freecombo') return
  closeScreenshot(); recordState.reset(); currentPage.value = 1; loadRecords()
})
watch(() => records.value.length, count => { if (!disposed) store.setRecordCount(count) }, { immediate: true })
const failureReasons = computed(() => store.task.type === 'freecombo' ? taskErrorMessages(store.task) : [])
const { screenshotModal, openScreenshot, closeScreenshot } = createScreenshotModal()
const screenshotDialog = ref(null)
useDialogFocus(() => screenshotModal.value.show, screenshotDialog, { onEscape: closeScreenshot })
const screenshotRecordSync = createScreenshotRecordSync({ screenshotModal, readRecords: () => displayRecords.value,
  readTaskId: () => store.task.id, readScope: () => historyBackup.value?.file, isActive: () => !disposed })

function loadBackupRecords(records, _params, file, timestamp) {
  if (disposed || running.value) return
  closeScreenshot()
  historyBackup.value = { records, file, timestamp }
  currentPage.value = 1
}

function restoreBackupRecords() {
  if (!historyBackup.value) return
  closeScreenshot()
  historyBackup.value = null
  currentPage.value = 1
}

const { projects, projName, loadName, pending: projectPending, cachedCount, loadProjects, saveProject, loadProject, deleteProject, renameProject, exportProjects, importProjects, importCache } = useComboProjects(steps, statusMsg, { isActive: () => !disposed })


// ── 步骤增删改 ──


function clearAll() { steps.value = [] }

const { exporting, exportXlsx } = useTestExport('freecombo', message => { if (!disposed) statusMsg.value = message },
  { backup: () => historyBackup.value?.file })

function addCase(target, kind) {
  try { target.push(createTestCase(caseCatalog.value, kind)) }
  catch (error) { statusMsg.value = error.message }
}
let catalogGeneration = 0, openedQuery = ''
async function openRequestedCase() {
  const kind = requestedCase(route.query.case)
  if (!kind || openedQuery === kind || !caseCatalog.value.length || disposed) return
  openedQuery = kind
  addCase(steps.value, kind)
  await nextTick()
  if (!disposed) document.querySelector('[data-case-type="' + kind + '"]:last-child')?.scrollIntoView({ block: 'center' })
}
async function loadCaseCatalog() {
  const generation = ++catalogGeneration
  catalogLoading.value = true; catalogError.value = ''
  try {
    const response = await get('/api/freecombo/catalog')
    if (disposed || generation !== catalogGeneration) return
    caseCatalog.value = readTestCaseCatalog(response)
    await openRequestedCase()
  } catch (error) { if (!disposed && generation === catalogGeneration) catalogError.value = '用例目录加载失败: ' + error.message }
  finally { if (!disposed && generation === catalogGeneration) catalogLoading.value = false }
}
watch(() => route.query.case, () => { openedQuery = ''; openRequestedCase() })

// ── 提交序列化: 步骤模型 → 后端契约 ──
// 仅 measure_multi 需要转换: 编辑态 params.channels 为文本 '1:vmax,2:vmax',
// 后端契约要求列表 [{channel,param}], 故提交前特判转换 (编辑态保持文本便于人工编辑)。
// 其余动作/步骤类型模型即契约, 直通。loop/sweep 子步骤递归处理。


// ── 运行控制 ──
async function reportStartFailure(error) {
  session.failStart(error)
  const reason = '启动失败: ' + statusMsg.value, observedTask = store.task
  let statusWarning = ''
  try {
    const response = await get('/api/status')
    if (!disposed && store.task === observedTask) store.applyStatus(response)
  } catch (failure) { statusWarning = '任务状态确认失败: ' + failure.message }
  if (disposed) return
  recordReadError = ''
  const loaded = await recordState.load()
  if (!disposed) statusMsg.value = [reason, statusWarning, !loaded ? recordReadError : ''].filter(Boolean).join('；')
}
async function startTest() {
  if (running.value || validating.value || projectPending.value || disposed) return
  if (!steps.value.length) { session.rejectStart('请至少添加一个步骤'); return }
  const payload = { steps: serializeSteps(steps.value), name: projName.value || '' }
  validating.value = true
  try {
    const validation = await post('/api/freecombo/validate', { steps: payload.steps })
    if (disposed) return
    if (validation?.ok !== true) { session.rejectStart(validation?.error || '服务器未提供参数校验失败原因'); return }
    if (running.value) { session.rejectStart('另一项测试已开始，请等待结束后再运行'); return }
    restoreBackupRecords()
    closeScreenshot(); caseProgress.reset(); recordState.reset(); currentPage.value = 1
    session.begin()
    const r = await session.postStart(payload)
    if (disposed) return
    if (!r.ok) { await reportStartFailure(r.error || '服务器拒绝启动，未提供具体原因'); return }
    session.announceStart(r, '自由组合测试已启动 (' + r.total + ' 步)')
  } catch (e) {
    if (disposed) return
    await reportStartFailure(e)
  } finally { if (!disposed) validating.value = false }
}
async function stopTest() {
  if (!running.value) return
  await session.stop()
}


// ── SSE (修复93: 全局 useSSE 单例) ──

async function loadRecords() { await recordState.load() }

onMounted(() => { loadProjects(); loadRecords(); loadCaseCatalog() })
onBeforeUnmount(() => { disposed = true; catalogGeneration++; caseProgress.dispose(); recordState.dispose(); screenshotRecordSync.dispose(); offRecordsSync(); closeScreenshot() })
</script>

<style scoped>
.fc-meta { color: var(--text-secondary); font-size: 12px; }
.fc-history { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
.freecombo { padding: 16px; max-width: 1200px; margin: 0 auto; }
.freecombo td.fc-readings {
  color: var(--accent-hover);
  font-size: 12px;
  line-height: 1.5;
  text-align: left;
  white-space: normal;
  overflow-wrap: anywhere;
}
.fc-readings > div { min-width: 160px; max-width: 320px; }
.fc-editor { min-width: 0; border: 1px solid var(--border-default); }
.fc-case-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin: 8px 0 14px; }
.fc-step-head { flex-wrap: wrap; }
.fc-error { color: var(--danger); font-size: 12px; white-space: normal; overflow-wrap: anywhere; }
.fc-failure-reasons { margin: 8px 0; line-height: 1.7; }
.fc-case-progress { white-space: normal; overflow-wrap: anywhere; line-height: 1.6; }
.fc-record-error { max-width: 200px; margin-top: 4px; }
.fc-shot { display: block; width: 90px; height: 68px; margin: 0 auto; padding: 0; overflow: hidden; border: 1px solid var(--border-default); border-radius: var(--radius-control); background: var(--bg-input); cursor: pointer; }
.fc-shot :deep(.screenshot-loader) { width: 100%; height: 100%; }
.screenshot-path { overflow-wrap: anywhere; }
@media (max-width: 600px) { .freecombo { padding: 10px 8px; } .card-title { flex-wrap: wrap; } .fc-ctrl { margin-left: auto; } }
a.btn { display: inline-flex; align-items: center; text-decoration: none; }
</style>
