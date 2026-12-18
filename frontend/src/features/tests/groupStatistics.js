import { isEfficiencyNoLoad } from '../../utils/efficiencyNoLoad.js'

const recordKey = rows => JSON.stringify(rows.map(row => [row.n, row.eff, row.ac_v, row.ac_f, row.pd_v,
  row.valid, row.measurement_status, row.protocol, row.fast_charge_protocol, isEfficiencyNoLoad(row)]))

/** Summary responses belong to the exact task and record snapshot that requested them. */
export function createGroupStatistics({ get, readRecords, readTaskId, writeGroups }) {
  let generation = 0
  async function load() {
    const current = ++generation, rows = readRecords(), taskId = readTaskId(), key = recordKey(rows)
    writeGroups([])
    if (!rows.length) return true
    try {
      const summary = await get('/api/test/summary')
      if (current !== generation || taskId !== readTaskId() || key !== recordKey(readRecords())) return false
      if (!summary?.ok || !summary.groups) return true
      const groups = Object.entries(summary.groups).map(([label, group]) => ({
        label, count: group.count, effMin: group.eff_min, effMax: group.eff_max, effAvg: group.eff_avg,
      })).sort((a, b) => {
        const first = a.label.match(/\d+(\.\d+)?/), second = b.label.match(/\d+(\.\d+)?/)
        return (first ? Number(first[0]) : 0) - (second ? Number(second[0]) : 0)
      })
      writeGroups(groups)
      return true
    } catch { return false }
  }
  return { load }
}
