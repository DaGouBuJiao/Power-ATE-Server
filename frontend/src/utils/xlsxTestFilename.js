// Naive legacy full timestamps were produced in Beijing local time.
function fullTimestamp(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(value.trim())) return NaN
  const stamp = value.trim().replace(' ', 'T')
  return Date.parse(/[zZ]$|[+-]\d{2}:?\d{2}$/.test(stamp) ? stamp : `${stamp}+08:00`)
}

export function xlsxTestFilename(title, records, backupTime) {
  let latest = -Infinity
  for (const row of records) {
    const epoch = typeof row.timestamp_epoch === 'number' ? row.timestamp_epoch * 1000 : NaN
    const ts = fullTimestamp(row.ts)
    const value = Number.isFinite(new Date(epoch).getTime()) ? epoch
      : Number.isFinite(ts) ? ts : fullTimestamp(row.timestamp)
    if (Number.isFinite(value)) latest = Math.max(latest, value)
  }
  const backup = fullTimestamp(backupTime)
  const instant = Number.isFinite(latest) ? latest : Number.isFinite(backup) ? backup : Date.now()
  const date = new Date(instant + 8 * 60 * 60 * 1000)
  const stamp = [date.getUTCFullYear(), date.getUTCMonth() + 1, date.getUTCDate(), date.getUTCHours(), date.getUTCMinutes()]
    .map((part, index) => String(part).padStart(index === 0 ? 4 : 2, '0')).join('')
  return `${title}_${stamp}.xlsx`
}
