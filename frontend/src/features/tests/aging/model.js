
import { measurementNumber, formatMeasurement } from '../waveform/model.js'

export const _num = measurementNumber
export function formatDurationHours(value) {
  const hours = _num(value)
  return hours === null ? '' : Number(hours.toFixed(4))
}
export function segKeyOf(record = {}) {
  const point = _num(record.point)
  const identity = point !== null && Number.isInteger(point) && point > 0 ? point : 1
  return (record.stage === 'cool' ? 'c' : 'p') + identity
}
export function fmtDuration(value) {
  const secs = _num(value)
  if (secs === null || secs < 0) return '--'
  const total = Math.floor(secs)
  return [Math.floor(total / 3600), Math.floor(total % 3600 / 60), total % 60].map(number => String(number).padStart(2, '0')).join(':')
}
export const fmtElapsed = fmtDuration
export const fmtTemp = value => formatMeasurement(value, 1, '°C')
export const fmtVolt = value => formatMeasurement(value, 2, 'V')
export const fmtAmp = value => formatMeasurement(value, 3, 'A')

/** A display projection never writes normalised values back into source records. */
export function agingProjection(records, channels = 8) {
  const seriesData = Array.from({ length: channels }, () => [])
  const viSeries = { v: [], i: [] }
  for (const row of records) {
    const x = _num(row.elapsed)
    if (x === null || x < 0) continue
    const seg = segKeyOf(row)
    for (let i = 0; i < channels; i++) seriesData[i].push({ x, y: _num(Array.isArray(row.temps) ? row.temps[i] : null), seg })
    viSeries.v.push({ x, y: _num(row.vout), seg })
    viSeries.i.push({ x, y: _num(row.iout), seg })
  }
  const last = records.at(-1)
  return { seriesData, viSeries, latestTemps: Array.from({ length: channels }, (_, i) => _num(Array.isArray(last?.temps) ? last.temps[i] : null)), latestV: _num(last?.vout), latestI: _num(last?.iout) }
}

/** Keep endpoints, finite peaks/troughs and an explicit gap per bucket within the render budget. */
export function downsample(points, maxPoints = 2000) {
  if (!Array.isArray(points)) return []
  const requested = _num(maxPoints)
  const limit = requested === null || requested < 2 ? 2000 : Math.min(20000, Math.floor(requested))
  if (points.length <= limit) return points
  if (limit < 5) return [points[0], points.at(-1)]
  const buckets = Math.max(1, Math.floor((limit - 3) / 4))
  const selected = new Set([0, points.length - 1])
  for (let bucket = 0; bucket < buckets; bucket++) {
    const start = 1 + Math.floor((points.length - 2) * bucket / buckets)
    const end = 1 + Math.floor((points.length - 2) * (bucket + 1) / buckets)
    let low = -1, high = -1
    for (let index = start; index < end; index++) {
      const y = _num(points[index].y)
      if (y === null) continue
      if (low < 0 || y < _num(points[low].y)) low = index
      if (high < 0 || y > _num(points[high].y)) high = index
    }
    for (const index of [low, high]) if (index >= 0) selected.add(index)
  }
  const finiteIndexes = [...selected].sort((a, b) => a - b)
  for (let position = 1; position < finiteIndexes.length; position++) {
    for (let index = finiteIndexes[position - 1] + 1; index < finiteIndexes[position]; index++) {
      if (_num(points[index].y) === null) { selected.add(index); break }
    }
  }
  // With a tiny budget and several gaps, keep the gaps before interior extrema.
  for (const index of finiteIndexes.slice(1, -1)) if (selected.size > limit) selected.delete(index)
  return [...selected].sort((a, b) => a - b).map(index => points[index])
}

/** Segment boundaries and missing sensors stay separate in temperature and V/I charts. */
export function agingChartSegments(points, filter = 'all') {
  const groups = new Map()
  for (const point of points) {
    if (filter !== 'all' && point.seg !== filter) continue
    if (!groups.has(point.seg)) groups.set(point.seg, [])
    groups.get(point.seg).push(point)
  }
  return [...groups].map(([seg, values]) => {
    const offset = filter === 'all' ? 0 : values[0]?.x || 0
    return { seg, points: values.map(point => ({ x: point.x - offset, y: point.y })) }
  })
}

/** Bounded current generation avoids an infinite loop or unbounded browser allocation. */
export function agingSweep(start, end, step, maxPoints = 1000) {
  const first = _num(start), last = _num(end), increment = _num(step)
  if (first === null || last === null || increment === null || first < 0 || last <= first || increment <= 0) return { error: '扫描起点须≥0，终点须大于起点，步进须>0' }
  const count = Math.floor((last - first) / increment + 1e-9) + 1
  if (!Number.isSafeInteger(count) || count > maxPoints) return { error: `扫描最多 ${maxPoints} 个电流点，请增大步进` }
  return { currents: Array.from({ length: count }, (_, index) => Math.round((first + index * increment) * 1e9) / 1e9) }
}
