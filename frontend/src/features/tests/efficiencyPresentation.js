import { isEfficiencyNoLoad } from '../../utils/efficiencyNoLoad.js'

export function efficiencyNumber(value) {
  if (typeof value === 'string') {
    value = value.trim()
    if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) return null
    value = Number(value)
  }
  if (typeof value !== 'number' || !Number.isFinite(value)) return null
  return value === 0 ? 0 : value
}

/** Numeric exclusion only; never classify old records as verified no-load. */
export function isEfficiencyZeroSetpoint(record) {
  if (!record || typeof record !== 'object') return false
  const keys = ['cur', 'I_set', 'i_set'].filter(key => Object.prototype.hasOwnProperty.call(record, key))
  return keys.length > 0 && keys.every(key => efficiencyNumber(record[key]) === 0)
}

/** The same finite 0..100 contract used by the backend summary. */
export function validEfficiencyValue(value) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100
}

/** Explicit failed measurements are excluded; quality warnings retain their value. */
export function efficiencyRecordValue(record) {
  if (!record || typeof record !== 'object' || record.valid === false || record.measurement_status === 'failed' || isEfficiencyNoLoad(record) || isEfficiencyZeroSetpoint(record)) return null
  const value = efficiencyNumber(record.eff)
  return validEfficiencyValue(value) ? value : null
}

export function formatEfficiencyNumber(value, places) {
  const number = efficiencyNumber(value)
  return number == null ? '--' : number.toFixed(places)
}

/** A measured current is not a substitute for the missing current setpoint. */
export function efficiencyChartPoint(record) {
  const current = efficiencyNumber(record?.cur), efficiency = efficiencyRecordValue(record)
  return current == null || current < 0 || efficiency == null ? null : { x: current, y: efficiency }
}

