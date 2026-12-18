/** UI defaults; measurement decisions and deadlines belong to the backend. */
export const EFFICIENCY_SAMPLING_DEFAULTS = Object.freeze({
  useInteg: true,
  integWait: 30,
  pmInteg: false,
  pmIntegS: 10,
})

/** Historical records have no quality metadata: do not infer a method or precision. */
export function efficiencyMeasurementTooltip(record) {
  const method = record.measurement_method === 'steady' ? '稳态采样'
    : record.measurement_method === 'integration' ? '积分采样' : ''
  if (!method) return ''
  const details = ['采集方式：' + method]
  if (typeof record.integration_s === 'number' && Number.isFinite(record.integration_s) && record.integration_s >= 0) {
    details.push('累计积分：' + record.integration_s + 's')
  }
  if (Number.isInteger(record.integration_windows) && record.integration_windows > 0) details.push('积分窗口数：' + record.integration_windows)
  if (Number.isInteger(record.samples) && record.samples >= 0) details.push('采样数：' + record.samples)
  if (typeof record.converged === 'boolean') details.push('收敛：' + (record.converged ? '是' : '否'))
  if (typeof record.quality_reason === 'string' && record.quality_reason.trim()) details.push('说明：' + record.quality_reason.trim())
  return details.join(' | ')
}
