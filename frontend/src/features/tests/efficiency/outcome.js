const text = value => typeof value === 'string' ? value.trim().slice(0, 300) : ''

/** Only explicit outcome text is shown; missing historical metadata is never inferred. */
export function efficiencyOutcomeTooltip(record) {
  const details = []
  const reason = text(record.error_reason)
  if (reason) details.push('失败原因：' + reason)
  if (Number.isInteger(record.attempts) && record.attempts > 0) details.push('尝试次数：' + record.attempts)
  const history = Array.isArray(record.attempt_errors) ? record.attempt_errors.slice(-3).flatMap(entry => {
    if (!entry || !Number.isInteger(entry.attempt) || entry.attempt <= 0 || !Array.isArray(entry.errors)) return []
    const errors = entry.errors.map(text).filter(Boolean).slice(0, 3)
    if (!errors.length) return []
    const phase = text(entry.phase)
    return ['尝试' + entry.attempt + (phase ? '[' + phase + ']' : '') + '：' + errors.join('；')]
  }) : []
  if (history.length) {
    const recovered = record.retry === true && record.measurement_status !== 'failed' && record.error_reason === ''
    details.push((recovered ? '重试已恢复，历史原因：' : '尝试历史：') + history.join('；'))
  }
  return details.join(' | ')
}
