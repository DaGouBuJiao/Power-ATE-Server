import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'

export function createDynamicProtocols(state, save = () => {}) {
  function fill(rows) {
    const profile = PD_POWER_PROFILES[state.pdRatedPower.value]
    if (!profile) { save(); return }
    rows.forEach(row => {
      row.checked = profile[row.v] != null
      row.low = Math.round((profile[row.v] ?? 0) * .1 * 1000) / 1000
      row.high = Math.round((profile[row.v] ?? 0) * .9 * 1000) / 1000
    })
    save()
  }
  return { pdAutoFillByPower: () => fill(state.pdDynamicRows.value), qcAutoFillByPower: () => fill(state.qcDynamicRows.value) }
}
