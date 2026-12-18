import { efficiencyNumber } from '../efficiencyPresentation.js'

export const ENERGY_TEST_TYPE = 'energy_efficiency'
export const ENERGY_CONFIG_KEY = 'config_energy_efficiency'
const REMOVED_ENERGY_STANDARD = 'eu_2019_1782'
const STANDARD_TIMING_OPTIONS = [
  'use_warmup', 'use_stability_observation', 'use_long_integration', 'use_long_no_load_integration',
]

function energyTimingOptions(rapidMode) {
  return Object.fromEntries(STANDARD_TIMING_OPTIONS.map(key => [key, !rapidMode]))
}

export function selectableEnergyStandards(standards) {
  return standards.filter(standard => standard.id !== REMOVED_ENERGY_STANDARD
    && standard.id !== 'doe_level_vi' && standard.selectable !== false)
}
export function energyDefaults() {
  return { rapidMode: false, product: {
    category: 'external_power_supply', output_type: 'fixed', rated_output_voltage: 12,
    rated_output_current: 3.5, use_case: 'general', measurement_point: 'cable_end', usb_pd_eligible: null, output_cable_supplied: true,
    regulatory_category: 'pending_confirmation', rated_power_w: 60, ports: [{ id: 'port1', rated_voltage_v: 20, rated_current_a: 3, output_type: 'adjustable' }, { id: 'port2', rated_voltage_v: 20, rated_current_a: 3, output_type: 'adjustable' }],
    output_combinations: [{ id: 'c1', ports: [{ port_id: 'port1', voltage_v: 20, current_a: 1.5 }, { port_id: 'port2', voltage_v: 20, current_a: 1.5 }] }],
    output_profiles: [{ voltage: 5, current: 3 }, { voltage: 9, current: 3 },
      { voltage: 12, current: 3 }, { voltage: 15, current: 3 }, { voltage: 20, current: 2.25 }],
  } }
}

/** Persist only this form's public inputs, never the ordinary efficiency form. */
export function decodeEnergyConfiguration(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null
  if (value.test_type && value.test_type !== ENERGY_TEST_TYPE) return null
  if (value.test_profile && value.test_profile !== ENERGY_TEST_TYPE) return null
  if (!value.product || typeof value.product !== 'object' || Array.isArray(value.product)) return null
  const defaults = energyDefaults(), source = value.product
  const product = { ...defaults.product }
  for (const key of Object.keys(product)) if (key in source && key !== 'output_profiles') product[key] = source[key]
  if (Array.isArray(source.ports)) product.ports = source.ports.map(row => ({ ...row, ...(Array.isArray(row.output_profiles) ? { output_profiles: row.output_profiles.map(profile => ({ ...profile })) } : {}) }))
  if (Array.isArray(source.output_combinations)) product.output_combinations = source.output_combinations.map(row => ({ ...row, ports: (row.ports || []).map(port => ({ ...port })) }))
  product.output_cable_supplied = source.output_cable_supplied ?? true
  if (Array.isArray(source.output_profiles)) {
    if (source.output_profiles.some(row => row?.enabled !== undefined && typeof row.enabled !== 'boolean')) return null
    product.output_profiles = source.output_profiles.slice(0, 16).map(row => ({ voltage: row?.voltage, current: row?.current,
      ...(row?.enabled !== undefined ? { enabled: row.enabled } : {}), ...(row?.custom === true ? { custom: true } : {}) }))
  }
  // Only a previous full opt-out maps to rapid mode. Mixed older settings use standard timing.
  return { product, rapidMode: value.rapidMode === true || STANDARD_TIMING_OPTIONS.every(key => value[key] === false) }
}

export function captureEnergyConfiguration(form) {
  return { test_profile: ENERGY_TEST_TYPE, ...energyTimingOptions(form.rapidMode),
    product: { ...form.product, output_profiles: form.product.output_profiles.map(row => ({ ...row })) } }
}

/** The server generates AC conditions, load points and standard-specific PD ratings. */
export function buildEnergyRequest(form, standardIds) {
  if (!Array.isArray(standardIds) || !standardIds.length || standardIds.some(id => typeof id !== 'string' || !id) || new Set(standardIds).size !== standardIds.length) throw new Error('能效标准列表无效，请重新加载')
  const source = form.product
  if (source.category !== 'external_power_supply') throw new Error('当前只支持外置电源，内置或其他类型尚未支持')
  if (source.use_case !== 'general') throw new Error('此产品用途尚未支持自动判定，请确认适用范围后使用普通效率测试')
  if (!['cable_end', 'usb_receptacle', 'board'].includes(source.measurement_point)) throw new Error('请选择测量位置')
  if (![null, true, false].includes(source.usb_pd_eligible)) throw new Error('请确认 USB-PD 测试定义适用性')
  const outputCableSupplied = source.output_cable_supplied ?? true
  if (typeof outputCableSupplied !== 'boolean') throw new Error('请选择厂家是否随附输出线缆')
  const positive = (value, label) => {
    const number = efficiencyNumber(value)
    if (number === null || number <= 0) throw new Error(label + '必须为大于 0 的数值')
    return number
  }
  const product = { category: source.category, output_type: source.output_type, use_case: source.use_case,
    measurement_point: source.measurement_point, usb_pd_eligible: source.usb_pd_eligible, output_cable_supplied: outputCableSupplied }
  if (source.output_type === 'fixed') {
    product.rated_output_voltage = positive(source.rated_output_voltage, '额定输出电压')
    product.rated_output_current = positive(source.rated_output_current, '额定输出电流')
  } else if (source.output_type === 'adjustable') {
    if (!Array.isArray(source.output_profiles) || source.output_profiles.length > 16
      || source.output_profiles.some(row => row?.enabled !== undefined && typeof row.enabled !== 'boolean')) throw new Error('PD 档位设置无效')
    const enabled = source.output_profiles.filter(row => row?.enabled !== false)
    if (enabled.length < 2 || enabled.length > 8) throw new Error('请勾选 2–8 个完整铭牌档位')
    product.output_profiles = enabled.map(row => ({ voltage: positive(row.voltage, 'PD 档位电压'), current: positive(row.current, 'PD 档位额定电流') }))
    if (new Set(product.output_profiles.map(row => row.voltage)).size !== product.output_profiles.length) throw new Error('PD 档位电压不能重复')
  } else if (source.output_type === 'multiport') {
    product.regulatory_category = source.regulatory_category || 'pending_confirmation'
    product.rated_power_w = positive(source.rated_power_w, '整机额定功率')
    if (!Array.isArray(source.ports) || source.ports.length < 2 || source.ports.length > 4) throw new Error('请配置 2–4 个端口')
    product.ports = source.ports.map(port => {
      const result = { id: port.id, rated_voltage_v: positive(port.rated_voltage_v, '端口额定电压'), rated_current_a: positive(port.rated_current_a, '端口额定电流'), output_type: port.output_type }
      if (port.measurement_point) result.measurement_point = port.measurement_point
      if (typeof port.output_cable_supplied === 'boolean') result.output_cable_supplied = port.output_cable_supplied
      if (Array.isArray(port.output_profiles) && port.output_profiles.length) {
        result.output_profiles = port.output_profiles.map(row => ({ voltage: positive(row.voltage, '档位电压'), current: positive(row.current, '档位电流') }))
        if (new Set(result.output_profiles.map(row => row.voltage)).size !== result.output_profiles.length) throw new Error('端口档位电压不能重复')
      }
      return result
    })
    if (new Set(product.ports.map(port => port.id)).size !== product.ports.length) throw new Error('端口不能重复')
    if (!Array.isArray(source.output_combinations) || !source.output_combinations.length) throw new Error('请添加输出组合')
    product.output_combinations = source.output_combinations.map(combo => {
      if (!combo.id || !Array.isArray(combo.ports) || !combo.ports.length) throw new Error('输出组合不能为空')
      const ports = combo.ports.map(row => {
        const port = product.ports.find(item => item.id === row.port_id)
        const voltage_v = positive(row.voltage_v, '组合电压'), current_a = positive(row.current_a, '组合电流')
        if (!port || voltage_v > port.rated_voltage_v || current_a > port.rated_current_a) throw new Error('组合端口超出额定值或不存在')
        return { port_id: row.port_id, voltage_v, current_a }
      })
      if (new Set(ports.map(row => row.port_id)).size !== ports.length) throw new Error('组合端口不能重复')
      return { id: combo.id, ports }
    })
    if (new Set(product.output_combinations.map(row => row.id)).size !== product.output_combinations.length) throw new Error('组合名称不能重复')
  } else throw new Error('请选择输出类型')
  return { test_profile: ENERGY_TEST_TYPE, standard_ids: [...standardIds], product,
    ...energyTimingOptions(form.rapidMode), warmup_min_time: 1800,
    use_integ: true, use_pm_integ: false,
    integ_wait: 30, pm_integ_s: 10, fast_mode: false }
}

export const ENERGY_STATUS = Object.freeze({ pass: '所测门限通过', fail: '未达到门限', incomplete: '待补测', not_applicable: '不适用', reported: '已记录（无门限）' })
export function assessmentStatus(assessment) {
  const status = assessment?.threshold_status
  if (!['pass', 'fail', 'incomplete', 'not_applicable'].includes(status)) return 'incomplete'
  // A malformed or incomplete response can never turn the entire report green.
  if (status === 'pass') {
    const checks = Array.isArray(assessment.checks) ? assessment.checks
      : (Array.isArray(assessment.groups) ? assessment.groups : []).flatMap(group => Array.isArray(group?.checks) ? group.checks : [])
    if (!checks.length || checks.some(check => !['pass', 'reported', 'not_applicable'].includes(check?.status)) ||
      assessment.missing_points?.length || assessment.invalid_records?.length) return 'incomplete'
    if (checks.every(check => check.status === 'not_applicable')) return 'not_applicable'
    if (!checks.some(check => check.status === 'pass')) return 'incomplete'
  }
  return status
}
export function energyStatusLabel(status) { return ENERGY_STATUS[status] || ENERGY_STATUS.incomplete }
export function energyPointStandards(point, plan) {
  const catalogue = plan?.standards || (plan?.standard ? [plan.standard] : [])
  return (point?.standard_ids || plan?.standard_ids || []).map(id => {
    const name = catalogue.find(standard => standard.id === id)?.name || id
    return name.replace(/（.*$/, '')
  })
}
export function energyPointMeasurements(point) {
  if (isEnergyNoLoadRecord(point)) return '空载输入功率'
  const label = point.load_percent === 10 ? '轻载效率' : '工作效率'
  return point.required_measurements?.includes('power_factor')
    ? label + '、PF ≥ ' + energyFormat(point.power_factor_min, 3) : label
}
export function energyFormat(value, digits = 2) {
  const number = efficiencyNumber(value)
  return number === null ? '—' : number.toFixed(digits)
}
export function energyCheckLimit(check) {
  if (efficiencyNumber(check.limit) === null) return '—'
  const sign = { '>=': '≥', '<=': '≤', '>': '>', '<': '<', 'min': '≥', 'max': '≤' }[check.comparison] || ''
  return sign + ' ' + energyFormat(check.limit, check.unit === 'W' ? 3 : 2) + (check.unit || '')
}

export function isEnergyNoLoadRecord(record) { return record?.measurement_kind === 'no_load' }
export function energyUsesCcRelease(record) {
  return record?.checkpoint_kind === 'energy_no_load_cc_release'
    || record?.no_load_connection?.checkpoint_kind === 'energy_no_load_cc_release'
    || record?.no_load_connection?.state === 'cc_released_verified'
}
export function energyOutputLabel(record) {
  if (!isEnergyNoLoadRecord(record)) return energyFormat(record?.plan_point?.voltage ?? record?.pd_v ?? record?.voltage ?? record?.rated_voltage)
  if (energyUsesCcRelease(record)) return 'CC 释放'
  if (record?.requires_manual_detach === true || record?.no_load_connection?.source === 'operator_checkpoint') return '断开输出'
  return '空载'
}
export function energyKmSample(sample) {
  if (!sample) return '—'
  if (sample.status !== 'measured') return '不可用'
  const voltage = efficiencyNumber(sample.voltage_v)
  return voltage === null ? '不可用' : voltage.toFixed(3) + ' V'
}
export function energyKmObservation(record) {
  if (!isEnergyNoLoadRecord(record) || !record?.km003c_observation) return '—'
  const data = record.km003c_observation
  return [data.before_disconnect, data.before, data.after].map(energyKmSample).join(' / ')
}
export function energyRecordStatus(record) {
  if (record?.error_reason) return record.error_reason
  if (record?.measurement_status === 'failed') return '测量失败'
  if (!isEnergyNoLoadRecord(record)) return '已记录'
  const connection = record.no_load_connection
  if (connection?.state === 'cc_released_verified') return 'CC 核验通过 · 空载 Pin 已记录'
  if (connection?.state === 'load_off_acknowledged' && connection.output_off_ack === true && connection.current_zero_ack === true) return '负载已关闭 · 空载 Pin 已记录'
  return '空载 Pin 已记录'
}
