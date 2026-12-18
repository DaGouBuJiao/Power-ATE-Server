export const PD_GROUP_VOLTAGES = Object.freeze([5, 9, 12, 15, 20, 28, 36, 48])
export function pdGroupId(rows = []) {
  const used = new Set(rows.map(row => row.id))
  let index = 1
  while (used.has(`pd-group-${index}`)) index++
  return `pd-group-${index}`
}
export function hasPdGroup(row, fullKey = 'fullLoad') {
  return !!row.checked || Number(row[fullKey]) > 0
}
export function clearPdGroup(row, fullKey = 'fullLoad') {
  row.checked = false
  row[fullKey] = 0
  row.currents = row.currents.map(() => 0)
}
export function movePdGroup(rows, row, voltage) {
  if (!rows.includes(row) || !PD_GROUP_VOLTAGES.includes(Number(voltage))) return null
  row.v = Number(voltage)
  return row
}
export function addPdGroup(rows, pcts, fullKey = 'fullLoad') {
  if (rows.length >= 30) return null
  const row = { id: pdGroupId(rows), v: 5, checked: true,
    [fullKey]: 3, currents: pcts.map(pct => Math.round(3 * pct.val * 1000) / 1000) }
  rows.push(row)
  return row
}
