import { buildLabel } from './model.js'
import { efficiencyRecordValue } from '../efficiencyPresentation.js'
import { isEfficiencyNoLoad } from '../../../utils/efficiencyNoLoad.js'

export function efficiencyStats(records) {
  const effs = records.map(efficiencyRecordValue).filter(value => value != null)
  if (!effs.length) return { cnt: 0, min: 0, max: 0, sum: 0 }
  return {
    cnt: effs.length,
    min: Math.min(...effs),
    max: Math.max(...effs),
    sum: effs.reduce((a, b) => a + b, 0)
  }
}

export function efficiencyOutlierBounds(records) {
  const effs = records.map(efficiencyRecordValue).filter(value => value != null)
  if (effs.length < 3) return null
  const avg = effs.reduce((a, b) => a + b, 0) / effs.length
  const variance = effs.reduce((a, b) => a + (b - avg) ** 2, 0) / effs.length
  const std = Math.sqrt(variance)
  return { lo: avg - 2 * std, hi: avg + 2 * std }
}

export function efficiencyVfFilterOptions(records) {
  const set = new Set()
  records.forEach(r => { const l = buildLabel(r.ac_v, r.ac_f); if (l) set.add(l) })
  return [...set].sort((a, b) => {
    const ma = a.match(/\d+(\.\d+)?/), mb = b.match(/\d+(\.\d+)?/)
    return (ma ? parseFloat(ma[0]) : 0) - (mb ? parseFloat(mb[0]) : 0)
  })
}

export function efficiencyPdVoltOptions(records) {
  const set = new Set()
  records.forEach(r => { if (r.pd_v != null && !isEfficiencyNoLoad(r)) set.add(r.pd_v) })
  return [...set].sort((a, b) => a - b)
}
