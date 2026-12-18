import { computed } from 'vue'
import { hasPdGroup, clearPdGroup, movePdGroup, addPdGroup } from '../utils/pdVoltageGroups.js'
export function usePdVoltageGroups({ rows, power, pcts, fullKey = 'fullLoad', changed }) {
  const pdGroupRows = computed(() => Number(power.value) === 0 ? rows.value.filter(row => hasPdGroup(row, fullKey)) : rows.value)
  const canAddPdGroup = computed(() => rows.value.length < 30)
  function changePdGroup(row, voltage) {
    const target = movePdGroup(rows.value, row, voltage, fullKey)
    if (target) changed(target)
  }
  function removePdGroup(row) {
    if (row.id?.startsWith('pd-group-')) rows.value.splice(rows.value.indexOf(row), 1)
    else clearPdGroup(row, fullKey)
    changed(rows.value.find(candidate => candidate.checked))
  }
  function appendPdGroup() {
    const row = addPdGroup(rows.value, pcts.value, fullKey)
    if (row) changed(row)
  }
  function checkPdGroup(row, checked) { row.checked = checked; changed(row) }
  return { pdGroupRows, canAddPdGroup, changePdGroup, removePdGroup, appendPdGroup, checkPdGroup }
}
