import { applyVoltageGroups, collectVoltageGroups, measurementNumber, collectScopeParameters, applyScopeParameters } from './workflow.js'
import { buildRippleRequest } from './request.js'
import { normalizeRippleZeroLoad } from './zeroLoad.js'

/** Full table editing is separate from the compact matrix submitted to the test. */
export function createRippleForm({ vfGroups, testMode, fastChargeProtocol, pdRatedPower, protocolRatedPowers, adapterCurrents, pdRows, qcRows, PD_PCTS, pdPcts, ufcsVoltage, ufcsFullLoad, ufcsCurrents, sampleInterval, measurementTimeout, sampleCount, maxRetries, ...scope }) {
  function expandCurrents(current, values) {
    if (values.length === PD_PCTS.length) return values.slice()
    const next = current.slice()
    let index = 0
    pdPcts.value.forEach((column, position) => { if (column.checked) next[position] = values[index++] ?? null })
    return next
  }
  function applyRippleParams(params) {
    applyScopeParameters(scope, params)
    applyVoltageGroups(vfGroups.value, params.vf_groups)
    if (typeof params.use_pd === 'boolean') testMode.value = params.use_pd ? 'pd' : 'adapter'
    if (params.fast_charge_protocol) fastChargeProtocol.value = params.fast_charge_protocol
    for (const [key, target] of [['sample_interval_s', sampleInterval], ['measurement_timeout_s', measurementTimeout], ['sample_count', sampleCount], ['max_retries', maxRetries]]) if (target && params[key] != null) target.value = params[key]
    const currents = params.test_currents
    if (!currents || typeof currents !== 'object' || Array.isArray(currents)) return
    if (Array.isArray(currents.null)) {
      const values = currents.null
      adapterCurrents.value.forEach(point => { point.checked = values.some(value => measurementNumber(value) === measurementNumber(point.value)) })
      // Preserve custom currents absent from this client's old presets.
      values.forEach(value => {
        if (adapterCurrents.value.some(point => measurementNumber(point.value) === measurementNumber(value))) return
        const available = adapterCurrents.value.findIndex(point => !point.checked)
        if (available >= 0) adapterCurrents.value[available] = { checked: true, value }
        else adapterCurrents.value.push({ checked: true, value })
      })
      return
    }
    const voltageList = Array.isArray(params.pd_v_list) ? params.pd_v_list : []
    const rows = fastChargeProtocol.value === 'pd' ? pdRows.value : fastChargeProtocol.value === 'qc' ? qcRows.value : []
    rows.forEach(row => {
      row.checked = voltageList.some(value => measurementNumber(value) === row.v)
      if (Array.isArray(currents[String(row.v)])) row.currents = expandCurrents(row.currents, currents[String(row.v)])
    })
    if (fastChargeProtocol.value === 'ufcs' && voltageList.length) {
      const voltage = measurementNumber(voltageList[0])
      ufcsVoltage.value = voltage == null ? null : Math.round(voltage * 1000)
      if (Array.isArray(currents[String(voltageList[0])])) ufcsCurrents.value = expandCurrents(ufcsCurrents.value, currents[String(voltageList[0])])
    }
    normalizeRippleZeroLoad({ pdPcts, pdRows, qcRows, ufcsCurrents })
  }
  const collectVFGroups = () => collectVoltageGroups(vfGroups.value)
  const collectAdapterCurrents = () => adapterCurrents.value.filter(point => point.checked).map(point => point.value)
  function collectFastChargeCurrents() {
    const testCurrents = {}, validVolts = [], pdGroups = []
    const selected = values => pdPcts.value.flatMap((column, index) => column.checked ? [column.val === 0 ? 0 : values[index]] : [])
    const rows = fastChargeProtocol.value === 'pd' ? pdRows.value : fastChargeProtocol.value === 'qc' ? qcRows.value : []
    rows.filter(row => row.checked).forEach(row => { testCurrents[row.v] = selected(row.currents); validVolts.push(row.v)
      pdGroups.push({ id: row.id || `row-${rows.indexOf(row)}`, v: row.v, full_load: row.full, currents: selected(row.currents) }) })
    if (fastChargeProtocol.value === 'ufcs') {
      const raw = measurementNumber(ufcsVoltage.value)
      const voltage = raw == null ? null : raw / 1000
      testCurrents[String(voltage)] = selected(ufcsCurrents.value); validVolts.push(voltage)
      pdGroups.push({ id: 'ufcs', v: voltage, full_load: ufcsFullLoad?.value || Math.max(...ufcsCurrents.value), currents: selected(ufcsCurrents.value) })
    }
    validVolts.sort((a, b) => a - b)
    return { testCurrents, validVolts, pdGroups }
  }
  function collectRippleParams() {
    const usePd = testMode.value === 'pd', fastCharge = collectFastChargeCurrents()
    const request = buildRippleRequest({ vf: collectVFGroups(), usePd, pdVList: usePd ? fastCharge.validVolts : [null],
      testCurrents: usePd ? fastCharge.testCurrents : { null: collectAdapterCurrents() }, pdGroups: usePd ? fastCharge.pdGroups : [] }, { fastChargeProtocol: fastChargeProtocol.value,
      sampleInterval: sampleInterval?.value, measurementTimeout: measurementTimeout?.value, sampleCount: sampleCount?.value, maxRetries: maxRetries?.value, scopeParams: collectScopeParameters(scope) })
    if (protocolRatedPowers) Object.assign(request, { protocol_rated_powers: { ...protocolRatedPowers.value }, pd_rated_power: pdRatedPower.value })
    return request
  }
  return { apply: applyRippleParams, collect: collectRippleParams, applyRippleParams, collectRippleParams, collectVFGroups, collectAdapterCurrents, collectFastChargeCurrents }
}
