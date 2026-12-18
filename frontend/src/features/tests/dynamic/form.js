import { applyVoltageGroups, collectVoltageGroups, measurementNumber, collectScopeParameters, applyScopeParameters } from '../ripple/workflow.js'
import { buildDynamicRequest } from './request.js'
export function createDynamicForm({ vfGroups, testMode, fastChargeProtocol, pdRatedPower, protocolRatedPowers, curLow, curHigh, pdDynamicRows, qcDynamicRows, ufcsVoltage, ufcsCurLow, ufcsCurHigh, sampleInterval, measurementTimeout, sampleCount, maxRetries, cycles, freqHz, dutyPct, slewRate, slewAutomatic, ...scope }) {
  function applyDynamicParams(params) {
    applyScopeParameters(scope, params)
    if (freqHz && params.freq_hz != null) freqHz.value = params.freq_hz
    if (dutyPct && params.duty_pct != null) dutyPct.value = params.duty_pct
    if (slewRate && Object.prototype.hasOwnProperty.call(params, 'slew_a_per_us')) { slewAutomatic.value = params.slew_a_per_us === null; if (params.slew_a_per_us !== null) slewRate.value = params.slew_a_per_us }
    applyVoltageGroups(vfGroups.value, params.vf_groups)
    if (typeof params.use_pd === 'boolean') testMode.value = params.use_pd ? 'pd' : 'adapter'
    if (params.fast_charge_protocol) fastChargeProtocol.value = params.fast_charge_protocol
    for (const [key, target] of [['sample_interval_s', sampleInterval], ['measurement_timeout_s', measurementTimeout], ['sample_count', sampleCount], ['max_retries', maxRetries], ['cycles', cycles]]) if (target && params[key] != null) target.value = params[key]
    const currents = params.test_currents
    if (!currents || typeof currents !== 'object' || Array.isArray(currents)) return
    if (Array.isArray(currents.null) && currents.null.length === 2) { [curLow.value, curHigh.value] = currents.null; return }
    const rows = fastChargeProtocol.value === 'pd' ? pdDynamicRows.value : fastChargeProtocol.value === 'qc' ? qcDynamicRows.value : []
    rows.forEach(row => {
      const pair = currents[String(row.v)]
      row.checked = Array.isArray(pair) && pair.length === 2
      if (row.checked) [row.low, row.high] = pair
    })
    if (fastChargeProtocol.value === 'ufcs') {
      const key = Object.keys(currents).find(key => measurementNumber(key) != null)
      if (key == null) return
      ufcsVoltage.value = Math.round(measurementNumber(key) * 1000)
      if (Array.isArray(currents[key]) && currents[key].length === 2) [ufcsCurLow.value, ufcsCurHigh.value] = currents[key]
    }
  }
  const collectVFGroups = () => collectVoltageGroups(vfGroups.value)
  function collectDynamicParams() {
    const usePd = testMode.value === 'pd', pdVList = [], testCurrents = {}
    if (!usePd) { pdVList.push(null); testCurrents.null = [curLow.value, curHigh.value] }
    else if (fastChargeProtocol.value === 'ufcs') {
      const raw = measurementNumber(ufcsVoltage.value), voltage = raw == null ? null : raw / 1000
      pdVList.push(voltage); testCurrents[String(voltage)] = [ufcsCurLow.value, ufcsCurHigh.value]
    } else {
      const rows = fastChargeProtocol.value === 'pd' ? pdDynamicRows.value : fastChargeProtocol.value === 'qc' ? qcDynamicRows.value : []
      rows.filter(row => row.checked).forEach(row => { pdVList.push(row.v); testCurrents[row.v] = [row.low, row.high] })
    }
    pdVList.sort((a, b) => a - b)
    const request = buildDynamicRequest({ vf: collectVFGroups(), usePd, pdVList, testCurrents }, { fastChargeProtocol: fastChargeProtocol.value,
      sampleInterval: sampleInterval?.value, measurementTimeout: measurementTimeout?.value, sampleCount: sampleCount?.value, maxRetries: maxRetries?.value, cycles: cycles?.value,
      freqHz: freqHz?.value, dutyPct: dutyPct?.value, scopeParams: collectScopeParameters(scope) })
    if (protocolRatedPowers) Object.assign(request, { protocol_rated_powers: { ...protocolRatedPowers.value }, pd_rated_power: pdRatedPower.value })
    return request
  }
  return { apply: applyDynamicParams, collect: collectDynamicParams, applyDynamicParams, collectDynamicParams, collectVFGroups }
}
