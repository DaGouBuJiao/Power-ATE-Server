// 快充电流表纯逻辑 (修复166续81): 满载不变量 / 档位填充 / 老化限幅
// 从 Efficiency.vue 抽出为无 Vue 依赖的纯函数, 供视图与 node --test 共用。

/**
 * 100% 列 = 满载(A) 不变量 — 以 100% 格为准回写满载列。
 * 仅当 100% 列存在且勾选时生效 (列未勾选时不变量空真, 由列勾选重填路径兜底)。
 * @param {object} row  { fullLoad, currents: number[] }
 * @param {Array<{val:number, checked:boolean}>} pcts 列定义 (val=1.0 即 100%)
 */
export function syncFullLoadFromRow(row, pcts) {
  const j = pcts.findIndex(p => p.val === 1)
  if (j < 0 || !pcts[j].checked) return
  const v = parseFloat(row.currents[j])
  if (!isNaN(v) && v > 0 && v !== row.fullLoad) row.fullLoad = v
}

/**
 * 按满载重算单行百分比格 (仅勾选列; 0% 列恒 0)。
 * @returns {boolean} 是否发生了填充
 */
export function fillRowFromFullLoad(row, pcts, round = 2) {
  const full = parseFloat(row.fullLoad)
  if (isNaN(full) || full <= 0) return false
  const m = Math.pow(10, round)
  for (let j = 0; j < pcts.length; j++) {
    if (pcts[j].checked) {
      row.currents[j] = Math.round(full * pcts[j].val * m) / m
    }
  }
  return true
}

/**
 * 列头勾选变更: 新勾选的列按各行满载重填该列 (未勾选期间格内为陈旧值,
 * 重新启用必须与满载一致); 取消勾选不改动数据。
 * @param {number} j 列索引
 * @param {Array} rows PD 行数组
 * @param {Array} pcts 列定义
 */
export function applyPctCheckChange(j, rows, pcts) {
  if (!pcts[j] || !pcts[j].checked) return
  for (const row of rows) {
    if (!row.checked) continue
    const full = parseFloat(row.fullLoad)
    if (isNaN(full) || full <= 0) continue
    row.currents[j] = Math.round(full * pcts[j].val * 100) / 100
  }
}

/**
 * 按额定功率 profile 填充/清空行 (修复166续81 ③: 不在 profile 的行
 * 清为零值, 不再残留旧档位/默认 5A 陈旧值)。
 */
export function fillRowsByProfile(rows, profile, pcts) {
  // A preset restores its canonical rows; custom duplicates belong to the custom editor.
  if (rows.length >= 8) {
    const previous = [...rows]
    rows.splice(0, rows.length, ...[5, 9, 12, 15, 20, 28, 36, 48].map(v =>
      previous.find(row => row.v === v && !row.id?.startsWith('pd-group-'))
      || { v, checked: false, fullLoad: 0, currents: pcts.map(() => 0) }))
  }
  for (const row of rows) {
    if (profile[row.v] !== undefined) {
      row.checked = true
      row.fullLoad = profile[row.v]
      fillRowFromFullLoad(row, pcts)
    } else {
      row.checked = false
      row.fullLoad = 0
      row.currents = row.currents.map(() => 0)
    }
  }
}

/**
 * 老化电流限幅: 不超过所选电压行的满载 (老化语义=满载老化)。
 * @returns {{value:number, clamped:boolean}}
 */
export function clampAgingCurrent(pdV, pdI, rows, ratedW) {
  const v = parseFloat(pdV)
  const i = parseFloat(pdI)
  if (isNaN(v) || v <= 0 || isNaN(i) || i <= 0) return { value: i, clamped: false }
  const row = rows.find(r => r.v === v && r.checked)
  let cap = row ? parseFloat(row.fullLoad) : NaN
  if (!(cap > 0) && ratedW > 0) cap = ratedW / v
  if (!(cap > 0)) return { value: i, clamped: false }
  if (i > cap) return { value: Math.round(cap * 100) / 100, clamped: true }
  return { value: i, clamped: false }
}

/**
 * 多客户端同步: 接收端整表恢复 (修复166续81 ④)。
 * 发布端已保证 100%列=满载 不变量, 这里原样覆盖 (仅结构校验, 不重算),
 * 电压对不上的行跳过 (两端版本不一致时保守)。
 * @returns {boolean} 是否有行被应用
 */
export function applyTableSync(targetRows, table) {
  if (!Array.isArray(table) || !table.length) return false
  if (table.some(saved => saved.id) || new Set(table.map(saved => Number(saved.v))).size !== table.length) {
    const valid = table.every(saved => saved && Number.isFinite(Number(saved.v)) && Array.isArray(saved.currents)
      && saved.currents.length === targetRows[0]?.currents.length)
    if (!valid || table.length > 30) return false
    targetRows.splice(0, targetRows.length, ...table.map(saved => ({
      id: saved.id, v: Number(saved.v), checked: !!saved.checked,
      fullLoad: Math.max(0, Number(saved.fullLoad) || 0),
      currents: saved.currents.map(value => Math.max(0, Number(value) || 0)),
    })))
    return true
  }
  let applied = false
  for (const saved of table) {
    const row = targetRows.find(r => r.v === Number(saved.v))
    if (!row) continue
    row.checked = !!saved.checked
    const fl = parseFloat(saved.fullLoad)
    if (!isNaN(fl) && fl >= 0) row.fullLoad = fl
    if (Array.isArray(saved.currents) && saved.currents.length === row.currents.length) {
      row.currents = saved.currents.map(x => {
        const n = parseFloat(x)
        return isNaN(n) || n < 0 ? 0 : n
      })
    }
    applied = true
  }
  return applied
}
