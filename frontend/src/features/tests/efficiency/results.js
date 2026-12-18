import { upsertTestRecord } from '../../../utils/testRecords.js'
import { efficiencyNumber } from '../efficiencyPresentation.js'
import { orderedRecordRows } from '../recordOrder.js'
import { isEfficiencyNoLoad, efficiencyNoLoadDisplayRecord } from '../../../utils/efficiencyNoLoad.js'

/** Record replay, local history and result operations share one rebuilding path. */
export function createEfficiencyResults({ records, latestMeas, hasTHD, selectedIds, chartController, fetchGroupStats, configuration, form, statusMsg, showToast, get, post, copyTableToClipboard, refreshRecords, readDisplayRows = () => orderedRecordRows(records.value), isActive = () => true }) {
  let backupRecords = null, backupForm = null
  function addRecord(record) {
    if (!isActive()) return
    const row = { ...record }
    for (const key of ['eff', 'pin', 'vout', 'iout', 'pout', 'cur', 'thd', 'pf']) row[key] = efficiencyNumber(row[key])
    if (row.thd != null) hasTHD.value = true
    const change = upsertTestRecord(records.value, row)
    if (!change.changed) return
    if (!isEfficiencyNoLoad(row) && row.eff != null && (row.eff < 30 || row.eff > 100)) showToast('⚠ 记录 ID #' + row.n + ' 效率异常: ' + row.eff.toFixed(2) + '%', 'error')
    if (change.replaced) rebuildChart()
    else chartController.updateChartData(row)
  }
  function rebuildChart() {
    if (!isActive()) return
    chartController.datasets = {}; hasTHD.value = false
    records.value.forEach(row => { if (efficiencyNumber(row.thd) != null) hasTHD.value = true; chartController.updateChartData(row) })
    chartController.updateChart()
  }
  function replaceRecords(rows) {
    if (!isActive()) return
    records.value = []; chartController.datasets = {}; hasTHD.value = false
    rows.forEach(addRecord); chartController.updateChart(); fetchGroupStats()
  }
  function onDataPoint(row) { if (!isActive()) return; addRecord(row); latestMeas.value = row }
  function discardBackup() { backupRecords = null; backupForm = null }
  function loadBackupRecords(rows, params = {}) {
    if (!isActive()) return
    if (params && typeof params === 'object' && Object.keys(params).length) {
      backupForm = form.collectEfficiencyParams(); configuration.applyBackup(params); showToast('已从备份回填测试参数', 'info')
    }
    if (!Array.isArray(rows) || !rows.length) return
    backupRecords = records.value.slice(); replaceRecords(rows)
  }
  function restoreBackupRecords() {
    if (!isActive()) return
    if (backupForm) { configuration.applyBackup(backupForm); backupForm = null }
    if (!backupRecords) return
    records.value = backupRecords; backupRecords = null; rebuildChart(); fetchGroupStats()
  }
  async function genMockData() {
    if (!isActive()) return false
    statusMsg.value = '正在生成全部模拟数据...'
    try {
      const result = await post('/api/mock/all', {})
      if (!isActive()) return false
      if (!result.ok) { showToast('模拟数据生成失败', 'error'); return }
      selectedIds.value = new Set()
      if (refreshRecords) {
        if (await refreshRecords() === false && isActive()) throw new Error('模拟数据已生成，但记录刷新失败；请刷新页面，勿重复生成')
      }
      else { const snapshot = await get('/api/snapshot'); replaceRecords(snapshot?.records || []) }
      if (!isActive()) return false
      const count = result.count - (result.ripple || 0) - (result.dynamic || 0) - (result.ocp || 0) - (result.short || 0) - (result.vds || 0) * 2 - (result.zvs || 0) - (result.cs || 0)
      showToast('已生成全部模拟数据 (效率:' + count + '条)', 'success')
    } catch (error) { if (isActive()) showToast('模拟数据生成异常: ' + error.message, 'error') }
    finally { if (isActive()) statusMsg.value = '' }
  }
  async function copyTableData() {
    if (!isActive()) return false
    if (!records.value.length) { statusMsg.value = '无数据可复制'; return }
    const fields = ['ac_v', 'ac_f', 'pd_v', 'cur', 'pin', 'vout', 'iout', 'pout', 'eff', 'thd', 'pf']
    const copied = await copyTableToClipboard(['序号', 'AC_V', 'AC_F', 'Vset', 'I_set', 'Pin', 'Vout', 'Iout', 'Pout', 'Eff', 'THD', 'PF'], readDisplayRows().map(({ record, ordinal }) => {
      const display = efficiencyNoLoadDisplayRecord(record)
      return [ordinal, ...fields.map(field => display[field])]
    }))
    if (isActive()) showToast(copied ? '表格已复制到剪贴板' : '复制失败', copied ? 'success' : 'error')
  }
  return { addRecord, onDataPoint, replaceRecords, rebuildChart, discardBackup, loadBackupRecords, restoreBackupRecords, genMockData, copyTableData }
}
