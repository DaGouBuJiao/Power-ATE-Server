import { canonicalTestType } from '../registry.js'

export const CASE_TYPES = Object.freeze(['short', 'vds_primary', 'vds_secondary', 'zvs', 'cs', 'cpscan'])
export const CASE_LABELS = Object.freeze({ short: '短路保护', vds_primary: '原边Vds', vds_secondary: '副边Vds', zvs: 'ZVS波形', cs: 'CS波形', cpscan: '恒功率扫描' })
const clone = value => JSON.parse(JSON.stringify(value))

/** Defaults are supplied by the same server parser that accepts a run. */
export function readTestCaseCatalog(response) {
  if (response?.ok !== true || !Array.isArray(response.test_cases)) throw new Error(response?.error || '服务器未提供测试用例目录')
  const result = response.test_cases.map(entry => {
    const kind = canonicalTestType(entry?.case_type)
    if (!CASE_TYPES.includes(kind) || !entry.default_config || Array.isArray(entry.default_config) || typeof entry.default_config !== 'object') throw new Error('测试用例目录格式错误')
    if (entry.on_failure !== 'abort') throw new Error('不支持的测试用例失败策略')
    return { ...clone(entry), case_type: kind }
  })
  if (result.length !== CASE_TYPES.length || new Set(result.map(entry => entry.case_type)).size !== CASE_TYPES.length) throw new Error('测试用例目录缺少或重复类型')
  return CASE_TYPES.map(kind => result.find(entry => entry.case_type === kind))
}

export function createTestCase(catalog, rawKind) {
  const kind = canonicalTestType(rawKind), entry = catalog.find(value => value.case_type === kind)
  if (!entry) throw new Error('测试用例目录尚未就绪：' + (CASE_LABELS[kind] || kind))
  const config = clone(entry.default_config)
  delete config.total // The server computes this after every parameter edit.
  // A new full-load point follows rated_current. Imported explicit currents stay explicit.
  for (const point of config.load_points || []) if (point[0] === '满载' && point[1] === config.rated_current) point[1] = 'rated'
  return { type: 'test_case', case_type: kind, config, label: entry.label || CASE_LABELS[kind], on_failure: 'abort' }
}

export const FIELD_LABELS = Object.freeze({
  config: '测试参数', scope: '示波器', ch_map: '探头位置 / 通道', ac_groups: 'AC工况（V / Hz / 备注）', vf_groups: 'AC工况（组号 / V / Hz）',
  ac_v: 'AC电压 (V)', ac_f: 'AC频率 (Hz)', use_pd: '启用PD诱骗', fast_charge_protocol: '快充协议', rated_current: '额定电流 (A)', pd_v_list: 'PD电压 (V)',
  load_points: '负载点（标签 / A；rated 表示满载）', screenshot: '保存截图', scope_channel: '主测量通道',
  vout: '输出电压 CH', vds: 'Vds CH', pvds: '原边Vds CH', svds: '副边Vds CH', svgs: '副边Vgs CH', cs: 'CS CH',
  vout_scale: '输出电压 (V/div)', vds_scale: 'Vds (V/div)', vout_coupling: '输出电压耦合', vds_coupling: 'Vds耦合',
  pvds_scale: '原边Vds档位（V/div；空=自动）', svds_scale: '副边Vds档位（V/div；空=自动）', svgs_scale: '副边Vgs档位（V/div；空=自动）',
  vout_bandwidth: '输出电压带宽', vds_bandwidth: 'Vds带宽', scale: '档位 (V/div)', attn: '探头衰减 (×)', timebase: '时基 (s/div)',
  coupling: '耦合', bandwidth: '带宽', trigger: '触发模式', trigger_source: '触发源 CH', trigger_edge: '触发沿', trigger_level: '触发电平 (V)',
  max_current: '最大电流 (A)', step_current: '电流步进 (A)', step_wait: '每点等待 (s)', dropout_threshold: '掉电阈值 (V)',
})
export function fieldLabel(key) { return FIELD_LABELS[key] || key }
export function fieldChoices(key) {
  if (key === 'fast_charge_protocol') return ['pd']
  if (key.endsWith('coupling')) return ['DC', 'AC', 'GND']
  if (key.endsWith('bandwidth')) return ['FULL', '20M']
  if (key === 'trigger') return ['AUTO', 'NORM', 'SINGLE', 'STOP']
  if (key === 'trigger_edge') return ['RISE', 'FALL']
  return null
}
export function arrayItemDefault(key, rows = []) {
  if (key === 'load_points') return ['负载点', 0]
  if (key === 'vf_groups') {
    // Legacy [v, f] rows are assigned their one-based position by the server.
    const used = new Set(rows.map((row, index) => Array.isArray(row) && row.length >= 3 ? Number(row[0]) : index + 1))
    let slot = 1; while (used.has(slot)) slot++
    return [slot, 230, 50]
  }
  if (key === 'ac_groups') return [230, 50, '']
  if (key === 'pd_v_list') return [20, 5, 9, 12, 15, 28, 36, 48].find(value => !rows.includes(value)) ?? 20
  return ''
}

export function arrayColumnLabel(key, column, row = []) {
  if (key === 'vf_groups' && row.length === 2) return ['电压 (V)', '频率 (Hz)'][column] || String(column + 1)
  const titles = { load_points: ['标签', '电流 (A / rated)'], vf_groups: ['组号', '电压 (V)', '频率 (Hz)'], ac_groups: ['电压 (V)', '频率 (Hz)', '备注'] }
  return titles[key]?.[column] || String(column + 1)
}
/** Derived aliases remain consistent; all other imported settings are preserved. */
export function synchronizeCaseConfig(kind, config) {
  const map = config.scope?.ch_map
  if (map) {
    config.scope_channel = map.cs ?? map.vds ?? config.scope_channel ?? 1
    if (kind === 'zvs') config.scope.channels = ['pvds', 'svds', 'svgs'].map(key => map[key])
  }
  if (config.use_pd === true && (!Array.isArray(config.pd_v_list) || config.pd_v_list.every(value => value == null))) config.pd_v_list = [20]
}

export function requestedCase(value) {
  const kind = canonicalTestType(Array.isArray(value) ? value[0] : value)
  return CASE_TYPES.includes(kind) ? kind : ''
}
