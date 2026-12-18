import { computed, ref } from 'vue'
import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'
import { defaultVoltageGroups, scopeDefaults, PD_VOLTS, QC_VOLTS } from '../ripple/state.js'
export function createDynamicState() {
  const rows = voltages => voltages.map(v => ({ v, checked: PD_POWER_PROFILES[65][v] != null, low: Math.round((PD_POWER_PROFILES[65][v] ?? 0) * .1 * 1000) / 1000, high: Math.round((PD_POWER_PROFILES[65][v] ?? 0) * .9 * 1000) / 1000 }))
  const state = Object.fromEntries(Object.entries({ vfGroups: defaultVoltageGroups(), testMode: 'adapter', ratedCurrent: 5, curLow: .5, curHigh: 4.5,
    protocolRatedPowers: { pd: 65, qc: 65 }, fastChargeProtocol: 'pd', pdDynamicRows: rows(PD_VOLTS), qcDynamicRows: rows(QC_VOLTS), ufcsVoltage: 9000, ufcsCurLow: .3, ufcsCurHigh: 2.7,
    sampleInterval: .2, measurementTimeout: 12, sampleCount: 1, maxRetries: 3, cycles: 1,
    freqHz: 100, dutyPct: 50, slewRate: null, slewAutomatic: true, ...scopeDefaults(false),
  }).map(([key, value]) => [key, ref(value)]))
  state.pdRatedPower = computed({
    get: () => state.protocolRatedPowers.value[state.fastChargeProtocol.value === 'qc' ? 'qc' : 'pd'],
    set: value => { state.protocolRatedPowers.value = { ...state.protocolRatedPowers.value, [state.fastChargeProtocol.value === 'qc' ? 'qc' : 'pd']: value } },
  })
  return state
}
