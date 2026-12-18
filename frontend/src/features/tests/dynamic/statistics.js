
import { measurementNumber } from '../ripple/workflow.js'
export function dynamicStats(records) {
  // 排除后端标记 valid===false 的无效行 (读数缺失/超范围/粗测失败);
  // 字段缺失 (历史记录) 视为有效, 向后兼容
  const valid = records.filter(r => r.valid !== false && r.measurement_status !== 'failed').map(r => ({ vmax: measurementNumber(r.vmax), vmin: measurementNumber(r.vmin), vpp: measurementNumber(r.vpp) }))
    .filter(r => r.vmax != null && r.vmin != null && r.vpp != null && r.vpp >= 0 && r.vmax >= r.vmin)
  if (!valid.length) return { cnt: 0, vmax: 0, vmin: 0, avgVpp: 0 }
  const vmaxs = valid.map(r => r.vmax)
  const vmins = valid.map(r => r.vmin)
  const vpps = valid.map(r => r.vpp)
  return {
    cnt: valid.length,
    vmax: Math.max(...vmaxs),
    vmin: Math.min(...vmins),
    avgVpp: vpps.reduce((a, b) => a + b, 0) / vpps.length
  }
}

export function dynamicDurations(records) {
  const values = records.map(record => measurementNumber(record.duration)).filter(value => value != null && value >= 0)
  return { average: values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null,
    last: records.length ? measurementNumber(records[records.length - 1].duration) : null }
}

