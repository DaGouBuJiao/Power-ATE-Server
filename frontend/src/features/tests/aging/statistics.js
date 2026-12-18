import { segKeyOf, _num } from './model.js'
import { measurementQuality } from '../waveform/model.js'

export function agingSegOptions(records) {
  const seen = []
  const map = new Map()
  for (const r of records) {
    const k = segKeyOf(r)
    if (map.has(k)) continue
    map.set(k, r)
    seen.push(k)
  }
  // 按 point 数值排序, 测试段在前冷却段在后
  seen.sort((a, b) => {
    const pa = parseInt(a.slice(1)), pb = parseInt(b.slice(1))
    if (pa !== pb) return pa - pb
    return (a[0] === 'p' ? 0 : 1) - (b[0] === 'p' ? 0 : 1)
  })
  return seen.map(k => {
    const r = map.get(k)
    const p = Number(k.slice(1))
    let label
    if (k[0] === 'c') {
      label = '冷却' + p
    } else if (_num(r.ac_v) !== null) {
      label = '点' + p + ' (' + _num(r.ac_v) + 'V)'
    } else {
      label = '点' + p
    }
    return { key: k, label }
  })
}

export function agingSummary(records, activeChannels) {
  const channels = activeChannels.map(index => ({ index, count: 0, min: null, max: null, missing: 0 }))
  const summary = { total: 0, failed: 0, warning: 0, missedSamples: 0, coverage: null, channels }
  for (const record of records) appendAgingSummary(summary, record)
  return summary
}

/** A live point updates O(channels) counters; full snapshots/retries rebuild once. */
export function appendAgingSummary(summary, record) {
  summary.total++
  const level = measurementQuality(record).level
  if (level === 'failed') summary.failed++
  if (level === 'warning') summary.warning++
  const missed = _num(record.missed_samples)
  if (missed !== null && missed >= 0) summary.missedSamples = Math.max(summary.missedSamples, missed)
  for (const channel of summary.channels) {
    const temperature = _num(Array.isArray(record.temps) ? record.temps[channel.index] : null)
    if (temperature === null) { channel.missing++; continue }
    channel.count++
    channel.min = channel.min === null ? temperature : Math.min(channel.min, temperature)
    channel.max = channel.max === null ? temperature : Math.max(channel.max, temperature)
  }
  const expected = summary.total * summary.channels.length
  const count = summary.channels.reduce((sum, channel) => sum + channel.count, 0)
  summary.coverage = expected ? count / expected * 100 : null
  return summary
}

