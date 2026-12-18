import { applyTableSync } from '../../../utils/pdTable.js'
import { restoreProtocolRatedPowers } from '../../../utils/protocolPower.js'

const LOAD_MODES = new Set(['fixed', 'sweep', 'pd_fixed', 'pd_sweep', 'custom'])
const ADAPTER_PCTS = [.1, .25, .5, .75, 1]
export const ADAPTER_POINTS_VERSION = 1
// The unversioned shared snapshot explicitly identified by the user as corrupt.
const LEGACY_65W_ADAPTER_POINTS = [.325, 0, 1.625, .3, 3.25, .75, .8125, 1.5, 2.25, 2.4375, 3]

/** Match the API's numeric current contract without coercing booleans or blanks. */
export function efficiencyCurrentValue(value) {
  if ((typeof value !== 'number' && typeof value !== 'string') || String(value).trim() === '') return null
  const number = Number(value)
  return Number.isFinite(number) && number >= 0 && number <= 30 ? number : null
}

/** A labelled 0% column is a fixed condition, never an editable current draft. */
export function fixedZeroPercentCurrents(values, pcts = [0, .1, .25, .5, .75, 1]) {
  return (Array.isArray(values) ? values : []).map((value, index) => {
    const pct = pcts[index]
    return (typeof pct === 'number' ? pct : pct?.val) === 0 ? 0 : value
  })
}

/** use_pd is the executable API flag; load_mode also supports old flag-less snapshots. */
export function resolveEfficiencyMode(params, current) {
  const loadMode = [params.load_mode, params.opt_load_mode].find(mode => LOAD_MODES.has(mode))
  const hasMappedCurrents = params.pd_currents && typeof params.pd_currents === 'object'
    && Object.values(params.pd_currents).some(values => Array.isArray(values) && values.length)
  const hasPDVoltages = Array.isArray(params.pd_v_list) && params.pd_v_list.some(voltage => {
    if ((typeof voltage !== 'number' && typeof voltage !== 'string') || String(voltage).trim() === '') return false
    const number = Number(voltage)
    return Number.isFinite(number) && number > 0 && number <= 48
  })
  const usePD = typeof params.use_pd === 'boolean' ? params.use_pd
    : loadMode && loadMode !== 'custom' ? loadMode.startsWith('pd_')
      : hasMappedCurrents || hasPDVoltages ? true
        : Array.isArray(params.currents) || typeof params.currents_str === 'string' ? false : current.usePD
  const testMode = loadMode && loadMode !== 'custom' ? (loadMode.endsWith('sweep') ? 'sweep' : 'points')
    : ['points', 'sweep'].includes(params.test_mode) ? params.test_mode
      : Array.isArray(params.currents) || typeof params.currents_str === 'string' ? 'points' : current.testMode
  return { usePD, testMode, loadMode: (usePD ? 'pd_' : '') + (testMode === 'sweep' ? 'sweep' : 'fixed') }
}

export function adapterCurrentDefaults(fullLoad, checked = true) {
  const full = efficiencyCurrentValue(fullLoad)
  return ADAPTER_PCTS.map(pct => ({ checked, value: Math.round((full > 0 ? full : 5) * pct * 1000) / 1000 }))
}

/** Match the old PD-to-adapter merge exactly; unrelated custom lists stay untouched. */
function isLegacyMergedAdapterPoints(points, fullLoad, protocolRows) {
  const full = efficiencyCurrentValue(fullLoad)
  if (!full || points.length <= 5 || points.some(point => !point.checked)) return false
  const same = values => points.length === values.length && points.every((point, index) => Math.abs(point.value - values[index]) < 1e-9)
  if (full === 3.25 && same(LEGACY_65W_ADAPTER_POINTS)) return true
  const rows = (Array.isArray(protocolRows) ? protocolRows : []).filter(row => row?.checked === true && efficiencyCurrentValue(row.fullLoad) > 0
    && Array.isArray(row.currents) && row.currents.length === 6
    && row.currents.every(value => efficiencyCurrentValue(value) !== null))
  const groups = rows.flatMap((row, index) => rows.slice(index + 1)
    .filter(other => Number(row.fullLoad) !== Number(other.fullLoad)).map(other => [row, other]))
  groups.push(rows)
  for (const group of groups) {
    if (new Set(group.map(row => Number(row.fullLoad))).size < 2) continue
    const currents = group.flatMap(row => row.currents.map(efficiencyCurrentValue)).sort((a, b) => a - b)
    const legacy = adapterCurrentDefaults(full)
    legacy.forEach(point => { point.checked = currents.includes(point.value) })
    for (const value of currents) {
      if (legacy.some(point => point.value === value)) continue
      const index = legacy.findIndex(point => !point.checked)
      if (index >= 0) legacy[index] = { checked: true, value }
      else legacy.push({ checked: true, value })
    }
    if (same(legacy.map(point => point.value))) return true
  }
  return false
}

/** A new point list replaces the old list; it never grows through repeated restores. */
export function restoreAdapterCurrentPoints(points, fullLoad, { version = 0, protocolRows = [], migrateLegacy = false } = {}) {
  if (!Array.isArray(points) || points.length > 100) return null
  const restored = []
  for (const point of points) {
    const value = efficiencyCurrentValue(point?.value)
    if (value === null) continue
    const checked = point.checked === true
    restored.push({ checked, value })
  }
  if ((points.length && !restored.length) || restored.length > 100) return null
  if (migrateLegacy && !version && points.length === restored.length && isLegacyMergedAdapterPoints(restored, fullLoad, protocolRows)) {
    return adapterCurrentDefaults(fullLoad)
  }
  // Preserve real custom imports with more than five points. Standard/partial lists
  // retain five editable slots, using unselected defaults for missing values.
  if (restored.length <= 5) {
    const defaults = adapterCurrentDefaults(fullLoad, false)
    while (restored.length < 5) restored.push(defaults[restored.length])
  }
  return restored
}

/** Efficiency: form. Dependencies are page refs and explicit callbacks. */
export function createEfficiencyForm({ vfGroups, usePD, testMode, sweepStart, sweepEnd, sweepStep, fastChargeProtocol, useWarmup, minAgingTime, useInteg, integWait, pmInteg, pmIntegS, fastMode, pdPcts, pdRatedPower, protocolRatedPowers, pdRows, qcRows, pdVoltage, pdCurrent, ufcsFullLoad, ufcsCurrents, PD_PCTS, ufcsVoltage, adapterCurrents, fullLoadCurrent }) {
  function applyEfficiencyParams(params) {
    const mode = resolveEfficiencyMode(params, { usePD: usePD.value, testMode: testMode.value })
    usePD.value = mode.usePD
    testMode.value = mode.testMode
    if (Array.isArray(params.vf_groups)) {
      // 槽位覆盖而非整体替换: 保持固定 6 组结构。collectVFGroups 只发布勾选组,
      // 若远端只勾选 1 组, 整体替换会把本端数组裁剪为 1 组 (08-11 UI 只剩 1 组
      // 电压, 见 communicaton.md 修复66)。改为按组号覆盖 v/f + 勾选状态。
      vfGroups.value.forEach(g => { g.selected = false })
      params.vf_groups.forEach((g) => {
        const arr = Array.isArray(g) ? g : [g]
        let idx = -1, v = 0, f = 50
        if (arr.length >= 3) {
          // [idx, v, f] 格式 (本页 collectVFGroups 发布)
          idx = Number(arr[0]); v = Number(arr[1]); f = Number(arr[2] || 50)
        } else if (arr.length === 2) {
          // [v, f] 格式: 回填到第一个未勾选槽位
          v = Number(arr[0]); f = Number(arr[1] || 50)
          const t = vfGroups.value.findIndex(g => !g.selected)
          if (t >= 0) idx = t + 1
        }
        if (idx >= 1 && idx <= vfGroups.value.length && v > 0) {
          vfGroups.value[idx - 1] = { selected: true, v, f }
        }
      })
    }
    if (mode.testMode === 'sweep') {
        const cur = Array.isArray(params.currents) ? params.currents.map(efficiencyCurrentValue) : []
        if (cur.length >= 2 && cur.every(value => value !== null)) {
          sweepStart.value = cur[0]
          sweepEnd.value = cur[cur.length - 1]
          sweepStep.value = cur.length > 2 ? Math.round((cur[1] - cur[0]) * 1000) / 1000 : 0.1
        }
    }
    if (params.fast_charge_protocol) fastChargeProtocol.value = params.fast_charge_protocol
    if (typeof params.use_warmup === 'boolean') useWarmup.value = params.use_warmup
    if (Number(params.warmup_min_time) > 0) minAgingTime.value = Number(params.warmup_min_time)
    if (typeof params.use_integ === 'boolean') useInteg.value = params.use_integ
    const full = efficiencyCurrentValue(params.full_load_current)
    if (full !== null && full > 0) fullLoadCurrent.value = full
    if (Number(params.integ_wait) > 0) integWait.value = Number(params.integ_wait)
    if (typeof params.use_pm_integ === 'boolean') pmInteg.value = params.use_pm_integ
    if (Number(params.pm_integ_s) > 0) pmIntegS.value = Number(params.pm_integ_s)
    if (typeof params.fast_mode === 'boolean') fastMode.value = params.fast_mode
    // 修复166续81④: 整表同步优先 — 发布端已保证 100%列=满载 不变量, 这里原样覆盖
    // (额定功率/列勾选态/PD表/QC表/老化电压电流), 旧快照无这些字段时走下方兼容路径
    let pdTableSynced = false, qcTableSynced = false
    if (Array.isArray(params.pd_pcts) && params.pd_pcts.length) {
      params.pd_pcts.forEach((p, i) => {
        if (i < pdPcts.value.length && Number(p.val) === pdPcts.value[i].val) {
          pdPcts.value[i].checked = !!p.checked
        }
      })
    }
    if (protocolRatedPowers) {
      const normalizedTable = rows => Array.isArray(rows) ? rows.map(row => ({ ...row, ...(Array.isArray(row.currents) ? { currents: fixedZeroPercentCurrents(row.currents, pdPcts.value) } : {}) })) : rows
      protocolRatedPowers.value = restoreProtocolRatedPowers({ protocol: fastChargeProtocol.value,
        legacyPower: params.pd_rated_power, powers: params.protocol_rated_powers,
        tables: { pd: normalizedTable(params.pd_table), qc: normalizedTable(params.qc_table) }, pcts: pdPcts.value, current: protocolRatedPowers.value })
    } else if (params.pd_rated_power != null && Number.isFinite(Number(params.pd_rated_power)) && Number(params.pd_rated_power) >= 0) pdRatedPower.value = Number(params.pd_rated_power)
    if (Array.isArray(params.pd_table)) pdTableSynced = applyTableSync(pdRows.value, params.pd_table)
    if (Array.isArray(params.qc_table)) qcTableSynced = applyTableSync(qcRows.value, params.qc_table)
    if (Number(params.warmup_pd_voltage) > 0) pdVoltage.value = Number(params.warmup_pd_voltage)
    if (Number(params.warmup_pd_current) > 0) pdCurrent.value = Number(params.warmup_pd_current)
    if (Number(params.ufcs_full_load) > 0) {
      ufcsFullLoad.value = Number(params.ufcs_full_load)
      ufcsCurrents.value = PD_PCTS.map(pct => Math.round(ufcsFullLoad.value * pct * 1000) / 1000)
    }
    if (Number.isFinite(Number(params.ufcs_voltage)) && Number(params.ufcs_voltage) > 0) ufcsVoltage.value = Number(params.ufcs_voltage)
    const ufcsSynced = Array.isArray(params.ufcs_currents) && params.ufcs_currents.length === PD_PCTS.length
    if (ufcsSynced) ufcsCurrents.value = params.ufcs_currents.slice()
    const pc = params.pd_currents || {}
    const tableSynced = fastChargeProtocol.value === 'qc' ? qcTableSynced : pdTableSynced
    if (!tableSynced && mode.usePD && Object.keys(pc).length) {
      // 快充模式: 勾选出现的电压 + 更新行电流列表 (旧版发布端兼容路径)
      const rows = fastChargeProtocol.value === 'pd' ? pdRows.value
        : fastChargeProtocol.value === 'qc' ? qcRows.value : []
      rows.forEach(row => {
        const list = pc[String(row.v)] != null ? pc[String(row.v)] : pc[row.v]
        if (Array.isArray(list) && list.length) {
          row.checked = true
          // 修复79: 共享电流是 collectFastChargeCurrents 发布的勾选列紧凑数组(不含 0% 列),
          // 直接覆盖会把 6 列 currents 裁成 5 列, 之后 collectFastChargeCurrents 按 6 列
          // pdPcts 索引 (j) 取值错位丢点 (浏览器切后台→前台触发 useUISync 重同步, 25点变20点)。
          // 保持 6 列结构: 完整 6 列直接回填, 紧凑数组按勾选列展开对齐。
          if (list.length === PD_PCTS.length) {
            row.currents = list.slice()
          } else {
            const next = new Array(PD_PCTS.length).fill(0)
            let k = 0
            pdPcts.value.forEach((pct, j) => {
              if (pct.checked && k < list.length) { next[j] = list[k]; k++ }
            })
            row.currents = next
          }
        } else {
          row.checked = false
        }
      })
    }
    // Dormant adapter points have their own snapshot. Protocol currents are never
    // flattened into it, and a sweep range is never copied into fixed point slots.
    const adapterSnapshot = Array.isArray(params.adapter_currents) ? params.adapter_currents
      : !mode.usePD && mode.testMode === 'points' && Array.isArray(params.currents)
        ? params.currents.map(value => ({ checked: true, value })) : null
    const restored = restoreAdapterCurrentPoints(adapterSnapshot, fullLoadCurrent.value, {
      version: params.adapter_points_version,
      protocolRows: fastChargeProtocol.value === 'qc' ? params.qc_table || [] : params.pd_table || [],
      // Executable/archived bare currents are literal test plans, including repeats.
      // Only an explicit editor snapshot is eligible for repairing its old merge.
      migrateLegacy: Array.isArray(params.adapter_currents),
    })
    if (restored) adapterCurrents.value = restored
    // UFCS is independent from whether dormant PD/QC tables were also synchronized.
    if (mode.usePD && fastChargeProtocol.value === 'ufcs' && !ufcsSynced) {
        const keys = Object.keys(pc).map(Number).filter(k => !Number.isNaN(k))
        if (keys.length) {
          ufcsVoltage.value = Math.round(keys[0] * 1000)
          const list = pc[String(keys[0])]
          if (Array.isArray(list)) {
            // 修复79: 同 PD 分支, 紧凑数组按勾选列展开, 保持 ufcsCurrents 6 列结构
            if (list.length === PD_PCTS.length) {
              ufcsCurrents.value = list.slice()
            } else {
              const next = new Array(PD_PCTS.length).fill(0)
              let k = 0
              pdPcts.value.forEach((pct, j) => {
                if (pct.checked && k < list.length) { next[j] = list[k]; k++ }
              })
              ufcsCurrents.value = next
            }
          }
        }
    }
    // Old editor snapshots could store arbitrary values in the fixed 0% cells.
    for (const row of [...pdRows.value, ...qcRows.value]) row.currents = fixedZeroPercentCurrents(row.currents, pdPcts.value)
    ufcsCurrents.value = fixedZeroPercentCurrents(ufcsCurrents.value, pdPcts.value)
  }
  
  function collectEfficiencyParams() {
    const vf = collectVFGroups()
    let cur, pdVList, pdCurrentsMap, pdGroups = []
    if (usePD.value) {
      const result = collectFastChargeCurrents()
      pdVList = result.validVolts
      pdCurrentsMap = result.pdCurrentsMap
      pdGroups = result.pdGroups
      cur = []
      pdGroups.forEach(group => cur.push(...group.currents))
      if (!cur.length) cur = [0]
    } else {
      pdVList = [null]
      pdCurrentsMap = {}
      if (testMode.value === 'sweep') {
        const s = parseFloat(sweepStart.value), e = parseFloat(sweepEnd.value), step = parseFloat(sweepStep.value)
        cur = []
        if ([s, e, step].every(Number.isFinite) && step > 0 && e > s) {
          for (let v = s; v <= e + 1e-9; v += step) cur.push(Math.round(v * 1000) / 1000)
        }
      } else {
        cur = collectCurrents()
      }
    }
    const loadMode = usePD.value
      ? (testMode.value === 'sweep' ? 'pd_sweep' : 'pd_fixed')
      : (testMode.value === 'sweep' ? 'sweep' : 'fixed')
    return {
      vf_groups: vf,
      pd_v_list: pdVList,
      currents: cur,
      pd_currents: pdCurrentsMap,
      pd_groups: pdGroups,
      use_pd: usePD.value,
      adapter_currents: adapterCurrents.value.map(point => ({ ...point })),
      adapter_points_version: ADAPTER_POINTS_VERSION,
      full_load_current: fullLoadCurrent.value,
      use_integ: useInteg.value,
      integ_wait: integWait.value,
      // 修复166续21: 功率计积分模式 — 每点积分固定时长取平均输入功率
      use_pm_integ: pmInteg.value,
      pm_integ_s: pmIntegS.value,
      fast_mode: fastMode.value,
      load_mode: loadMode,
      use_warmup: useWarmup.value,
      warmup_min_time: minAgingTime.value,
      warmup_pd_voltage: pdVoltage.value,
      warmup_pd_current: pdCurrent.value,
      fast_charge_protocol: fastChargeProtocol.value,
      // 修复166续81④: 整表同步 — 额定功率/列勾选态/PD与QC表全结构 (6列+满载+勾选),
      // 接收端原样覆盖, 不再按本地勾选态展开紧凑数组造成错位
      pd_rated_power: pdRatedPower.value,
      protocol_rated_powers: protocolRatedPowers ? { ...protocolRatedPowers.value } : undefined,
      pd_pcts: pdPcts.value.map(p => ({ val: p.val, checked: p.checked })),
      pd_table: pdRows.value.map(r => ({ id: r.id, v: r.v, checked: r.checked, fullLoad: r.fullLoad, currents: fixedZeroPercentCurrents(r.currents, pdPcts.value) })),
      qc_table: qcRows.value.map(r => ({ v: r.v, checked: r.checked, fullLoad: r.fullLoad, currents: fixedZeroPercentCurrents(r.currents, pdPcts.value) })),
      ufcs_full_load: ufcsFullLoad.value,
      ufcs_voltage: ufcsVoltage.value,
      ufcs_currents: fixedZeroPercentCurrents(ufcsCurrents.value, pdPcts.value),
    }
  }
  
  function collectVFGroups() {
    const groups = []
    vfGroups.value.forEach((g, i) => {
      if (g.selected && g.v && g.v > 0) groups.push([i + 1, g.v, g.f || 50])
    })
    return groups
  }
  
  function collectCurrents() {
    return adapterCurrents.value.filter(p => p.checked).map(p => p.value)
  }
  
  function collectFastChargeCurrents() {
    const pdCurrentsMap = {}
    const validVolts = []
    const pdGroups = []
    const rows = fastChargeProtocol.value === 'pd' ? pdRows.value
      : fastChargeProtocol.value === 'qc' ? qcRows.value
      : []
    rows.filter(row => row.checked).forEach(row => {
      const curList = []
      pdPcts.value.forEach((pct, j) => {
        if (pct.checked) {
          const val = pct.val === 0 ? 0 : row.currents[j]
          curList.push(val)
        }
      })
      if (curList.length) {
        pdCurrentsMap[String(row.v)] = curList
        validVolts.push(row.v)
        pdGroups.push({ id: row.id || `row-${rows.indexOf(row)}`, v: row.v, full_load: row.fullLoad, currents: curList })
      }
    })
    // UFCS: 单电压
    if (fastChargeProtocol.value === 'ufcs') {
      const curList = []
      pdPcts.value.forEach((pct, j) => {
        if (pct.checked) {
          const val = pct.val === 0 ? 0 : ufcsCurrents.value[j]
          curList.push(val)
        }
      })
      if (curList.length) {
        const v = Number(ufcsVoltage.value) / 1000
        pdCurrentsMap[String(v)] = curList
        validVolts.push(v)
        pdGroups.push({ id: 'ufcs', v, full_load: ufcsFullLoad.value, currents: curList })
      }
    }
    validVolts.sort((a, b) => a - b)
    return { pdCurrentsMap, validVolts, pdGroups }
  }
  

  return { applyEfficiencyParams, collectEfficiencyParams, collectVFGroups, collectCurrents, collectFastChargeCurrents }
}
