import { watch } from 'vue'
import { createParameterStorage } from '../parameterStorage.js'
import { syncFullLoadFromRow } from '../../../utils/pdTable.js'
import { resetEfficiencyState } from './state.js'
import { ADAPTER_POINTS_VERSION, efficiencyCurrentValue, resolveEfficiencyMode, fixedZeroPercentCurrents } from './form.js'

/** Old local storage and canonical shared/backup parameters meet at this boundary. */
export function decodeEfficiencyConfig(saved, current) {
  const cfg = saved?.config || saved || {}
  const result = { ...cfg }
  const mode = resolveEfficiencyMode(cfg, current)
  result.use_pd = mode.usePD
  result.load_mode = mode.loadMode
  if (cfg.pd_voltage != null) result.warmup_pd_voltage = cfg.pd_voltage
  if (cfg.pd_current != null) result.warmup_pd_current = cfg.pd_current
  if (mode.testMode === 'sweep' && cfg.sweep_start != null && cfg.sweep_end != null) {
    const step = Number(cfg.sweep_step)
    result.currents = step > 0 ? [Number(cfg.sweep_start), Number(cfg.sweep_start) + step, Number(cfg.sweep_end)] : []
  }
  const rowList = (rows, legacy = false) => rows?.map(row => ({
    id: row.id, v: row.v ?? row.voltage, checked: row.checked ?? row.selected, fullLoad: row.fullLoad,
    currents: Array.isArray(row.currents) ? [...row.currents]
      : legacy && row.currents && typeof row.currents === 'object'
        ? [0, ...[10, 25, 50, 75, 100].map(key => row.currents[String(key)] ?? 0)] : undefined,
  }))
  if (Array.isArray(cfg.pd_rows)) result.pd_table = rowList(cfg.pd_rows)
  else if (Array.isArray(cfg.pd_table)) result.pd_table = rowList(cfg.pd_table, true)
  if (Array.isArray(cfg.qc_rows)) result.qc_table = rowList(cfg.qc_rows)
  if (!Array.isArray(cfg.adapter_currents) && typeof cfg.currents_str === 'string') {
    result.adapter_currents = cfg.currents_str.split(',').map(value => ({ checked: true, value }))
    result.adapter_points_version = ADAPTER_POINTS_VERSION
  }
  return result
}

/** Owns persistence and sync timers; historical preview never publishes to peers. */
export function createEfficiencyConfiguration({ state, form, publish, storage = globalThis.localStorage, delay = 400 }) {
  const persistence = createParameterStorage('config_efficiency', { storage })
  let timer = null, paused = 0, disposed = false
  const savedFields = new Set()
  const value = key => state[key].value
  function capture() {
    return { ...form.collectEfficiencyParams(),
      vf_selected: value('vfGroups').map(group => !!group.selected),
      adapter_currents: value('adapterCurrents').map(point => ({ ...point })),
      test_mode: value('testMode'), full_load_current: value('fullLoadCurrent'),
      sweep_start: value('sweepStart'), sweep_end: value('sweepEnd'), sweep_step: value('sweepStep'),
      pd_voltage: value('pdVoltage'), pd_current: value('pdCurrent'),
      pd_rows: value('pdRows').map(row => ({ ...row, currents: fixedZeroPercentCurrents(row.currents, value('pdPcts')) })),
      qc_rows: value('qcRows').map(row => ({ ...row, currents: fixedZeroPercentCurrents(row.currents, value('pdPcts')) })),
      ufcs_voltage: value('ufcsVoltage'), ufcs_currents: fixedZeroPercentCurrents(value('ufcsCurrents'), value('pdPcts')),
    }
  }
  function save() { if (!disposed) persistence.save(capture()) }
  function withoutPublish(callback) {
    if (timer) clearTimeout(timer)
    timer = null; paused++
    try { return callback() } finally { paused-- }
  }
  function applyLocal(saved) {
    const cfg = saved?.config || saved || {}
    const decoded = decodeEfficiencyConfig(cfg, { usePD: value('usePD'), testMode: value('testMode') })
    return withoutPublish(() => {
      for (const field of Object.keys(cfg)) savedFields.add(field)
      const selectedSlots = state.vfGroups.value.map(group => group.selected)
      form.applyEfficiencyParams(decoded)
      if (Array.isArray(cfg.vf_selected)) cfg.vf_selected.forEach((selected, index) => {
        if (state.vfGroups.value[index]) state.vfGroups.value[index].selected = !!selected
      })
      else state.vfGroups.value.forEach((group, index) => { group.selected = selectedSlots[index] })
      for (const [field, key] of [['sweep_start', 'sweepStart'], ['sweep_end', 'sweepEnd'], ['sweep_step', 'sweepStep']]) {
        const number = efficiencyCurrentValue(cfg[field])
        if (number !== null && (field !== 'sweep_step' || number > 0)) state[key].value = number
      }
      state.pdRows.value.forEach(row => syncFullLoadFromRow(row, state.pdPcts.value))
      state.qcRows.value.forEach(row => syncFullLoadFromRow(row, state.pdPcts.value))
      if (state.pdPcts.value[5]?.checked && Number(state.ufcsCurrents.value[5]) > 0) state.ufcsFullLoad.value = Number(state.ufcsCurrents.value[5])
    })
  }
  function load() {
    const saved = persistence.load()
    if (saved) applyLocal(saved)
  }
  function applyShared(params) { withoutPublish(() => form.applyEfficiencyParams(params)); save() }
  function applyBackup(params) { withoutPublish(() => form.applyEfficiencyParams(params)); save() }
  function reset() {
    withoutPublish(() => resetEfficiencyState(state)); savedFields.clear(); save()
    publish(form.collectEfficiencyParams())
  }
  const stopWatch = watch(Object.values(state), () => {
    if (paused || disposed) return
    save()
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => { timer = null; if (!disposed) publish(form.collectEfficiencyParams()) }, delay)
  }, { deep: true, flush: 'sync' })
  function dispose() { disposed = true; stopWatch(); if (timer) clearTimeout(timer); timer = null; persistence.flush() }
  return { capture, save, load, applyLocal, applyShared, applyBackup, reset, hasSaved: field => savedFields.has(field), dispose }
}
