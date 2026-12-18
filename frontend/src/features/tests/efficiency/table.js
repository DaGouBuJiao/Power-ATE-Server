import { ref, computed, watch } from 'vue'
import { efficiencyNumber, validEfficiencyValue, efficiencyRecordValue } from '../efficiencyPresentation.js'
import { orderedRecordRows } from '../recordOrder.js'
import { efficiencyNoLoadView, efficiencyNoLoadDisplayRecord } from '../../../utils/efficiencyNoLoad.js'

const qualityText = value => typeof value === 'string' ? value.trim() : ''
const errorTexts = value => (Array.isArray(value) ? value : [value]).map(qualityText).filter(Boolean)

/** Row colour follows explicit acquisition metadata, never pooled efficiencies.
 * Different voltages/loads have different efficiency distributions. A value
 * outside the whole table's mean +/- sigma is not a failed measurement.
 */
export function efficiencyRowQuality(record) {
  if (!record || typeof record !== 'object') return { level: 'none', label: '', reason: '' }
  const failures = [...new Set([
    qualityText(record.error_reason), ...errorTexts(record.error), ...errorTexts(record.errors),
  ].filter(Boolean))]
  const failed = record.measurement_status === 'failed' || record.valid === false || record.protected === true ||
    (failures.length > 0 && efficiencyRecordValue(record) == null)
  if (failed) {
    return { level: 'failed', label: '测量失败', reason: failures.join('；') ||
      (record.protected === true ? '输出进入保护，未取得有效效率测量' : '记录标记测量失败，未提供详细原因') }
  }
  const noLoad = efficiencyNoLoadView(record)
  if (noLoad && !noLoad.verified) return { level: 'warning', label: noLoad.adapter ? '负载关闭未确认' : 'CC释放未确认',
    reason: noLoad.adapter ? '记录未包含负载关闭确认，不能视为已完成有效空载测量' : '记录未包含CC释放成功的核验证据，不能视为已完成有效空载测量' }
  const optionalErrors = [...new Set(errorTexts(record.optional_measurement_errors))]
  if (record.converged === false || optionalErrors.length || failures.length || record.measurement_status === 'warning') {
    return { level: 'warning', label: record.converged === false ? '未收敛' : failures.length ? '异常提示' :
      optionalErrors.length ? '附加测量未完成' : '采样提示',
      reason: [...new Set([...failures, qualityText(record.quality_reason), ...optionalErrors].filter(Boolean))].join('；') ||
        (record.converged === false ? '采样未收敛，记录未提供详细原因' : '记录标记采样质量提示，未提供详细原因') }
  }
  return { level: 'none', label: '', reason: '' }
}

export function efficiencyRowTooltip(record, existing = '') {
  const quality = efficiencyRowQuality(record)
  if (quality.level === 'warning') {
    // Legacy valid efficiency may carry capture/extra-diagnostic error_reason.
    // Preserve its actual text without calling the valid measurement failed.
    existing = existing.replace(/(^|\| )失败原因：/, '$1异常信息：')
  }
  if (quality.level === 'none' || existing.includes(quality.reason)) return existing
  return [existing, quality.label + '：' + quality.reason].filter(Boolean).join(' | ')
}

export function efficiencyExecutionNumber(record) {
  const order = efficiencyNumber(record.execution_order)
  return order != null && order > 0 ? order : record.n
}

/** Efficiency: table. Dependencies are page refs and explicit callbacks. */
export function createEfficiencyTable({ records, buildLabel, efficiencyVfFilterOptions, efficiencyPdVoltOptions, selectedIds, efficiencyStats, showToast }) {
  const filterVF = ref('')
  
  const sortKey = ref(null)
  
  const sortDir = ref(1)
  
  const currentPage = ref(1)
  
  const pageSize = ref(10)
  
  const sortedRows = computed(() => orderedRecordRows(records.value, {
    kind: 'efficiency', sortKey: sortKey.value, sortDir: sortDir.value,
  }))

  const filteredRows = computed(() => {
    let result = sortedRows.value
    if (filterVF.value) {
      result = result.filter(({ record }) => buildLabel(record.ac_v, record.ac_f) === filterVF.value)
    }
    return result
  })
  const filteredRecords = computed(() => filteredRows.value.map(row => row.record))
  const sortedRecords = computed(() => filteredRecords.value)
  
  const totalPages = computed(() => Math.max(1, Math.ceil(sortedRecords.value.length / pageSize.value)))
  const stopPageWatch = watch(totalPages, lastPage => { if (currentPage.value > lastPage) currentPage.value = lastPage })
  
  const pagedRows = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    return filteredRows.value.slice(start, start + pageSize.value)
  })
  const pagedRecords = computed(() => pagedRows.value.map(row => row.record))
  
  const vfFilterOptions = computed(() => efficiencyVfFilterOptions(records.value))
  
  const pdVoltOptions = computed(() => efficiencyPdVoltOptions(records.value))
  
  const allSelected = computed(() => {
    return pagedRecords.value.length > 0 && pagedRecords.value.every(r => selectedIds.value.has(r.n))
  })
  
  const stats = computed(() => efficiencyStats(records.value))
  
  // Compatibility for older consumers: pooled bounds are no longer row state.
  const outlierBounds = computed(() => null)
  
  function sortBy(key) {
    if (key === 'n') { sortKey.value = null; sortDir.value = 1; return }
    if (sortKey.value === key) { sortDir.value *= -1 }
    else { sortKey.value = key; sortDir.value = 1 }
  }
  
  function isOutlier() { return false }
  
  function checkDataIntegrity() {
    if (!records.value.length) { showToast('无数据可校验', 'error'); return }
    const issues = []
    let checked = 0
    sortedRows.value.forEach(({ record: r, ordinal }) => {
      const noLoad = efficiencyNoLoadView(r)
      if (noLoad) {
        if (!noLoad.verified) issues.push('#' + ordinal + ': CC释放未确认')
        if (noLoad.pin == null || noLoad.pin < 0) issues.push('#' + ordinal + ': 空载输入功耗缺失或无效')
        if (r.valid === false || r.measurement_status === 'failed') issues.push('#' + ordinal + ': 空载测量失败')
        if (noLoad.verified && noLoad.pin != null && noLoad.pin >= 0 && r.valid !== false && r.measurement_status !== 'failed') checked++
        return // Input-only acquisition has no efficiency or output-power identity to check.
      }
      const eff = efficiencyNumber(r.eff), pin = efficiencyNumber(r.pin), pout = efficiencyNumber(r.pout)
      if (eff != null && (eff < 30 || eff > 100)) {
        issues.push('#' + ordinal + ': 效率异常值 ' + eff.toFixed(2) + '% (超出30%~100%)')
      }
      if (eff == null || pin == null || pout == null) {
        issues.push('#' + ordinal + ': 缺失或无效数据 (eff/pin/pout)')
      }
      if (pin != null && pin <= 0 || pout != null && pout < 0) {
        issues.push('#' + ordinal + ': 功率无效 (Pin必须大于0，Pout不能为负)')
      }
      const vout = efficiencyNumber(r.vout), iout = efficiencyNumber(r.iout)
      for (const [key, value] of [['vout', vout], ['iout', iout]]) {
        if (r[key] != null && (value == null || value < 0)) {
          issues.push('#' + ordinal + ': 输出数据无效 (' + key + '必须为有限非负数)')
        }
      }
      if (pin != null && pout != null && validEfficiencyValue(eff) && pin > 0 && pout >= 0) {
        checked++
        const expectedEff = (pout / pin) * 100
        const diff = Math.abs(eff - expectedEff)
        if (diff > 1.0) {
          issues.push('#' + ordinal + ': eff=' + eff.toFixed(2) + '% vs 计算' + expectedEff.toFixed(2) + '% (差' + diff.toFixed(2) + '%)')
        }
        if (vout != null && iout != null && vout >= 0 && iout >= 0) {
          const expectedPout = vout * iout
          const poutDiff = Math.abs(pout - expectedPout)
          if (poutDiff > 0.5) {
            issues.push('#' + ordinal + ': pout=' + pout.toFixed(3) + 'W vs vout*iout=' + expectedPout.toFixed(3) + 'W (差' + poutDiff.toFixed(3) + 'W)')
          }
        }
      }
    })
    const seen = new Set()
    let dupCount = 0
    records.value.forEach((r) => {
      const display = efficiencyNoLoadDisplayRecord(r)
      const sig = [display.ac_v, display.ac_f, display.pd_v, display.cur].join('|')
      if (seen.has(sig)) dupCount++
      else seen.add(sig)
    })
    if (dupCount > 0) {
      issues.push('重复行: ' + dupCount + ' 条')
    }
    if (issues.length === 0) {
      showToast('校验通过: ' + checked + ' 个数据点全部一致', 'success')
    } else {
      const msg = '发现 ' + issues.length + ' 条异常:\n' + issues.slice(0, 5).join('\n') + (issues.length > 5 ? '\n... 还有 ' + (issues.length - 5) + ' 条' : '')
      showToast(msg, 'error')
    }
  }
  

  return { sortBy, isOutlier, rowQuality: efficiencyRowQuality, rowTooltip: efficiencyRowTooltip,
    checkDataIntegrity, filterVF, sortKey, sortDir, currentPage, pageSize, filteredRecords, sortedRecords,
    totalPages, pagedRecords, pagedRows, sortedRows, vfFilterOptions, pdVoltOptions, allSelected, stats, outlierBounds, dispose: stopPageWatch }
}
