import { xlsxTestFilename } from '../../../utils/xlsxTestFilename.js'
import { downloadBlob } from '../../../utils/download.js'
import { waveformCsv, measurementQuality, measurementReasons } from './model.js'

export function createWaveformExport({ records, columns, label, showToast, isActive = () => true }) {
  function exportCsv() {
    if (!isActive() || !records.value.length) return false
    downloadBlob(new Blob([waveformCsv(records.value, columns.value)], { type: 'text/csv;charset=utf-8' }), `${label.value}_全部记录.csv`)
    showToast(`CSV 已导出全部 ${records.value.length} 条记录`, 'success'); return true
  }
  async function exportBackupXlsx(backupTime) {
    if (!isActive() || !records.value.length) return false
    const source = records.value.slice(), definitions = columns.value.slice(), title = label.value
    const header = [...definitions.map(column => column.label), '质量', '失败 / 复核原因', '完整测量元数据']
    const rows = source.map(row => [...definitions.map(column => column.type === 'badge'
      ? row[column.key] === true ? column.trueText : row[column.key] === false ? column.falseText : '--'
      : column.format ? column.format(row) : row[column.key] ?? ''), measurementQuality(row).label, measurementReasons(row).join('；'), JSON.stringify(row)])
    try {
      const XLSX = await import('xlsx')
      if (!isActive()) return false
      const workbook = XLSX.utils.book_new(), sheet = XLSX.utils.aoa_to_sheet([header, ...rows])
      sheet['!autofilter'] = { ref: sheet['!ref'] }
      XLSX.utils.book_append_sheet(workbook, sheet, title.slice(0, 31))
      downloadBlob(new Blob([XLSX.write(workbook, { bookType: 'xlsx', type: 'array' })], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), xlsxTestFilename(title, source, backupTime))
      showToast(`历史 XLSX 已导出全部 ${source.length} 条记录`, 'success'); return true
    } catch (error) { if (isActive()) showToast('历史 XLSX 导出失败: ' + error.message, 'error'); return false }
  }
  return { exportCsv, exportBackupXlsx }
}
