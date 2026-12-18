import { _num } from './model.js'
import { validateMeasurementSettings } from '../waveform/request.js'

export const AGING_SETTING_FIELDS = [
  { key: 'interval_sec', label: '温度采样间隔', unit: 's', default: 1, min: .2, max: 60, step: .1 },
  { key: 'load_watchdog_n', label: '连续负载异常上限', unit: '拍', default: 60, min: 0, max: 3600, integer: true, hint: '0 表示禁用累计异常停机' },
  { key: 'load_verify_timeout', label: '负载核验超时', unit: 's', default: 10, min: 1, max: 60, step: 1 },
  { key: 'load_tolerance_pct', label: '负载容差', unit: '%', default: 10, min: 1, max: 30, step: 1 },
  { key: 'missing_sample_limit', label: '连续缺测上限', unit: '次', default: 5, min: 1, max: 60, integer: true },
  { key: 'cool_temp_c', label: '严格冷却温度', unit: '°C', default: 35, min: -50, max: 150, step: 1 },
  { key: 'cool_hold_sec', label: '低温持续保持', unit: 's', default: 600, min: 0, max: 3600, step: 1 },
  { key: 'cool_max_sec', label: '严格冷却上限', unit: 's', default: 3600, min: 1, max: 86400, step: 1 },
  { key: 'cool_sec', label: '简单冷却时长', unit: 's', default: 900, min: 1, max: 86400, step: 1 },
  { key: 'measurement_timeout_s', label: '测量超时', unit: 's', default: 12, min: 2, max: 60, step: 1 },
  { key: 'sample_interval_s', label: '负载验证采样间隔', unit: 's', default: .2, min: .05, max: 2, step: .05 },
  { key: 'max_retries', label: '温度仪重连次数', unit: '次', default: 3, min: 1, max: 5, integer: true },
]

const SIMPLE_COOLING_KEYS = new Set(['cool_sec'])
const STRICT_COOLING_KEYS = new Set(['cool_temp_c', 'cool_hold_sec', 'cool_max_sec'])
const COOLING_KEYS = new Set([...SIMPLE_COOLING_KEYS, ...STRICT_COOLING_KEYS])

/** Hidden settings from inactive cooling modes are archived, never executed. */
export function agingSettingFields(enabled, mode) {
  const selected = enabled ? (mode === 'strict' ? STRICT_COOLING_KEYS : SIMPLE_COOLING_KEYS) : new Set()
  return AGING_SETTING_FIELDS.filter(field => !COOLING_KEYS.has(field.key) || selected.has(field.key))
}

/** Older disabled-cooling snapshots used zero as a sentinel, not a zero-second wait. */
export function restoreAgingSettings(settings = {}) {
  const restored = { ...Object.fromEntries(AGING_SETTING_FIELDS.map(field => [field.key, field.default])), ...settings }
  if (_num(restored.cool_sec) === 0) restored.cool_sec = 900
  return restored
}

/** Pure request construction: preserves current form values and protocol units. */
export function buildAgingRequest({ dur, vf, pdVList, cur, pdCurrentsMap }, state) {
const config = {
    channel_names: state.channelNames.map((n, i) => (n || '').trim() || ('CH' + (i + 1))),
    channel_enabled: state.channelEnabled.slice(),
    duration_sec: dur,
    cool_enabled: state.coolEnabled,
    cool_mode: state.coolMode,
    vf_groups: vf,
    pd_v_list: pdVList,
    currents: cur,
    pd_currents: pdCurrentsMap,
    use_pd: state.usePD,
    fast_charge_protocol: state.fastChargeProtocol,
  }
  return config
}

/** Validate every selected value before a task can clear the current record set. */
export function validateAgingParams(params) {
  const fail = error => ({ error })
  if (params._validation_error) return fail(params._validation_error)
  const duration = _num(params.duration_sec)
  if (duration === null || duration < 60 || duration > 86400) return fail('每点测试时长须在 60 秒至 24 小时之间')
  if (!Array.isArray(params.channel_enabled) || params.channel_enabled.length !== 8 || params.channel_enabled.some(value => typeof value !== 'boolean') || !params.channel_enabled.some(Boolean)) return fail('请至少启用一个温度通道，通道使能须为布尔值')
  if (!Array.isArray(params.vf_groups)) return fail('AC 电压 / 频率配置无效')
  const groups = []
  for (const group of params.vf_groups) {
    const index = _num(group?.[0]), voltage = _num(group?.[1]), frequency = _num(group?.[2])
    if (!Number.isInteger(index) || index < 1 || index > 6 || voltage === null || voltage < 0 || voltage > 300 || frequency === null || frequency < 45 || frequency > 65) return fail(`第${group?.[0] ?? '?'}组 AC 配置无效：电压须0~300V，频率须45~65Hz`)
    groups.push([index, voltage, frequency])
  }
  const currents = values => Array.isArray(values) && values.length > 0 && values.length <= 1000 && values.every(value => { const number = _num(value); return number !== null && number >= 0 && number <= 30 })
  if (typeof params.use_pd !== 'boolean') return fail('测试模式无效')
  const result = { ...params, duration_sec: Math.round(duration), vf_groups: groups }
  delete result._validation_error
  delete result.sample_count
  if (!groups.length) {
    if (params.use_pd) return fail('纯温度老化测试请关闭快充模式，或勾选至少一组 AC 配置')
    result.currents = []; result.pd_v_list = []; result.pd_currents = {}
  } else if (params.use_pd) {
    if (!['pd', 'qc', 'ufcs'].includes(params.fast_charge_protocol)) return fail('快充协议无效')
    if (!Array.isArray(params.pd_v_list) || !params.pd_v_list.length) return fail('快充模式：请至少选择一个电压')
    result.pd_v_list = []
    result.pd_currents = {}
    result.pd_groups = []
    for (const [index, value] of params.pd_v_list.entries()) {
      const voltage = _num(value)
      if (voltage === null || (params.fast_charge_protocol === 'ufcs' ? voltage < 3 || voltage > 20 : voltage < 5 || voltage > 48) || (params.fast_charge_protocol === 'qc' && ![5, 9, 12, 20].includes(voltage))) return fail('快充电压无效，请核对协议档位和电压单位')
      const group = params.pd_groups?.[index]
      const values = group ? group.currents : params.pd_currents?.[String(value)]
      if (!currents(values)) return fail(`${voltage}V 电流点无效：请选择0~30A内的有效电流`)
      result.pd_v_list.push(voltage); result.pd_currents[String(voltage)] = values.map(_num)
      if (group) result.pd_groups.push({ ...group, v: voltage, currents: values.map(_num) })
    }
    result.currents = result.pd_groups.length ? result.pd_groups.flatMap(group => group.currents) : Object.values(result.pd_currents).flat()
    if (!result.pd_groups.length) delete result.pd_groups
  } else {
    if (!currents(params.currents)) return fail('适配器电流点无效：请选择0~30A内的有效电流，最多1000点')
    result.currents = params.currents.map(_num)
    result.pd_v_list = [null]; result.pd_currents = {}
  }
  if (typeof params.cool_enabled !== 'boolean' || (params.cool_enabled && !['simple', 'strict'].includes(params.cool_mode))) return fail('点间冷却配置无效')
  result.cool_mode = ['simple', 'strict'].includes(params.cool_mode) ? params.cool_mode : 'simple'
  for (const key of COOLING_KEYS) delete result[key]
  const settings = validateMeasurementSettings(params, agingSettingFields(params.cool_enabled, result.cool_mode))
  if (settings.error) return settings
  if (settings.config.load_verify_timeout <= settings.config.sample_interval_s) return fail('负载核验超时须大于负载验证采样间隔，以完成两次独立读数')
  Object.assign(result, settings.config)
  const points = groups.length ? groups.length * (result.use_pd ? (result.pd_groups?.length ? result.pd_groups.reduce((sum, group) => sum + group.currents.length, 0) : Object.values(result.pd_currents).reduce((sum, values) => sum + values.length, 0)) : result.currents.length) : 1
  if (points > 10000) return fail('老化工况总数不能超过10000点')
  return { config: result }
}

export function agingPlan(params) {
  const result = validateAgingParams(params)
  if (result.error) return { error: result.error, points: 0, duration: null }
  const config = result.config
  const loadPoints = config.use_pd ? (config.pd_groups?.length ? config.pd_groups.reduce((sum, group) => sum + group.currents.length, 0) : config.pd_v_list.reduce((sum, voltage) => sum + config.pd_currents[String(voltage)].length, 0)) : config.currents.length
  const points = config.vf_groups.length ? config.vf_groups.length * loadPoints : 1
  return { points, duration: points * config.duration_sec, channels: config.channel_enabled.filter(Boolean).length }
}
