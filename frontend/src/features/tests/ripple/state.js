import { computed, ref } from 'vue'
import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'
export const PD_PCTS = [0, .1, .25, .5, .75, 1]
export const PD_VOLTS = [5, 9, 12, 15, 20, 28, 36, 48]
export const QC_VOLTS = [5, 9, 12, 20]
export const defaultVoltageGroups = () => [[90, 60], [115, 60], [230, 50], [264, 50], [100, 60], [175, 50]].map(([v, f], index) => ({ enabled: index < 4, v, f }))
export const scopeDefaults = ripple => ({ scopeScale: ripple ? .01 : .5, scopeCoupling: ripple ? 'AC' : 'DC', scopeBandwidth: '20M',
  scopeTimebase: ripple ? .02 : .01, scopeTrigger: ripple ? 'AUTO' : 'SINGLE', scopeAutoScale: true, settleTime: ripple ? 2 : .5, screenshot: true })
export function createRippleState() {
  const rows = voltages => voltages.map(v => ({ v, full: PD_POWER_PROFILES[65][v] ?? 0, checked: PD_POWER_PROFILES[65][v] != null, currents: PD_PCTS.map(pct => Math.round((PD_POWER_PROFILES[65][v] ?? 0) * pct * 1000) / 1000) }))
  const state = Object.fromEntries(Object.entries({ vfGroups: defaultVoltageGroups(), testMode: 'adapter', ratedCurrent: 5,
    adapterCurrents: [0, 1.25, 2.5, 3.75, 5].map((value, index) => ({ checked: index === 0 || index === 4, value })),
    pdRows: rows(PD_VOLTS), pdPcts: PD_PCTS.map((val, index) => ({ val, checked: index === 0 || index === 5 })), protocolRatedPowers: { pd: 65, qc: 65 },
    fastChargeProtocol: 'pd', qcRows: rows(QC_VOLTS), ufcsVoltage: 9000, ufcsFullLoad: 3, ufcsCurrents: PD_PCTS.map(pct => 3 * pct),
    sampleInterval: .2, measurementTimeout: 12, sampleCount: 1, maxRetries: 3,
    ...scopeDefaults(true),
  }).map(([key, value]) => [key, ref(value)]))
  state.pdRatedPower = computed({
    get: () => state.protocolRatedPowers.value[state.fastChargeProtocol.value === 'qc' ? 'qc' : 'pd'],
    set: value => { state.protocolRatedPowers.value = { ...state.protocolRatedPowers.value, [state.fastChargeProtocol.value === 'qc' ? 'qc' : 'pd']: value } },
  })
  return state
}
