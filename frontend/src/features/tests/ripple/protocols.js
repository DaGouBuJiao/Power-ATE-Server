import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'
import { measurementNumber } from './workflow.js'
import { PD_PCTS, PD_VOLTS } from './state.js'

/** Protocol changes restore drafts. Only an explicit preset selection replaces a table. */
export function createRippleProtocols(state, save = () => {}) {
  const { pdRows, qcRows, pdPcts, pdRatedPower, fastChargeProtocol, ufcsFullLoad, ufcsCurrents } = state
  function fillRowsByPower(rows) {
    const profile = PD_POWER_PROFILES[pdRatedPower.value]
    if (!profile) { save(); return }
    if (rows === pdRows.value) {
      const previous = [...rows]
      rows.splice(0, rows.length, ...PD_VOLTS.map(v => previous.find(row => row.v === v && !row.id?.startsWith('pd-group-'))
        || { v, checked: false, full: 0, currents: PD_PCTS.map(() => 0) }))
    }
    pdPcts.value.forEach(column => { column.checked = column.val === 0 || column.val === 1 })
    rows.forEach(row => {
      row.checked = profile[row.v] != null
      row.full = profile[row.v] ?? 0
      row.currents = PD_PCTS.map(percent => Math.round(row.full * percent * 1000) / 1000)
    })
    save()
  }
  function rippleAutoFillRow(row) {
    const full = measurementNumber(row.full)
    if (full == null || full <= 0) return
    pdPcts.value.forEach((column, index) => { if (column.checked) row.currents[index] = Math.round(full * column.val * 1000) / 1000 })
    save()
  }
  function onPctCheckChange(index) {
    const column = pdPcts.value[index]
    if (column?.checked) {
      const rows = fastChargeProtocol.value === 'ufcs'
        ? [{ checked: true, full: ufcsFullLoad.value, currents: ufcsCurrents.value }]
        : fastChargeProtocol.value === 'qc' ? qcRows.value : pdRows.value
      for (const row of rows) {
        const full = measurementNumber(row.full)
        if (row.checked && full != null && full > 0) row.currents[index] = Math.round(full * column.val * 1000) / 1000
      }
    }
    save()
  }
  return { autoFillPDPower: () => fillRowsByPower(pdRows.value), qcAutoFillByPower: () => fillRowsByPower(qcRows.value),
    onFastChargeProtocolChange: save, rippleAutoFillRow, rippleQCAutoFillRow: rippleAutoFillRow, onPctCheckChange }
}
