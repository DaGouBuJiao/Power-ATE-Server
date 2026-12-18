import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useToast } from '../../../composables/useToast.js'
import { useConfirm } from '../../../composables/useConfirm.js'
import { useUISync } from '../../../composables/useUISync.js'
import { useDeviceStore } from '../../../stores/device.js'
import { createParameterStorage } from '../parameterStorage.js'
import { useSingleTestSession } from '../useSingleTestSession.js'
import { useTestRecords } from '../useTestRecords.js'
import { useTestExport } from '../useTestExport.js'
import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'
import { createAgingForm } from './form.js'
import { createAgingCharts } from './chart.js'
import { createAgingExport } from './export.js'
import { AGING_SETTING_FIELDS, validateAgingParams, agingPlan } from './request.js'
import { agingSegOptions, agingSummary, appendAgingSummary } from './statistics.js'
import { agingProjection, segKeyOf, fmtDuration, fmtElapsed, fmtTemp, fmtVolt, fmtAmp, _num, downsample, formatDurationHours } from './model.js'
import { AGING_SMOOTH_MODES, loadAgingSmoothMode, saveAgingSmoothMode } from './display.js'
import { measurementQuality, measurementReasons, measurementDetails, formatMeasurement } from '../waveform/model.js'

/** The page owns presentation; this controller owns form, record projection and resource lifetime. */
export function useAgingWorkflow() {
  let disposed = false, syncTimer = null, suppressPublish = false, history = null, liveRevision = 0
  let lastValidationError = null
  const { showToast } = useToast(), { confirm } = useConfirm()
  const deviceStore = useDeviceStore()
  const NUM_CH = 8
  const CHART_COLORS = ['#E74C3C', '#22c55e', '#3498DB', '#F39C12', '#9B59B6', '#1ABC9C', '#E67E22', '#94a3b8']
  const vfGroups = ref([90, 115, 230, 264, 100, 175].map((v, index) => ({ selected: index < 4, v, f: index < 2 || index === 4 ? 60 : 50 })))
  const adapterCurrents = ref([.5, 1.25, 2.5, 3.75, 5].map(value => ({ checked: true, value })))
  const usePD = ref(false), testMode = ref('points'), fullLoadCurrent = ref(5)
  const protocolRatedPowers = ref({ pd: 65, qc: 65 })
  const sweepStart = ref(.1), sweepEnd = ref(5), sweepStep = ref(.1)
  const PD_PCTS = [0, .1, .25, .5, .75, 1]
  const pdPcts = ref(PD_PCTS.map(val => ({ val, checked: val !== 0 })))
  const rowsFor = volts => volts.map(v => { const fullLoad = PD_POWER_PROFILES[65]?.[v] ?? 3; return { v, checked: PD_POWER_PROFILES[65]?.[v] != null, fullLoad, currents: PD_PCTS.map(pct => Math.round(fullLoad * pct * 1000) / 1000) } })
  const pdRows = ref(rowsFor([5, 9, 12, 15, 20, 28, 36, 48])), qcRows = ref(rowsFor([5, 9, 12, 20]))
  const fastChargeProtocol = ref('pd'), ufcsVoltage = ref(9000), ufcsFullLoad = ref(3), ufcsCurrents = ref(PD_PCTS.map(pct => pct * 3))
  const pdRatedPower = computed({ get: () => protocolRatedPowers.value[fastChargeProtocol.value === 'qc' ? 'qc' : 'pd'],
    set: value => { protocolRatedPowers.value = { ...protocolRatedPowers.value, [fastChargeProtocol.value === 'qc' ? 'qc' : 'pd']: value } } })
  const customFastChargeGroups = ref({ pd: null, qc: null, ufcs: null })
  const activeCustomGroups = computed(() => customFastChargeGroups.value[fastChargeProtocol.value])
  function resetCustomGroups() { customFastChargeGroups.value = { ...customFastChargeGroups.value, [fastChargeProtocol.value]: null }; saveConfig() }
  const channelNames = ref(Array.from({ length: NUM_CH }, (_, index) => `CH${index + 1}`)), channelEnabled = ref(Array(NUM_CH).fill(true))
  const activeChannelIndexes = computed(() => channelEnabled.value.flatMap((enabled, index) => enabled === true ? [index] : []))
  const durationHours = ref(2), coolEnabled = ref(false), coolMode = ref('simple')
  const durationHoursInput = computed({ get: () => formatDurationHours(durationHours.value), set: value => { durationHours.value = value } })
  const samplingSettings = ref(Object.fromEntries(AGING_SETTING_FIELDS.map(field => [field.key, field.default])))
  const coolModeHint = computed(() => coolMode.value === 'strict'
    ? `所有启用通道≤${samplingSettings.value.cool_temp_c}°C持续${samplingSettings.value.cool_hold_sec}s，最长${samplingSettings.value.cool_max_sec}s`
    : `关闭 AC / 负载冷却${samplingSettings.value.cool_sec}s`)
  const state = { vfGroups, adapterCurrents, fastChargeProtocol, pdRows, qcRows, pdPcts, ufcsCurrents, ufcsVoltage, ufcsFullLoad,
    usePD, testMode, sweepStart, sweepEnd, sweepStep, channelNames, channelEnabled, durationHours, coolEnabled, coolMode,
    fullLoadCurrent, pdRatedPower, protocolRatedPowers, customFastChargeGroups, samplingSettings, NUM_CH, PD_PCTS }
  const form = createAgingForm(state)
  const parameterStorage = createParameterStorage('config_aging', { onError: () => { if (!disposed) showToast('老化参数保存失败，请检查浏览器存储空间', 'warning') } })
  const { publishParams } = useUISync('aging', params => { if (!disposed && !history && !session.running.value) applyLocalParams(params) })
  function saveConfig() { if (!disposed && !history) parameterStorage.save(form.collectBackupFormState()) }
  function applyLocalParams(params, persist = true) {
    if (syncTimer) { clearTimeout(syncTimer); syncTimer = null }
    suppressPublish = true
    try { form.applyAgingParams(params); if (persist) saveConfig(); return true }
    catch (error) { showToast('老化参数恢复失败: ' + error.message, 'error'); return false }
    finally { suppressPublish = false }
  }
  watch(Object.values(state).filter(value => value && typeof value === 'object' && 'value' in value), () => {
    if (disposed) return
    if (suppressPublish) return
    saveConfig()
    if (history || session.running.value) return
    if (syncTimer) clearTimeout(syncTimer)
    syncTimer = setTimeout(() => { syncTimer = null; if (!disposed && !history && !session.running.value) publishParams({ ...form.collectAgingParams(), ...form.collectBackupFormState() }) }, 400)
  }, { deep: true, flush: 'sync' })

  const records = ref([]), liveRecords = ref([]), latestTemps = ref(Array(NUM_CH).fill(null)), latestV = ref(null), latestI = ref(null)
  const summary = ref(agingSummary([], activeChannelIndexes.value))
  const segOptions = ref([]), segments = new Map()
  const connOk = computed(() => deviceStore.devices.SHX?.connected === true)
  const viewFilter = ref('all'), recordFilter = ref('all'), qualityFilter = ref('all'), search = ref(''), currentPage = ref(1), pageSize = 10
  let displayStorage
  try { displayStorage = globalThis.localStorage } catch { /* Storage can be unavailable in private mode. */ }
  const smoothMode = ref(loadAgingSmoothMode(displayStorage))
  const chartCanvas = ref(null), viChartCanvas = ref(null)
  const chartController = createAgingCharts({ NUM_CH, chartCanvas, fmtDuration, viewFilter, smoothMode, channelEnabled, channelNames, downsample, CHART_COLORS, viChartCanvas })
  const { initChart, updateChart, initViChart, updateViChart } = chartController
  function projectRecords(rows, resetPage = false) {
    if (disposed) return
    records.value = rows.slice()
    summary.value = agingSummary(rows, activeChannelIndexes.value)
    segments.clear()
    for (const row of rows) if (!segments.has(segKeyOf(row))) segments.set(segKeyOf(row), row)
    segOptions.value = agingSegOptions([...segments.values()])
    const projection = agingProjection(rows, NUM_CH)
    chartController.seriesData = projection.seriesData; chartController.viSeries = projection.viSeries
    latestTemps.value = projection.latestTemps; latestV.value = projection.latestV; latestI.value = projection.latestI
    if (resetPage) currentPage.value = 1
    updateChart(); updateViChart()
  }
  const recordState = useTestRecords('aging', { records: liveRecords, isActive: () => !disposed, onLoad: rows => {
    liveRecords.value = rows.slice()
    if (history) return
    projectRecords(rows)
  } })
  function addRecord(row) {
    if (disposed || !row || row.n == null) return
    const result = recordState.receive(row)
    if (!result.changed) return
    liveRevision++
    if (history) return
    if (row.retry === true) { projectRecords(liveRecords.value); return }
    records.value.push(row)
    appendAgingSummary(summary.value, row)
    if (!segments.has(segKeyOf(row))) { segments.set(segKeyOf(row), row); segOptions.value = agingSegOptions([...segments.values()]) }
    const projection = agingProjection([row], NUM_CH)
    latestTemps.value = projection.latestTemps; latestV.value = projection.latestV; latestI.value = projection.latestI
    for (let index = 0; index < NUM_CH; index++) chartController.seriesData[index].push(...projection.seriesData[index])
    chartController.viSeries.v.push(...projection.viSeries.v); chartController.viSeries.i.push(...projection.viSeries.i)
    chartController.scheduleUpdate()
  }
  const session = useSingleTestSession('aging', { onRecord: addRecord, reload: loadRecords, onDone: () => {
    if (disposed) return
    chartController.cancelPending(); updateChart(); updateViChart()
  } })
  const { running, statusMsg, testDuration, canStop, progress } = session
  const plan = computed(() => agingPlan(form.collectAgingParams()))
  watch([coolEnabled, coolMode], () => {
    if (!lastValidationError || plan.value.error === lastValidationError) return
    if (statusMsg.value === lastValidationError) statusMsg.value = ''
    lastValidationError = null
  }, { flush: 'sync' })
  const viewingHistory = ref(false)
  const recordRows = computed(() => records.value.map((record, sourceIndex) => ({ record, sourceIndex, ordinal: sourceIndex + 1 })))
  const filteredRows = computed(() => {
    const query = search.value.trim().toLowerCase()
    if (!query && recordFilter.value === 'all' && qualityFilter.value === 'all') return recordRows.value
    return recordRows.value.filter(({ record: row, ordinal }) => (recordFilter.value === 'all' || segKeyOf(row) === recordFilter.value)
      && (qualityFilter.value === 'all' || measurementQuality(row).level === qualityFilter.value)
      && (!query || [ordinal, row.ts, row.timestamp, row.point, row.ac_v, ...measurementReasons(row)].join(' ').toLowerCase().includes(query)))
  })
  const filteredRecords = computed(() => filteredRows.value.map(row => row.record))
  const totalPages = computed(() => Math.max(1, Math.ceil(filteredRecords.value.length / pageSize)))
  const pagedRows = computed(() => filteredRows.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))
  const pagedRecords = computed(() => pagedRows.value.map(row => row.record))
  watch([search, recordFilter, qualityFilter], () => { currentPage.value = 1 })
  watch(totalPages, value => { currentPage.value = Math.min(currentPage.value, value) })
  watch(viewFilter, () => { updateChart(); updateViChart() })
  watch(smoothMode, value => { saveAgingSmoothMode(displayStorage, value); updateChart() })
  watch([channelNames, channelEnabled], () => { updateChart(); updateViChart() }, { deep: true })
  watch(channelEnabled, () => { summary.value = agingSummary(records.value, activeChannelIndexes.value) }, { deep: true })

  async function loadRecords() {
    if (disposed) return false
    const loaded = await recordState.load()
    if (!disposed && recordState.error.value) statusMsg.value = recordState.error.value
    return loaded
  }
  async function startTest() {
    if (disposed || running.value || viewingHistory.value) return
    const result = validateAgingParams(form.collectAgingParams())
    if (result.error) { lastValidationError = result.error; session.rejectStart(result.error); return }
    lastValidationError = null
    if (syncTimer) { clearTimeout(syncTimer); syncTimer = null }
    const previous = records.value.slice(), version = liveRevision
    session.begin()
    recordState.resetLocal(); projectRecords([], true)
    try {
      const response = await session.postStart({ ...result.config, ...form.collectBackupFormState() })
      if (disposed) return
      if (response?.ok !== true) throw new Error(response?.error || '服务器拒绝启动，未提供原因')
      session.announceStart(response, `老化测试已启动，每点${fmtDuration(result.config.duration_sec)}`)
    } catch (error) {
      if (disposed) return
      session.failStart(error)
      if (liveRevision === version) { liveRecords.value = previous.slice(); projectRecords(previous, true) }
    }
  }
  async function stopTest() { if (!disposed && canStop.value) await session.stop() }
  async function clearAll() {
    if (disposed || running.value || viewingHistory.value) return
    if (records.value.length && !(await confirm('确定要清空所有老化采样记录吗？'))) return
    if (disposed || running.value || viewingHistory.value) return
    if (!(await recordState.clear())) { if (!disposed) statusMsg.value = recordState.error.value; return }
    if (disposed) return
    projectRecords([], true)
    statusMsg.value = recordState.warning?.value || '已清空'
  }
  function loadBackupRecords(rows, params = {}, _file, backupTime) {
    if (disposed || running.value || !Array.isArray(rows)) return
    const previous = history || { form: form.collectBackupFormState() }
    if (params && typeof params === 'object' && Object.keys(params).length && !applyLocalParams(params, false)) return
    history = { ...previous, backupTime }; viewingHistory.value = true
    projectRecords(rows, true)
    viewFilter.value = 'all'; recordFilter.value = 'all'
    statusMsg.value = '正在查看历史备份；恢复当前数据后可启动测试'
  }
  function restoreBackupRecords() {
    if (disposed || !history) return
    const previous = history; history = null; viewingHistory.value = false
    applyLocalParams(previous.form); projectRecords(liveRecords.value, true)
    statusMsg.value = '已恢复当前记录和完整参数'
  }
  function setCoolMode(value) {
    if (running.value || disposed || !['simple', 'strict'].includes(value)) return
    coolMode.value = value
    saveConfig()
  }
  function switchMode(value) { if (!running.value && !disposed) { usePD.value = value; saveConfig() } }
  function autoCalcPoints() {
    const full = _num(fullLoadCurrent.value)
    if (running.value || full === null || full <= 0) return
    adapterCurrents.value = [.1, .25, .5, .75, 1].map((pct, index) => ({ checked: adapterCurrents.value[index]?.checked ?? true, value: Math.round(full * pct * 1000) / 1000 }))
    saveConfig()
  }
  function autoFillRow(row) {
    const full = _num(row.fullLoad)
    if (running.value || full === null || full < 0) return
    row.currents = PD_PCTS.map(pct => Math.round(full * pct * 1000) / 1000); saveConfig()
  }
  function fillProfile(rows) {
    if (running.value) return
    const profile = PD_POWER_PROFILES[pdRatedPower.value]
    if (!profile) { saveConfig(); return }
    if (rows === pdRows.value && rows.length >= 8) {
      const previous = [...rows]
      rows.splice(0, rows.length, ...[5, 9, 12, 15, 20, 28, 36, 48].map(v => previous.find(row => row.v === v && !row.id?.startsWith('pd-group-'))
        || { v, checked: false, fullLoad: 0, currents: PD_PCTS.map(() => 0) }))
    }
    for (const row of rows) { row.checked = profile[row.v] != null; if (row.checked) { row.fullLoad = profile[row.v]; autoFillRow(row) } else { row.fullLoad = 0; row.currents = PD_PCTS.map(() => 0) } }
    saveConfig()
  }
  const pdAutoFillByPower = () => fillProfile(pdRows.value), qcAutoFillByPower = () => fillProfile(qcRows.value)
  function ufcsAutoFillCurrents() {
    const full = _num(ufcsFullLoad.value)
    if (running.value || full === null || full < 0) return
    ufcsCurrents.value = PD_PCTS.map(pct => Math.round(full * pct * 1000) / 1000); saveConfig()
  }
  const onPdRowCheckChange = saveConfig
  const exports = createAgingExport({ records, statusMsg, activeChannelIndexes, channelNames, fmtElapsed, fmtVolt, fmtAmp, fmtTemp, showToast,
    vfGroups, chartController, durationHours, viewFilter, segKeyOf, coolMode, COOL_STRICT_MAX_SEC: 3600, COOL_SIMPLE_SEC: 900,
    fmtDuration, isActive: () => !disposed, samplingSettings })
  const { exporting, exportXlsx: exportCurrentXlsx } = useTestExport('aging', (...args) => { if (!disposed) showToast(...args) })
  async function exportXlsx() {
    if (disposed || exporting.value) return false
    if (!viewingHistory.value) return exportCurrentXlsx()
    exporting.value = true
    try { return await exports.exportBackupXlsx(history?.backupTime) } finally { if (!disposed) exporting.value = false }
  }
  onMounted(async () => {
    const saved = parameterStorage.load()
    if (saved) {
      suppressPublish = true
      try { form.applyStoredConfig(saved) } catch (error) { showToast('老化参数加载失败: ' + error.message, 'error') }
      finally { suppressPublish = false }
    }
    await loadRecords()
    if (disposed) return
    await nextTick()
    if (disposed) return
    initChart(); initViChart(); updateChart(); updateViChart()
  })
  onUnmounted(() => { if (history) parameterStorage.save(history.form); disposed = true; if (syncTimer) clearTimeout(syncTimer); recordState.dispose?.(); chartController.dispose(); exports.dispose?.(); parameterStorage.flush() })
  return { ...state, activeCustomGroups, resetCustomGroups, durationHoursInput, CHART_COLORS, activeChannelIndexes, coolModeHint, AGING_SETTING_FIELDS, saveConfig, setCoolMode, switchMode,
    autoCalcPoints, autoFillRow, pdAutoFillByPower, qcAutoFillByPower, ufcsAutoFillCurrents, onPdRowCheckChange,
    running, statusMsg, testDuration, canStop, progress, records, startTest, stopTest, clearAll, loadBackupRecords, restoreBackupRecords,
    latestTemps, latestV, latestI, connOk, chartCanvas, viChartCanvas, viewFilter, smoothMode, AGING_SMOOTH_MODES, recordFilter, qualityFilter, search, summary, plan,
    segOptions, filteredRecords, pagedRecords, pagedRows, currentPage, pageSize, totalPages, updateChart, fmtTemp, fmtVolt, fmtAmp, fmtElapsed,
    fmtDuration, measurementQuality, measurementReasons, measurementDetails, formatMeasurement, viewingHistory,
    ...exports, exporting, exportXlsx }
}
