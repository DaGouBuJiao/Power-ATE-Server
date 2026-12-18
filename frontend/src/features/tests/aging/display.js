/** Temperature display only: raw records and exported measurements stay untouched. */
import { measurementNumber } from '../waveform/model.js'

export const AGING_SMOOTH_STORAGE_KEY = 'aging_smooth_display'
export const AGING_SMOOTH_MODES = Object.freeze([
  { value: 'off', label: '关' },
  { value: 'std', label: '标准 · 2 min' },
  { value: 'strong', label: '强 · 10 min' },
])

export function normalizeAgingSmoothMode(value) {
  if (value === '0') return 'off'
  if (value === '1') return 'std'
  return ['off', 'std', 'strong'].includes(value) ? value : 'std'
}

export function loadAgingSmoothMode(storage) {
  try { return normalizeAgingSmoothMode(storage?.getItem(AGING_SMOOTH_STORAGE_KEY)) }
  catch { return 'std' }
}

export function saveAgingSmoothMode(storage, value) {
  const mode = normalizeAgingSmoothMode(value)
  try { storage?.setItem(AGING_SMOOTH_STORAGE_KEY, mode) } catch { /* Display still works without storage. */ }
  return mode
}

/** A centered box average with reflected edges; each pass is O(n), independent of window width. */
function centeredAverage(points, values, halfWindow) {
  const count = points.length, size = count * 3 - 2
  const times = new Float64Array(size), sums = new Float64Array(size + 1)
  const first = points[0].x, last = points[count - 1].x, baseline = values[0]
  let position = 0
  function append(time, value) {
    times[position] = time
    sums[position + 1] = sums[position] + value - baseline
    position++
  }
  for (let index = count - 1; index > 0; index--) append(2 * first - points[index].x, values[index])
  for (let index = 0; index < count; index++) append(points[index].x, values[index])
  for (let index = count - 2; index >= 0; index--) append(2 * last - points[index].x, values[index])
  const result = new Float64Array(count)
  let left = 0, right = 0
  for (let index = 0; index < count; index++) {
    const low = points[index].x - halfWindow, high = points[index].x + halfWindow
    while (left < size && times[left] < low) left++
    while (right < size && times[right] <= high) right++
    const value = baseline + (sums[right] - sums[left]) / (right - left)
    result[index] = Number.isFinite(value) ? value : values[index]
  }
  return result
}

function smoothRun(points, windowSeconds) {
  if (points.length < 5) return points
  const span = points.at(-1).x - points[0].x
  // Short live segments keep their shape; use elapsed seconds rather than assuming 1 Hz sampling.
  const halfWindow = Math.min(windowSeconds, span / 8) / 2
  if (!(halfWindow > 0)) return points
  let values = Float64Array.from(points, point => point.y)
  for (let pass = 0; pass < 3; pass++) values = centeredAverage(points, values, halfWindow)
  const taperSeconds = halfWindow * 3
  return points.map((point, index) => {
    const blend = Math.min(1, (point.x - points[0].x) / taperSeconds)
    return { ...point, y: point.y + (values[index] - point.y) * blend }
  })
}

/** Never smooth across a disconnected sensor, another test segment, or a missing time span. */
export function smoothAgingSeries(points, mode = 'std') {
  if (!Array.isArray(points)) return []
  if (normalizeAgingSmoothMode(mode) === 'off') return points
  const windowSeconds = normalizeAgingSmoothMode(mode) === 'strong' ? 600 : 120
  const intervals = []
  for (let index = 1; index < points.length && intervals.length < 256; index++) {
    const previous = points[index - 1], point = points[index]
    if (measurementNumber(previous?.y) === null || measurementNumber(point?.y) === null) continue
    const previousTime = measurementNumber(previous?.x), currentTime = measurementNumber(point?.x)
    if (previousTime === null || currentTime === null) continue
    const gap = currentTime - previousTime
    if (Number.isFinite(gap) && gap > 0) intervals.push(gap)
  }
  intervals.sort((a, b) => a - b)
  const normalGap = intervals.length ? intervals[Math.floor(intervals.length / 2)] : Infinity
  const output = []
  let run = []
  function flush() { for (const point of smoothRun(run, windowSeconds)) output.push(point); run = [] }
  for (const point of points) {
    const x = measurementNumber(point?.x), y = measurementNumber(point?.y), previous = run.at(-1)
    if (x === null || y === null) { flush(); output.push(point); continue }
    if (previous && (x <= previous.x || x - previous.x > normalGap * 3 || point.seg !== previous.seg)) flush()
    run.push({ ...point, x, y })
  }
  flush()
  return output
}

/** Minimum 10 °C span prevents tiny fluctuations from filling the entire plot. */
export function agingTemperatureRange(datasets) {
  let low = Infinity, high = -Infinity
  for (const dataset of datasets || []) for (const point of dataset.data || []) {
    const value = measurementNumber(point?.y)
    if (value === null) continue
    low = Math.min(low, value); high = Math.max(high, value)
  }
  if (!Number.isFinite(low) || !Number.isFinite(high)) return { min: undefined, max: undefined }
  if (high - low < 10) { const center = (low + high) / 2; low = center - 5; high = center + 5 }
  const padding = Math.max(1, (high - low) * .06)
  return { min: Math.floor(low - padding), max: Math.ceil(high + padding) }
}
