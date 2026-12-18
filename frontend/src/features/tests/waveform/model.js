import { efficiencyNumber } from '../efficiencyPresentation.js'

/** One shared finite decimal contract across measurement pages. */
export const measurementNumber = efficiencyNumber

export function formatMeasurement(value, places = 2, suffix = '') {
  const number = measurementNumber(value)
  return number === null ? '--' : number.toFixed(places) + suffix
}

export function measurementReasons(record = {}) {
  const quality = record.quality && typeof record.quality === 'object' ? record.quality : {}
  const source = [record.error, record.failure_reason, record.reason, record.quality_reason,
    quality.reason, quality.message, quality.error, ...(Array.isArray(quality.reasons) ? quality.reasons : []),
    record.dropout_reason, ...(Array.isArray(record.errors) ? record.errors : []),
    ...(Array.isArray(record.attempt_errors) ? record.attempt_errors : []), ...(Array.isArray(record.failure_details) ? record.failure_details : [])]
  return [...new Set(source.flatMap(value => {
    if (typeof value === 'string' && value.trim()) return [value.trim()]
    if (value && typeof value === 'object') {
      const message = value.detail || value.message || value.reason || value.error
      return typeof message === 'string' && message.trim() ? [message.trim()] : []
    }
    return []
  }))]
}

export function measurementQuality(record = {}) {
  const quality = record.quality && typeof record.quality === 'object' ? record.quality : {}
  const state = String(quality.status || record.quality_status || (typeof record.quality === 'string' ? record.quality : '')).toLowerCase()
  if (record.valid === false || quality.valid === false || (typeof record.failure_reason === 'string' && record.failure_reason.trim()) || ['failed', 'invalid', 'error', 'rejected'].includes(state)) return { level: 'failed', label: '异常' }
  if (['warning', 'unstable', 'timeout', 'degraded'].includes(state) || quality.stable === false || record.stable === false) return { level: 'warning', label: '待复核' }
  if (record.valid === true || quality.valid === true || ['ok', 'good', 'valid', 'passed', 'stable', 'accepted'].includes(state)) return { level: 'ok', label: '有效' }
  if (measurementReasons(record).length) return { level: 'warning', label: '待复核' }
  return { level: 'unknown', label: '未标记' }
}

export function measurementDetails(record = {}) {
  const quality = record.quality && typeof record.quality === 'object' ? record.quality : {}
  const scalar = value => typeof value === 'boolean' ? (value ? '是' : '否') : value == null ? '--' : typeof value === 'object' ? JSON.stringify(value) : String(value)
  const fields = [
    ['阶段', record.scan_phase ?? record.phase ?? record.stage],
    ['稳态', record.stable ?? quality.stable], ['尝试次数', record.attempts ?? record.attempt ?? quality.attempts],
    ['有效样本', record.sample_count ?? quality.sample_count ?? quality.valid_samples],
    ['耗时(s)', record.measurement_duration_s ?? record.duration ?? record.elapsed_sec ?? quality.duration],
    ['采样方式', record.measurement_method ?? quality.method], ['停止原因', record.stop_reason ?? quality.stop_reason],
    ['低温保持(s)', record.cool_hold_elapsed ?? record.cooling?.hold_elapsed],
  ].filter(([, value]) => value !== undefined)
  return fields.map(([label, value]) => ({ label, value: scalar(value) }))
}

export function waveformSummary(records) {
  const summary = { total: records.length, confirmed: 0, failed: 0, warning: 0, duration: 0 }
  for (const row of records) {
    if (row.confirmed === true) summary.confirmed++
    const level = measurementQuality(row).level
    if (level === 'failed') summary.failed++
    if (level === 'warning') summary.warning++
    const duration = measurementNumber(row.duration)
    if (duration !== null && duration >= 0) summary.duration += duration
  }
  return summary
}

export function csvCell(value) {
  let source = value == null ? '' : String(value)
  // Exported text must not become an executable spreadsheet formula.
  if (/^[=+@]/.test(source) || /^-\D/.test(source)) source = "'" + source
  return /[",\r\n]/.test(source) ? '"' + source.replace(/"/g, '""') + '"' : source
}

export function waveformCsv(records, columns) {
  const header = [...columns.map(column => column.label), '质量', '失败 / 复核原因', '尝试次数', '稳态', '完整测量元数据']
  return '\ufeff' + [header.map(csvCell).join(','), ...records.map(row => [...columns.map(column => {
    if (column.type === 'badge') return row[column.key] === true ? column.trueText : row[column.key] === false ? column.falseText : '--'
    return column.format ? column.format(row) : row[column.key]
  }), measurementQuality(row).label, measurementReasons(row).join('；'), row.attempts ?? row.attempt ?? row.quality?.attempts,
  typeof (row.stable ?? row.quality?.stable) === 'boolean' ? ((row.stable ?? row.quality?.stable) ? '是' : '否') : '--', JSON.stringify(row)].map(csvCell).join(','))].join('\r\n')
}
