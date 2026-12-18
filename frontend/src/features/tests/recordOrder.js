import { efficiencyNoLoadDisplayRecord } from '../../utils/efficiencyNoLoad.js'

/** A display projection: original rows, numbers and acquisition order stay intact. */
export function recordOrderNumber(value) {
  if (typeof value === 'string') {
    value = value.trim()
    if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) return null
    value = Number(value)
  }
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

const currentFields = {
  efficiency: ['cur'], ripple: ['cur'], dynamic: ['cur_low'], ocp: ['start_current'],
  short: ['pre_current', 'load_current'],
  'vds-primary': ['load_current'], 'vds-secondary': ['load_current'], zvs: ['load_current'], cs: ['load_current'],
}
const settingNumber = value => {
  const number = recordOrderNumber(value)
  return number !== null && number >= 0 ? number : null
}
const firstSetting = (record, fields) => {
  for (const field of fields) {
    const value = settingNumber(record?.[field])
    if (value !== null) return value
  }
  return null
}

function energySettings(record) {
  const ac = settingNumber(record?.ac_v)
  if (record?.measurement_kind === 'no_load' || record?.load_percent === 0) return [ac, 1, null, null]
  return [ac, 0,
    settingNumber(record?.plan_point?.voltage) ?? firstSetting(record, ['pd_v', 'voltage', 'rated_voltage']),
    settingNumber(record?.plan_point?.current) ?? settingNumber(record?.cur)]
}

/** Compare only declared setpoints; measured vout/iout never replace missing settings. */
export function compareRecordSettings(left, right, kind = 'efficiency') {
  kind = kind.replace(/_/g, '-')
  if (kind === 'efficiency') { left = efficiencyNoLoadDisplayRecord(left); right = efficiencyNoLoadDisplayRecord(right) }
  const fields = currentFields[kind]
  if (!fields && kind !== 'energy-efficiency' && kind !== 'short-power') return 0
  const keys = record => {
    if (kind === 'energy-efficiency') return energySettings(record)
    if (kind === 'short-power') return [settingNumber(record?.ac_v)]
    return [settingNumber(record?.ac_v), settingNumber(record?.pd_v), firstSetting(record, fields)]
  }
  const leftKeys = keys(left), rightKeys = keys(right)
  if (kind === 'dynamic') {
    leftKeys.push(settingNumber(left?.cur_high))
    rightKeys.push(settingNumber(right?.cur_high))
  }
  for (let index = 0; index < leftKeys.length; index++) {
    const a = leftKeys[index], b = rightKeys[index]
    if (a === b) continue
    if (a === null) return 1
    if (b === null) return -1
    return a < b ? -1 : 1
  }
  return 0
}

function compareColumn(left, right, key, direction) {
  const a = recordOrderNumber(left?.[key]), b = recordOrderNumber(right?.[key])
  if (a === b) return 0
  if (a === null) return 1
  if (b === null) return -1
  return (a < b ? -1 : 1) * direction
}

/** Assign the full-list ordinal before a caller filters or paginates these rows. */
export function orderedRecordRows(records, { kind = 'efficiency', sortKey = null, sortDir = 1 } = {}) {
  const rows = records.map((record, sourceIndex) => ({ record, sourceIndex }))
  const display = record => kind === 'efficiency' ? efficiencyNoLoadDisplayRecord(record) : record
  rows.sort((a, b) => (sortKey ? compareColumn(display(a.record), display(b.record), sortKey, sortDir) : 0) ||
    compareRecordSettings(a.record, b.record, kind) || a.sourceIndex - b.sourceIndex)
  return rows.map((row, index) => ({ ...row, ordinal: index + 1 }))
}
