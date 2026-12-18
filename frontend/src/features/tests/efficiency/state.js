import { computed, ref } from 'vue'
import { EFFICIENCY_SAMPLING_DEFAULTS } from './sampling.js'

export const EFFICIENCY_PD_VOLTS = Object.freeze([5, 9, 12, 15, 20, 28, 36, 48])
export const EFFICIENCY_QC_VOLTS = Object.freeze([5, 9, 12, 20])
export const EFFICIENCY_PCTS = Object.freeze([0, .1, .25, .5, .75, 1])
const currents = full => EFFICIENCY_PCTS.map(pct => Math.round(full * pct * 1000) / 1000)
const rows = volts => volts.map(v => ({ v, checked: true, fullLoad: v <= 15 ? 3 : 5, currents: currents(v <= 15 ? 3 : 5) }))

/** One source of fresh defaults for first load and explicit reset. */
export function efficiencyDefaultValues() {
  return {
    vfGroups: [90, 115, 230, 264, 100, 175].map((v, i) => ({ selected: i < 4, v, f: [60, 60, 50, 50, 60, 50][i] })),
    adapterCurrents: [.5, 1.25, 2.5, 3.75, 5].map(value => ({ checked: true, value })),
    usePD: false, pdVoltage: 20, pdCurrent: 3, pdRatedPower: 65, protocolRatedPowers: { pd: 65, qc: 65 },
    useWarmup: true, minAgingTime: 600, ...EFFICIENCY_SAMPLING_DEFAULTS, fastMode: false,
    testMode: 'points', fullLoadCurrent: 5, sweepStart: .1, sweepEnd: 5, sweepStep: .1,
    pdPcts: EFFICIENCY_PCTS.map(val => ({ val, checked: val !== 0 })),
    pdRows: rows(EFFICIENCY_PD_VOLTS), qcRows: rows(EFFICIENCY_QC_VOLTS),
    fastChargeProtocol: 'pd', ufcsVoltage: 9000, ufcsFullLoad: 3, ufcsCurrents: currents(3),
  }
}

export function createEfficiencyState() {
  const state = Object.fromEntries(Object.entries(efficiencyDefaultValues()).map(([key, value]) => [key, ref(value)]))
  state.pdRatedPower = computed({
    get: () => state.protocolRatedPowers.value[state.fastChargeProtocol.value === 'qc' ? 'qc' : 'pd'],
    set: value => { state.protocolRatedPowers.value = { ...state.protocolRatedPowers.value, [state.fastChargeProtocol.value === 'qc' ? 'qc' : 'pd']: value } },
  })
  return state
}

export function resetEfficiencyState(state) {
  for (const [key, value] of Object.entries(efficiencyDefaultValues())) if (key !== 'pdRatedPower') state[key].value = value
}
