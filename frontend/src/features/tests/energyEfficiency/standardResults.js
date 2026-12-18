import { assessmentStatus } from './model.js'

const ids = value => Array.isArray(value) ? [...new Set(value.filter(id => typeof id === 'string' && id))] : []
const list = value => Array.isArray(value) ? value : []
const issueKey = issue => JSON.stringify([issue?.point_id ?? null, issue?.reason ?? issue])
const cableConfirmation = issue => typeof issue?.reason === 'string'
  && issue.reason.startsWith('国内端口测量需确认厂家不配输出线才可采用参考线损')
const issueReasons = issues => [...new Set(issues.map(issue => issue?.reason).filter(reason => typeof reason === 'string' && reason))]
const cableReason = '本轮记录的随附输出线缆未确认，暂无法确定国内标准的线损修正方式。'

/** Verdicts belong to the acquired run; editing the next form cannot relabel them. */
export function energyStandardResults(assessment, selectedIds, catalogue, records) {
  const rows = list(records), meta = rows[0]?.energy_efficiency_meta
  const children = list(assessment?.assessments)
  // A child standard's input-condition error must not invalidate a different
  // child's complete verdict. Only genuinely unassigned errors affect all.
  const assignedErrors = new Set(children.flatMap(child => list(child?.invalid_records)).map(issueKey))
  const unassignedErrors = children.length ? list(assessment?.invalid_records).filter(issue => !assignedErrors.has(issueKey(issue))) : []
  const frozenIds = ids(meta?.standard_ids)
  const assessedIds = ids(assessment?.standard_ids || assessment?.metadata?.standard_ids)
  const singleId = assessment?.standard?.id && assessment.standard.id !== 'multiple' ? [assessment.standard.id] : []
  const chosen = rows.length ? (frozenIds.length ? frozenIds : assessedIds.length ? assessedIds : singleId.length ? singleId : ids(selectedIds)) : ids(selectedIds)
  const names = [...list(meta?.standards), meta?.standard, ...list(assessment?.standards), assessment?.standard,
    ...children.map(child => child?.standard), ...list(catalogue)].filter(Boolean)
  return chosen.map(id => {
    const matches = children.filter(child => child?.standard?.id === id)
    const result = children.length ? (matches.length === 1 ? matches[0] : null)
      : assessment?.standard?.id === id ? assessment : null
    let status = rows.length && result ? assessmentStatus(result) : 'incomplete'
    if (status === 'pass' && unassignedErrors.length) status = 'incomplete'
    const recordedName = names.find(item => item.id === id)?.name || id
    const name = id === 'eu_2025_2052' ? recordedName.replace(/（未来要求）$/, '') : recordedName
    const invalid = list(result?.invalid_records), missing = list(result?.missing_points)
    const groups = list(result?.groups).filter(group => group && typeof group === 'object').map(group => ({
      ...group, label: typeof group.label === 'string' && group.label.startsWith(recordedName + ' · ')
        ? group.label.slice(recordedName.length + 3) : group.label,
      checks: list(group.checks).filter(check => check && typeof check === 'object').map(check => {
        if (check.status !== 'incomplete') return { ...check }
        const issues = [...invalid, ...missing].filter(issue => typeof issue?.point_id === 'string'
          && (issue.point_id === check.point_id || issue.point_id.startsWith(group.id + ':')))
        if (!issues.length) return { ...check }
        const confirmation = issues.every(cableConfirmation)
        return { ...check, displayLabel: confirmation ? '待确认' : '待补测',
          reason: confirmation ? cableReason : issueReasons(issues).join('；') || check.reason }
      }),
    }))
    const incompleteChecks = groups.flatMap(group => group.checks).filter(check => check.status === 'incomplete')
    const confirmationOnly = !missing.length && !unassignedErrors.length && incompleteChecks.length > 0
      && incompleteChecks.every(check => check.displayLabel === '待确认')
    const blockers = [...invalid, ...missing]
    const reason = result?.reason || (!result ? assessment?.reason : '')
      || (invalid.some(cableConfirmation) ? cableReason : issueReasons([...blockers, ...unassignedErrors]).join('；'))
    return { id, name, status, groups, reason: reason || '',
      label: status === 'incomplete' && !rows.length ? '待测试'
        : status === 'incomplete' && confirmationOnly ? '待确认' : energyVerdictLabel(status) }
  })
}

export function energyVerdictLabel(status) {
  const labels = { pass: '通过', fail: '不通过', incomplete: '待补测', not_applicable: '不适用', reported: '已记录' }
  return Object.prototype.hasOwnProperty.call(labels, status) ? labels[status] : '待补测'
}
