const testType = 'energy_efficiency'

function validId(value) {
  return typeof value === 'string' && value.length > 0 && value.length <= 128 && value.trim() === value
}

function ownsRecord(record, taskId, sourceId) {
  const runIds = [record?.task_id, record?.run_id, record?.energy_efficiency_meta?.run_id]
    .filter(id => id != null)
  if (!runIds.length) return false
  if (runIds.every(id => id === taskId)) return true
  if (!sourceId || !runIds.every(id => id === sourceId)) return false

  // Continued measurements retain the original run ID in the saved records.
  if (record.continuation != null) {
    return record.continuation.task_id === taskId && record.continuation.source_run_id === sourceId
  }
  return record.measurement_kind !== 'no_load'
}

/** Recover the completed point count when live progress events were missed. */
export function energyProgressSnapshot(response, taskId) {
  if (!validId(taskId) || response?.ok !== true || response.test_type !== testType || !Array.isArray(response.records)) {
    return null
  }
  const params = response.params
  const total = params?.total
  if (!Number.isSafeInteger(total) || total < 1) return null

  const sourceId = params.energy_no_load_only === true ? params.energy_continuation?.source_run_id : null
  if (params.energy_no_load_only === true && (!validId(sourceId) || sourceId === taskId)) return null

  const numbers = new Set()
  const numberedIds = new Set()
  const unnumberedIds = new Set()
  for (const record of response.records) {
    if (!ownsRecord(record, taskId, sourceId)) continue
    const number = record.planned_n ?? record.n
    if (number != null) {
      if (!Number.isSafeInteger(number) || number < 1 || number > total) continue
      numbers.add(number)
      if (validId(record.point_id)) numberedIds.add(record.point_id)
    } else if (validId(record.point_id)) {
      unnumberedIds.add(record.point_id)
    }
  }
  for (const id of numberedIds) unnumberedIds.delete(id)
  return { current: Math.min(numbers.size + unnumberedIds.size, total), total }
}
