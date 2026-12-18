import { efficiencyChartPoint, efficiencyNumber } from '../efficiencyPresentation.js'
import { efficiencyMeasurementTooltip } from './sampling.js'
import { efficiencyOutcomeTooltip } from './outcome.js'
import { efficiencyNoLoadView } from '../../../utils/efficiencyNoLoad.js'

export function buildLabel(ac_v, ac_f, pd_v) {
  if (!ac_v) return ''
  let label = ac_v + 'V ' + (ac_f || 50) + 'Hz'
  if (pd_v != null) label += ' @ ' + pd_v + 'V'
  return label
}

export function buildChartKey(ac_v, ac_f, pd_v) {
  const label = buildLabel(ac_v, ac_f)
  if (!label) return ''
  if (pd_v != null) return pd_v + '|' + label
  return label
}

export function buildRowTip(r) {
  const parts = []
  if (r.timestamp) parts.push(r.timestamp)
  if (r.ac_v != null) parts.push(r.ac_v + 'V ' + (r.ac_f || '') + 'Hz')
  const noLoad = efficiencyNoLoadView(r)
  if (noLoad) {
    parts.push(noLoad.label, noLoad.protocolOutputOpen ? '目标5V / 0A，仅测输入功耗' : noLoad.adapter ? '目标0A，仅测输入功耗' : '目标0V / 0A', '效率不适用')
    if (noLoad.voltage != null) parts.push('KM003C实测' + noLoad.voltage.toFixed(3) + 'V')
    if (noLoad.pin != null) parts.push('输入功耗' + noLoad.pin.toFixed(4) + 'W')
  } else {
    const current = efficiencyNumber(r.cur), efficiency = efficiencyNumber(r.eff)
    if (current != null) parts.push(current.toFixed(2) + 'A')
    if (efficiency != null) parts.push('η=' + efficiency.toFixed(2) + '%')
  }
  const measurement = efficiencyMeasurementTooltip(r)
  if (measurement) parts.push(measurement)
  const outcome = efficiencyOutcomeTooltip(r)
  if (outcome) parts.push(outcome)
  return parts.length ? parts.join(' | ') : ''
}

/** Cache mutation is limited to the passed dataset collection, matching record replay/retry semantics. */
export function appendEfficiencyPoint(chartDatasets, d) {
    const point = efficiencyChartPoint(d)
    if (!point) return false
    const key = buildChartKey(d.ac_v, d.ac_f, d.pd_v)
    if (!key) return false
    if (!chartDatasets[key]) chartDatasets[key] = { cur: [], eff: [] }
    const ds = chartDatasets[key]
    const idx = ds.cur.indexOf(point.x)
    if (idx >= 0) ds.eff[idx] = point.y
    else {
      ds.cur.push(point.x)
      ds.eff.push(point.y)
      if (ds.cur.length > 5000) { ds.cur.shift(); ds.eff.shift() }
    }

  return true
}

/** Presentation data is sorted/filterable without changing the source cache. */
export function buildEfficiencyDatasets(chartDatasets, pdVoltFilter, colors) {
    const datasets = []
    const sorted = Object.entries(chartDatasets).sort((a, b) => {
      const ma = a[0].split('|').pop().match(/\d+(\.\d+)?/)
      const mb = b[0].split('|').pop().match(/\d+(\.\d+)?/)
      return (ma ? parseFloat(ma[0]) : 0) - (mb ? parseFloat(mb[0]) : 0)
    })
    let ci = 0
    for (const [key, ds] of sorted) {
      const parts = key.split('|')
      if (pdVoltFilter && (parts.length !== 2 || parts[0] !== String(pdVoltFilter))) continue
      const label = parts.length === 2 ? parts[1] + ' @ ' + parts[0] + 'V' : parts[0]
      const pairs = ds.cur.map((c, i) => ({ cur: c, eff: ds.eff[i] })).sort((a, b) => a.cur - b.cur)
      datasets.push({
        label,
        data: pairs.map(p => ({ x: p.cur, y: p.eff })),
        borderColor: colors[ci % colors.length],
        backgroundColor: 'transparent',
        tension: 0,
        pointRadius: 2,
        pointHoverRadius: 4,
        borderWidth: 2
      })
      ci++
    }

  return datasets
}
