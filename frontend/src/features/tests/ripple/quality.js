import { finiteText, measurementNumber } from './workflow.js'
const text = value => typeof value === 'string' ? value.trim().slice(0, 2000) : ''
/** Render only metadata supplied by the acquisition. Missing legacy quality is explicit. */
export function measurementQuality(record) {
  const reasons = [record.failure_reason, record.quality_reason, record.error_reason].map(text).filter(Boolean)
  const fields = []
  if (record.clipped === true) fields.push('波形削顶')
  if (typeof record.steady === 'boolean') fields.push(record.steady ? '稳态通过' : '未达到稳态')
  const steadyReason = text(record.steady_reason)
  if (steadyReason) fields.push(steadyReason)
  const samples = measurementNumber(record.samples), attempt = measurementNumber(record.attempt)
  if (Number.isInteger(samples) && samples >= 0) fields.push(`${samples} 个有效样本`)
  if (Number.isInteger(attempt) && attempt > 0) fields.push(`第 ${attempt} 次尝试`)
  const duration = measurementNumber(record.measurement_duration_s)
  if (duration != null && duration >= 0) fields.push(`采集 ${finiteText(duration, 2)}s`)
  const peak = measurementNumber(record.window_peak_vpp), minimum = measurementNumber(record.window_min_vpp)
  if (peak != null && minimum != null && peak >= minimum && minimum >= 0) fields.push(`稳态窗口 Vpp：${finiteText(minimum * 1000, 3)}～${finiteText(peak * 1000, 3)}mV`)
  const attemptErrors = Array.isArray(record.attempt_errors) ? record.attempt_errors.map(text).filter(Boolean) : []
  const label = record.valid === true ? '有效' : record.valid === false || record.measurement_status === 'failed' ? '无效' : '历史记录未标注质量'
  return { label, failed: record.valid === false || record.measurement_status === 'failed',
    reason: [...new Set(reasons)].join('；'), details: [...fields, ...attemptErrors.map(reason => '尝试历史：' + reason)].join('；') }
}
export function measurementProgress(data) {
  if (!data || typeof data !== 'object') return ''
  const values = [text(data.phase), text(data.message || data.detail)]
  const attempt = measurementNumber(data.attempt), samples = measurementNumber(data.samples)
  if (Number.isInteger(attempt) && attempt > 0) values.push(`第 ${attempt} 次尝试`)
  if (Number.isInteger(samples) && samples >= 0) values.push(`已采集 ${samples} 个有效样本`)
  return values.filter(Boolean).join(' · ')
}
