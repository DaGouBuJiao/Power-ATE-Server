export function traceValues(step) {
  return {
    ac: step.ac_measured_v ?? step.actual_ac_v,
    output: step.vout ?? step.vout_v,
    wait: step.wait_s ?? step.hold_s,
  }
}

export function brownVoltage(value) {
  return Number.isFinite(value) ? value.toFixed(1) : '—'
}

export function protectionResult(row) {
  if (row.measurement_status === 'cancelled' || row.quality_reason === '测试已取消') return '已取消'
  if (row.valid === false || ['failed', 'invalid'].includes(row.measurement_status)) return '测量失败'
  if (row.passed === true) return '通过'
  if (row.passed === false) return '未通过'
  return '待判定'
}

export function protectionFailureReason(row) {
  if (!['测量失败', '未通过'].includes(protectionResult(row))) return ''
  for (const value of [row.error_reason, row.quality_reason, row.error]) {
    if (typeof value === 'string' && value.trim()) return value
    if (Array.isArray(value) && value.some(item => typeof item === 'string' && item.trim())) {
      return value.filter(item => typeof item === 'string' && item.trim()).join('；')
    }
  }
  const failedChecks = [['brown_in_pass', 'Brown-in'], ['brown_out_pass', 'Brown-out']]
    .filter(([key]) => row[key] === false).map(([, name]) => name)
  return failedChecks.length ? failedChecks.join('、') + '未满足限值' : ''
}
