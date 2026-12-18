import { _num, agingSweep } from './model.js'
import { AGING_SETTING_FIELDS, agingSettingFields, restoreAgingSettings } from './request.js'
import { collectMeasurementSettings } from '../waveform/request.js'
import { restoreProtocolRatedPowers } from '../../../utils/protocolPower.js'

/** Full editor snapshots and executable parameters are separate, lossless contracts. */
export function createAgingForm(state) {
  const { vfGroups, adapterCurrents, fastChargeProtocol, pdRows, qcRows, pdPcts, ufcsCurrents, ufcsVoltage,
    usePD, testMode, sweepStart, sweepEnd, sweepStep, channelNames, channelEnabled, durationHours,
    coolEnabled, coolMode, NUM_CH } = state
  const customFastChargeGroups = state.customFastChargeGroups || { value: { pd: null, qc: null, ufcs: null } }
  const clone = value => JSON.parse(JSON.stringify(value))
  const optional = ['fullLoadCurrent', 'pdRatedPower', 'protocolRatedPowers', 'ufcsFullLoad', 'samplingSettings']
  const snapshots = { vfGroups, adapterCurrents, fastChargeProtocol, pdRows, qcRows, pdPcts, ufcsCurrents,
    ufcsVoltage, usePD, testMode, sweepStart, sweepEnd, sweepStep, channelNames, channelEnabled,
    durationHours, coolEnabled, coolMode, customFastChargeGroups }
  for (const name of optional) if (state[name]) snapshots[name] = state[name]
  function enforceZeroLoad(snapshot) {
    const zeroColumns = (snapshot.pdPcts || []).flatMap((pct, index) => pct.val === 0 ? [index] : [])
    const arrays = [...(snapshot.pdRows || []), ...(snapshot.qcRows || [])].map(row => row.currents)
    arrays.push(snapshot.ufcsCurrents)
    for (const values of arrays) if (Array.isArray(values)) for (const index of zeroColumns) values[index] = 0
    return snapshot
  }
  function collectBackupFormState() {
    return { ...(state.protocolRatedPowers ? { protocol_rated_powers: clone(state.protocolRatedPowers.value) } : {}),
      form_state: enforceZeroLoad(Object.fromEntries(Object.entries(snapshots).map(([key, reference]) => [key, clone(reference.value)]))) }
  }
  function restorePowers(params, source = params.form_state || {}) {
    if (!state.protocolRatedPowers) return
    state.protocolRatedPowers.value = restoreProtocolRatedPowers({ protocol: fastChargeProtocol.value,
      legacyPower: source.pdRatedPower ?? params.pd_rated_power, powers: params.protocol_rated_powers ?? source.protocolRatedPowers,
      tables: { pd: pdRows.value, qc: qcRows.value }, pcts: pdPcts.value, current: state.protocolRatedPowers.value })
  }
  function collectVFGroups() { return vfGroups.value.flatMap((group, index) => group.selected ? [[index + 1, group.v, group.f]] : []) }
  function collectCurrents() { return adapterCurrents.value.filter(point => point.checked).map(point => point.value) }
  function collectFastChargeCurrents() {
    const pdCurrentsMap = {}, validVolts = [], pdGroups = []
    const custom = customFastChargeGroups.value[fastChargeProtocol.value]
    if (Array.isArray(custom)) {
      for (const group of custom) { validVolts.push(group.v); pdCurrentsMap[String(group.v)] = group.currents.slice() }
      return { pdCurrentsMap, validVolts, pdGroups: custom.every(group => _num(group.full_load) > 0) ? clone(custom) : [] }
    }
    const selected = values => pdPcts.value.flatMap((percent, index) => percent.checked ? [percent.val === 0 ? 0 : values[index]] : [])
    if (fastChargeProtocol.value === 'ufcs') {
      const voltage = _num(ufcsVoltage.value)
      const v = voltage === null ? null : voltage / 1000
      validVolts.push(v); pdCurrentsMap[String(v)] = selected(ufcsCurrents.value)
      pdGroups.push({ id: 'ufcs', v, full_load: state.ufcsFullLoad?.value || Math.max(...ufcsCurrents.value), currents: selected(ufcsCurrents.value) })
    } else {
      const rows = fastChargeProtocol.value === 'qc' ? qcRows.value : pdRows.value
      for (const row of rows.filter(row => row.checked)) {
        validVolts.push(row.v); pdCurrentsMap[String(row.v)] = selected(row.currents)
        pdGroups.push({ id: row.id || `row-${rows.indexOf(row)}`, v: row.v, full_load: row.fullLoad, currents: selected(row.currents) })
      }
    }
    return { pdCurrentsMap, validVolts, pdGroups }
  }
  function collectAgingParams() {
    let currents, pdVList = [null], pdCurrentsMap = {}, pdGroups = [], error
    const vf = collectVFGroups()
    if (!vf.length) { currents = []; pdVList = [] }
    else if (usePD.value) {
      const result = collectFastChargeCurrents()
      pdVList = result.validVolts; pdCurrentsMap = result.pdCurrentsMap; pdGroups = result.pdGroups
      currents = pdGroups.length ? pdGroups.flatMap(group => group.currents) : Object.values(pdCurrentsMap).flat()
    } else if (testMode.value === 'sweep') {
      const result = agingSweep(sweepStart.value, sweepEnd.value, sweepStep.value)
      currents = result.currents || []; error = result.error
    } else currents = collectCurrents()
    const hours = _num(durationHours.value)
    return {
      channel_names: channelNames.value.map((name, index) => typeof name === 'string' && name.trim() ? name.trim() : `CH${index + 1}`),
      channel_enabled: channelEnabled.value.slice(), duration_sec: hours === null ? null : Math.round(hours * 3600),
      cool_enabled: coolEnabled.value, cool_mode: coolMode.value, vf_groups: vf,
      pd_v_list: pdVList, currents, pd_currents: pdCurrentsMap, ...(pdGroups.length ? { pd_groups: pdGroups } : {}), use_pd: usePD.value,
      fast_charge_protocol: fastChargeProtocol.value, ...collectMeasurementSettings(state.samplingSettings?.value, agingSettingFields(coolEnabled.value, coolMode.value)),
      ...(error ? { _validation_error: error } : {}),
    }
  }
  function applyAgingParams(params = {}) {
    if (params.form_state && typeof params.form_state === 'object' && !Array.isArray(params.form_state)) {
      const custom = params.form_state.customFastChargeGroups
      if (custom && ['pd', 'qc', 'ufcs'].some(protocol => custom[protocol] != null && (!Array.isArray(custom[protocol]) || custom[protocol].length > 30
        || custom[protocol].some(group => !group || typeof group !== 'object' || !Array.isArray(group.currents) || group.currents.length > 1000)))) throw new Error('备份自定义电流点格式无效')
      for (const [key, reference] of Object.entries(snapshots)) {
        if (!Object.hasOwn(params.form_state, key)) continue
        const value = params.form_state[key], current = reference.value
        if (Array.isArray(current)) {
          if (!Array.isArray(value) || value.length > 1000) throw new Error(`备份表单 ${key} 必须为有界数组`)
          if (['vfGroups', 'adapterCurrents', 'pdRows', 'qcRows', 'pdPcts'].includes(key) && value.some(row => !row || typeof row !== 'object' || Array.isArray(row))) throw new Error(`备份表单 ${key} 包含无效行`)
          if (['channelNames', 'channelEnabled'].includes(key) && value.length !== NUM_CH) throw new Error('备份必须包含8个温度通道')
        } else if (typeof current === 'boolean' && typeof value !== 'boolean') throw new Error(`备份表单 ${key} 必须为布尔值`)
        else if (current && typeof current === 'object' && (!value || typeof value !== 'object' || Array.isArray(value))) throw new Error(`备份表单 ${key} 必须为对象`)
      }
      for (const [key, reference] of Object.entries(snapshots)) if (Object.hasOwn(params.form_state, key)) reference.value = key === 'samplingSettings' ? restoreAgingSettings(clone(params.form_state[key])) : clone(params.form_state[key])
      enforceZeroLoad(Object.fromEntries(Object.entries(snapshots).map(([key, reference]) => [key, reference.value])))
      if (!Object.hasOwn(params.form_state, 'customFastChargeGroups')) customFastChargeGroups.value = { pd: null, qc: null, ufcs: null }
      restorePowers(params)
      return
    }
    if (Array.isArray(params.channel_names)) channelNames.value = Array.from({ length: NUM_CH }, (_, index) => typeof params.channel_names[index] === 'string' ? params.channel_names[index] : `CH${index + 1}`)
    if (Array.isArray(params.channel_enabled)) channelEnabled.value = Array.from({ length: NUM_CH }, (_, index) => typeof params.channel_enabled[index] === 'boolean' ? params.channel_enabled[index] : true)
    const duration = _num(params.duration_sec)
    if (duration !== null && duration > 0) durationHours.value = duration / 3600
    if (typeof params.cool_enabled === 'boolean') coolEnabled.value = params.cool_enabled
    else if (_num(params.cool_sec) !== null) coolEnabled.value = _num(params.cool_sec) > 0
    if (['strict', 'simple'].includes(params.cool_mode)) coolMode.value = params.cool_mode
    if (Array.isArray(params.vf_groups)) {
      vfGroups.value.forEach(group => { group.selected = false })
      for (const group of params.vf_groups) {
        if (!Array.isArray(group)) continue
        const indexed = group.length >= 3
        const index = indexed ? _num(group[0]) - 1 : vfGroups.value.findIndex(value => !value.selected)
        if (Number.isInteger(index) && index >= 0 && index < vfGroups.value.length) vfGroups.value[index] = { selected: true, v: group[indexed ? 1 : 0], f: group[indexed ? 2 : 1] }
      }
    }
    if (typeof params.use_pd === 'boolean') usePD.value = params.use_pd
    if (['pd', 'qc', 'ufcs'].includes(params.fast_charge_protocol)) fastChargeProtocol.value = params.fast_charge_protocol
    if (!usePD.value && Array.isArray(params.currents)) {
      // A historical request may contain custom points absent from the current editor.
      testMode.value = 'points'
      adapterCurrents.value = params.currents.map(value => ({ checked: true, value }))
      while (adapterCurrents.value.length < 5) adapterCurrents.value.push({ checked: false, value: 0 })
    }
    if (usePD.value && params.pd_currents && typeof params.pd_currents === 'object') {
      const map = params.pd_currents
      // A compact request has no percentage mask or declared full-load rating.
      // Keep its points verbatim in a custom editor instead of guessing 0/10/25/... .
      const groups = Array.isArray(params.pd_groups) && params.pd_groups.length ? clone(params.pd_groups)
        : Object.entries(map).filter(([, values]) => Array.isArray(values)).map(([voltage, values], index) => ({ id: `legacy-${index}`, v: _num(voltage), currents: values.slice() }))
      customFastChargeGroups.value = { ...customFastChargeGroups.value, [fastChargeProtocol.value]: groups }
      if (fastChargeProtocol.value === 'ufcs' && groups.length) ufcsVoltage.value = groups[0].v * 1000
      if (state.protocolRatedPowers && fastChargeProtocol.value !== 'ufcs') state.protocolRatedPowers.value = { ...state.protocolRatedPowers.value, [fastChargeProtocol.value]: 0 }
    }
    if (state.samplingSettings) state.samplingSettings.value = restoreAgingSettings({ ...state.samplingSettings.value,
      ...Object.fromEntries(AGING_SETTING_FIELDS.filter(field => Object.hasOwn(params, field.key)).map(field => [field.key, params[field.key]])) })
  }
  function applyStoredConfig(saved) {
    if (saved.form_state) { applyAgingParams(saved); return }
    const aliases = { adapter_currents: 'adapterCurrents', fast_charge_protocol: 'fastChargeProtocol', pd_rows: 'pdRows', qc_rows: 'qcRows',
      pd_pcts: 'pdPcts', ufcs_currents: 'ufcsCurrents', ufcs_voltage: 'ufcsVoltage', ufcs_full_load: 'ufcsFullLoad',
      use_pd: 'usePD', test_mode: 'testMode', sweep_start: 'sweepStart', sweep_end: 'sweepEnd', sweep_step: 'sweepStep',
      channel_names: 'channelNames', channel_enabled: 'channelEnabled', duration_hours: 'durationHours', cool_enabled: 'coolEnabled',
      cool_mode: 'coolMode', full_load_current: 'fullLoadCurrent', pd_rated_power: 'pdRatedPower', sampling_settings: 'samplingSettings' }
    const next = collectBackupFormState().form_state
    // The temporary snapshot is not evidence of a legacy file's power presets.
    delete next.protocolRatedPowers
    for (const [legacy, key] of Object.entries(aliases)) if (Object.hasOwn(saved, legacy) && Object.hasOwn(next, key)) next[key] = clone(saved[legacy])
    if (!Object.hasOwn(saved, 'cool_enabled') && _num(saved.cool_sec) !== null) next.coolEnabled = _num(saved.cool_sec) > 0
    if (Array.isArray(saved.vf_groups)) for (const group of saved.vf_groups) {
      if (!Array.isArray(group)) continue
      const index = _num(group[0]) - 1
      if (Number.isInteger(index) && index >= 0 && index < next.vfGroups.length) next.vfGroups[index] = { selected: true, v: group[1], f: group[2] }
    }
    if (Array.isArray(saved.vf_selected)) next.vfGroups.forEach((group, index) => { if (typeof saved.vf_selected[index] === 'boolean') group.selected = saved.vf_selected[index] })
    if (state.samplingSettings) next.samplingSettings = { ...next.samplingSettings,
      ...Object.fromEntries(AGING_SETTING_FIELDS.filter(field => Object.hasOwn(saved, field.key)).map(field => [field.key, saved[field.key]])) }
    applyAgingParams({ form_state: next, protocol_rated_powers: saved.protocol_rated_powers })
  }
  return { collectVFGroups, collectCurrents, collectFastChargeCurrents, collectAgingParams, applyAgingParams, collectBackupFormState, applyStoredConfig }
}
