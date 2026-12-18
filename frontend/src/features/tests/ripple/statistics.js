
import { measurementNumber } from './workflow.js'
export function rippleStats(records) {
  const vpps = records.filter(r => r.valid !== false && r.measurement_status !== 'failed').map(r => measurementNumber(r.vpp)).filter(value => value != null && value >= 0)
  if (!vpps.length) return { cnt: 0, min: 0, max: 0, sum: 0 }
  return {
    cnt: vpps.length,
    min: Math.min(...vpps),
    max: Math.max(...vpps),
    sum: vpps.reduce((a, b) => a + b, 0)
  }
}

