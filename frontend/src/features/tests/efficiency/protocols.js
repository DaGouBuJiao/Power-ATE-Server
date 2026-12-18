import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'
import { syncFullLoadFromRow, fillRowFromFullLoad, applyPctCheckChange, fillRowsByProfile, clampAgingCurrent } from '../../../utils/pdTable.js'
import { EFFICIENCY_PCTS as PD_PCTS } from './state.js'
import { efficiencyCurrentValue, adapterCurrentDefaults } from './form.js'

/** Protocol table and warmup dependencies are explicit; no store or network access. */
export function createEfficiencyProtocols({ state, saveConfig, showToast, hasSaved }) {
  const { usePD, testMode, pdVoltage, pdCurrent, fullLoadCurrent, adapterCurrents, pdPcts, pdRows, qcRows, pdRatedPower, fastChargeProtocol, ufcsVoltage, ufcsFullLoad, ufcsCurrents } = state
  const activeRows = () => fastChargeProtocol.value === 'qc' ? qcRows.value : pdRows.value
  const positive = value => Number.isFinite(Number(value)) && Number(value) > 0
  function agingTarget({ highest = false } = {}) {
    if (!usePD.value) return { current: Number(fullLoadCurrent.value) }
    if (fastChargeProtocol.value === 'ufcs') return { voltage: Number(ufcsVoltage.value) / 1000, current: Number(ufcsFullLoad.value) }
    const rows = activeRows().filter(row => row.checked && positive(row.fullLoad))
    const selected = !highest && rows.find(row => Number(row.v) === Number(pdVoltage.value))
    const row = selected || rows.reduce((max, next) => !max || Number(next.v) > Number(max.v) ? next : max, null)
    return row ? { voltage: Number(row.v), current: Number(row.fullLoad) } : null
  }
  function syncAging(options) {
    const target = agingTarget(options)
    if (!target) return
    if (positive(target.voltage)) pdVoltage.value = target.voltage
    if (positive(target.current)) pdCurrent.value = target.current
  }
  function initializeAging() {
    for (const protocol of ['pd', 'qc']) {
      const profile = PD_POWER_PROFILES[state.protocolRatedPowers?.value?.[protocol] ?? pdRatedPower.value]
      if (profile && !(hasSaved(`${protocol}_rows`) || hasSaved(`${protocol}_table`))) {
        _fillRowsByProfile(protocol === 'qc' ? qcRows.value : pdRows.value, profile)
      }
    }
    const savedVoltage = hasSaved('pd_voltage') || hasSaved('warmup_pd_voltage')
    const savedCurrent = hasSaved('pd_current') || hasSaved('warmup_pd_current')
    const target = agingTarget({ highest: !savedVoltage })
    if (target) {
      if (!savedVoltage && positive(target.voltage)) pdVoltage.value = target.voltage
      if (!savedCurrent && positive(target.current)) pdCurrent.value = target.current
    }
    saveConfig()
  }
  function onProtocolChange() { syncAging({ highest: true }); saveConfig() }
  function onUfcsVoltageChange() { syncAging(); saveConfig() }
function switchMode(toPD) {
  if (usePD.value === toPD) return
  usePD.value = toPD
  if (!toPD) {
    testMode.value = 'points'
  }
  syncAging({ highest: true })
  saveConfig()
}

function autoCalcPoints() {
  const full = efficiencyCurrentValue(fullLoadCurrent.value)
  if (full !== null && full > 0) {
    const zeros = adapterCurrents.value.filter(point => Number(point.value) === 0)
    const positive = adapterCurrents.value.filter(point => Number(point.value) !== 0)
    adapterCurrents.value = adapterCurrentDefaults(full).map((point, index) => ({
      ...point, checked: positive[index]?.checked ?? true,
    }))
    adapterCurrents.value.push(...zeros)
    if (!usePD.value) syncAging()
    saveConfig()
  }
}

function autoFillRow(row) {
  fillRowFromFullLoad(row, pdPcts.value)
  if (usePD.value && activeRows().includes(row)) syncAging()
  saveConfig()
}

// 修复166续81①: 100% 格手动编辑 → 回写满载列 (不变量: 100% 列 = 满载)
function onCurCellChange(row, j) {
  if (pdPcts.value[j]?.val === 0) { row.currents[j] = 0; saveConfig(); return }
  if (pdPcts.value[j] && pdPcts.value[j].val === 1) syncFullLoadFromRow(row, pdPcts.value)
  if (usePD.value && activeRows().includes(row) && pdPcts.value[j]?.val === 1) syncAging()
  saveConfig()
}

// 修复166续81①: 列头勾选变更 → 新勾选列按各行满载重填 (未勾选期间格内值陈旧,
// 重新启用不得带着旧档位/旧功率基数的值进测试)
function onPctCheckChange(j) {
  if (fastChargeProtocol.value === 'ufcs') {
    const column = pdPcts.value[j], full = Number(ufcsFullLoad.value)
    if (column?.checked && Number.isFinite(full) && full > 0) ufcsCurrents.value[j] = Math.round(full * column.val * 1000) / 1000
  } else applyPctCheckChange(j, activeRows(), pdPcts.value)
  saveConfig()
}

function _fillRowsByProfile(rows, profile) {
  fillRowsByProfile(rows, profile, pdPcts.value)
}

function qcAutoFillByPower() {
  const profile = PD_POWER_PROFILES[pdRatedPower.value]
  if (!profile) return
  _fillRowsByProfile(qcRows.value, profile)
  if (usePD.value && fastChargeProtocol.value === 'qc') syncAging({ highest: true })
  saveConfig()
}

function ufcsAutoFillCurrents() {
  const full = parseFloat(ufcsFullLoad.value)
  if (isNaN(full) || full <= 0) return
  ufcsCurrents.value = PD_PCTS.map(pct => Math.round(full * pct * 1000) / 1000)
  if (usePD.value && fastChargeProtocol.value === 'ufcs') syncAging()
  saveConfig()
}

// 修复166续81①: UFCS 100% 格手动编辑 → 回写满载
function onUfcsCellChange(j) {
  if (pdPcts.value[j]?.val === 0) { ufcsCurrents.value[j] = 0; saveConfig(); return }
  if (pdPcts.value[j] && pdPcts.value[j].val === 1) {
    const v = parseFloat(ufcsCurrents.value[j])
    if (!isNaN(v) && v > 0) ufcsFullLoad.value = v
    if (usePD.value && fastChargeProtocol.value === 'ufcs') syncAging()
  }
  saveConfig()
}

function pdAutoFillByPower(opts = {}) {
  const profile = PD_POWER_PROFILES[pdRatedPower.value]
  if (!profile) { saveConfig(); return }
  if (opts.fillMissingAging) {
    initializeAging()
  } else {
    _fillRowsByProfile(pdRows.value, profile)
    if (usePD.value && fastChargeProtocol.value === 'pd') syncAging({ highest: true })
  }
  saveConfig()
}

function onPdRowCheckChange(row) {
  // 修复166续81③: 勾选行若满载为空 (未勾选时被清零/从未填充), 按当前额定功率
  // profile 重填, 不再让用户勾上 48V 后带着 0 值或陈旧默认值进测试
  if (row && row.checked && !(parseFloat(row.fullLoad) > 0)) {
    const profile = PD_POWER_PROFILES[pdRatedPower.value] || {}
    if (profile[row.v] !== undefined) {
      row.fullLoad = profile[row.v]
      fillRowFromFullLoad(row, pdPcts.value)
    }
  }
  if (usePD.value && activeRows().includes(row)) syncAging({ highest: true })
  saveConfig()
}

// 修复166续81②: 老化电压/电流与满载联动 — 老化语义=满载老化, 电流不超所选电压满载
function onAgingVoltageChange() {
  if (fastChargeProtocol.value === 'ufcs') {
    if (positive(ufcsFullLoad.value)) pdCurrent.value = Number(ufcsFullLoad.value)
    saveConfig()
    return
  }
  const row = activeRows().find(r => Number(r.v) === Number(pdVoltage.value) && r.checked)
  if (row && parseFloat(row.fullLoad) > 0) {
    pdCurrent.value = row.fullLoad
  } else {
    const c = clampAgingCurrent(pdVoltage.value, pdCurrent.value, activeRows(), pdRatedPower.value)
    if (c.clamped) pdCurrent.value = c.value
  }
  saveConfig()
}

function onAgingCurrentChange() {
  const rows = fastChargeProtocol.value === 'ufcs' ? [{ v: Number(pdVoltage.value), checked: true, fullLoad: ufcsFullLoad.value }] : activeRows()
  const c = clampAgingCurrent(pdVoltage.value, pdCurrent.value, rows, pdRatedPower.value)
  if (c.clamped) {
    pdCurrent.value = c.value
    const rated = fastChargeProtocol.value === 'ufcs' || !(pdRatedPower.value > 0) ? '' : ` (额定功率 ${pdRatedPower.value}W)`
    showToast(`老化电流已限幅至 ${pdVoltage.value}V 满载 ${c.value}A${rated}`, 'warning')
  }
  saveConfig()
}

// ==================== 表格计算属性 ====================


// ==================== 统计 ====================



  return { switchMode, initializeAging, onProtocolChange, onUfcsVoltageChange, autoCalcPoints, autoFillRow, onCurCellChange, onPctCheckChange, qcAutoFillByPower, ufcsAutoFillCurrents, onUfcsCellChange, pdAutoFillByPower, onPdRowCheckChange, onAgingVoltageChange, onAgingCurrentChange }
}

