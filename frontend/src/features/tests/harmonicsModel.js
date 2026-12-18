import { recordOrderNumber } from './recordOrder.js'

export const HARMONICS_PD_VOLTAGES = Object.freeze([5, 9, 12, 15, 20, 28, 36, 48])
export const HARMONICS_PD_MAX_CURRENT = 5
export const HARMONICS_LIMITS = Object.freeze({
  ac_v: [1, 300, '输入电压', 'V'],
  ac_f: [45, 65, '输入频率', 'Hz'],
  current_a: [0.001, 30, '负载电流', 'A'],
})

export function harmonicsConfig(form) {
  const config = { protocol: form.protocol }
  if (!['adapter', 'pd'].includes(config.protocol)) return { error: '请选择有效的测试模式' }
  for (const [field, [min, high, label, unit]] of Object.entries(HARMONICS_LIMITS)) {
    const max = field === 'current_a' && config.protocol === 'pd' ? HARMONICS_PD_MAX_CURRENT : high
    const value = recordOrderNumber(form[field])
    if (value == null || value < min || value > max) {
      return { error: `请填写 ${min}–${max} ${unit} 范围内的${label}` }
    }
    config[field] = value
  }
  if (config.protocol === 'pd') {
    const voltage = recordOrderNumber(form.voltage)
    if (!HARMONICS_PD_VOLTAGES.includes(voltage)) return { error: '请选择有效的 PD 固定档位' }
    config.voltage = voltage
  }
  return { config }
}

export function harmonicRows(harmonics = []) {
  const measured = new Map(harmonics.map(row => [recordOrderNumber(row?.order), row]))
  return Array.from({ length: 40 }, (_, index) => {
    const order = index + 1
    const row = measured.get(order)
    return {
      order,
      current_a: recordOrderNumber(row?.current_a),
      percent_fundamental: recordOrderNumber(row?.percent_fundamental),
    }
  })
}
