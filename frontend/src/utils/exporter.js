/**
 * 统一导出工具模块
 * 提供 JSON 导出、XLSX 导出（客户端）、表格复制、快照下载等功能
 */
import { downloadBlob } from './download.js'

/**
 * JSON 导出（含统计摘要）
 * @param {string} testType - 测试类型
 * @param {Array} records - 测试记录
 * @param {Object} stats - 统计摘要
 * @param {Object} config - 测试配置
 */
export function exportJSON(testType, records, stats, config = {}) {
  const data = {
    testType,
    exportTime: new Date().toISOString(),
    recordCount: records.length,
    config,
    stats,
    records
  }
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  downloadBlob(blob, `${testType}_${formatTime()}.json`)
}

/**
 * XLSX 全量导出（全部测试类型合并到一个 Excel）
 * @param {Object} allRecords - { efficiency: [...], cp_scan: [...], ripple: [...], ... }
 * @param {Object} allStats - 各类型的统计
 */
export function exportXLSXAll(allRecords, allStats = {}) {
  import('xlsx').then(XLSX => {
    const wb = XLSX.utils.book_new()

    for (const [testType, records] of Object.entries(allRecords)) {
      if (!records || records.length === 0) continue
      const ws = XLSX.utils.json_to_sheet(records)
      XLSX.utils.book_append_sheet(wb, ws, testType.substring(0, 31))

      // 如果有统计，添加统计 sheet
      if (allStats[testType]) {
        const statsWs = XLSX.utils.json_to_sheet([allStats[testType]])
        XLSX.utils.book_append_sheet(wb, statsWs, `${testType}_stats`.substring(0, 31))
      }
    }

    XLSX.writeFile(wb, `全量导出_${formatTime()}.xlsx`)
  }).catch(err => {
    console.error('XLSX export failed:', err)
  })
}

/**
 * 单类型 XLSX 导出
 * @param {string} testType - 测试类型
 * @param {Array} records - 测试记录
 */
export function exportXLSX(testType, records) {
  if (!records || !records.length) return
  import('xlsx').then(XLSX => {
    const ws = XLSX.utils.json_to_sheet(records)
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, testType.substring(0, 31))
    XLSX.writeFile(wb, `${testType}_${formatTime()}.xlsx`)
  }).catch(err => {
    console.error('XLSX export failed:', err)
  })
}

/**
 * 表格复制到剪贴板（含表头，TSV 格式）
 * @param {Array<string>} headers - 表头数组
 * @param {Array<Array>} rows - 数据行数组
 * @returns {Promise<boolean>} 是否成功
 */
export async function copyTableToClipboard(headers, rows) {
  const tsv = [headers.join('\t'), ...rows.map(row => row.join('\t'))].join('\n')
  return copyTextToClipboard(tsv)
}

/**
 * JSON 快照下载（含所有测试数据 + 配置）
 * @param {Object} allData - 所有数据
 */
export function downloadSnapshot(allData) {
  const snapshot = {
    snapshotTime: new Date().toISOString(),
    ...allData
  }
  const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: 'application/json' })
  downloadBlob(blob, `snapshot_${formatTime()}.json`)
}

/**
 * 统计摘要导出到剪贴板
 * @param {Object} stats - 统计对象
 * @returns {Promise<boolean>} 是否成功
 */
export async function copyStatsToClipboard(stats) {
  const lines = Object.entries(stats).map(([k, v]) => `${k}\t${v}`)
  return copyTextToClipboard(`统计项\t值\n${lines.join('\n')}`)
}

// ==================== 内部工具函数 ====================

export async function copyTextToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    let focused, ta
    try {
      focused = document.activeElement
      ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.left = '-9999px'
      document.body.appendChild(ta)
      ta.select()
      return document.execCommand('copy') === true
    } catch {
      return false
    } finally {
      if (ta?.parentNode) ta.parentNode.removeChild(ta)
      try { focused?.focus?.({ preventScroll: true }) } catch { /* Focus restoration cannot change the copy result. */ }
    }
  }
}

function formatTime() {
  const d = new Date()
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`
}

function pad(n) {
  return String(n).padStart(2, '0')
}
