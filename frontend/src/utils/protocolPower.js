import { PD_POWER_PROFILES } from './testConstants.js'

const VOLTAGES = { pd: [5, 9, 12, 15, 20, 28, 36, 48], qc: [5, 9, 12, 20] }
const owns = (value, key) => !!value && Object.prototype.hasOwnProperty.call(value, key)
const finite = value => (typeof value === 'number' || typeof value === 'string') && String(value).trim() !== '' && Number.isFinite(Number(value))
export const validProtocolRatedPower = value => finite(value) && (Number(value) === 0 || owns(PD_POWER_PROFILES, Number(value)))
const matchesNumber = (actual, expected) => finite(actual) && [expected, Math.round(expected * 100) / 100, Math.round(expected * 1000) / 1000]
  .some(value => Math.abs(Number(actual) - value) < 1e-8)

/** Recognize an old preset from its actual table without changing any editable data. */
export function inferProtocolRatedPower(rows, { protocol = 'pd', pcts = [], preferred } = {}) {
  if (!Array.isArray(rows) || !rows.length || !VOLTAGES[protocol]) return 0
  const volts = rows.map(row => Number(row?.v ?? row?.voltage))
  if (new Set(volts).size !== volts.length || volts.some(v => !VOLTAGES[protocol].includes(v))) return 0
  const selected = rows.filter(row => row?.checked === true || row?.selected === true)
  if (!selected.length) return 0
  const matches = Object.entries(PD_POWER_PROFILES).filter(([, profile]) => {
    const expectedVolts = VOLTAGES[protocol].filter(v => profile[v] != null)
    if (selected.length !== expectedVolts.length || expectedVolts.some(v => !selected.some(row => Number(row.v ?? row.voltage) === v))) return false
    return selected.every(row => {
      const full = profile[Number(row.v ?? row.voltage)]
      if (owns(row, 'low') || owns(row, 'high')) return matchesNumber(row.low, full * .1) && matchesNumber(row.high, full * .9)
      if (!matchesNumber(row.fullLoad ?? row.full ?? row.rated, full)) return false
      if (!Array.isArray(row.currents)) return true
      return pcts.every((pct, index) => !pct.checked || matchesNumber(row.currents[index], full * Number(pct.val)))
    })
  }).map(([power]) => Number(power))
  // Several EPR presets have the same QC 2.0 rows; retain a valid saved label.
  return matches.includes(Number(preferred)) ? Number(preferred) : matches[0] ?? 0
}

/** New peers send both drafts. Legacy peers may send one label plus two independent tables. */
export function restoreProtocolRatedPowers({ protocol = 'pd', legacyPower, powers, tables = {}, pcts = [], current = { pd: 65, qc: 65 } } = {}) {
  const next = { pd: validProtocolRatedPower(current.pd) ? Number(current.pd) : 0, qc: validProtocolRatedPower(current.qc) ? Number(current.qc) : 0 }
  for (const key of ['pd', 'qc']) {
    if (validProtocolRatedPower(powers?.[key])) { next[key] = Number(powers[key]); continue }
    const hasLegacy = key === protocol && validProtocolRatedPower(legacyPower)
    if (hasLegacy && Number(legacyPower) === 0) { next[key] = 0; continue }
    if (Array.isArray(tables[key])) {
      next[key] = inferProtocolRatedPower(tables[key], { protocol: key, pcts, preferred: hasLegacy ? legacyPower : next[key] })
    } else if (hasLegacy) next[key] = Number(legacyPower)
  }
  return next
}
