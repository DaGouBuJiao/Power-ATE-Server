import { watch } from 'vue'
import { createParameterStorage } from '../parameterStorage.js'
import { taskErrorMessages } from '../taskModel.js'
import { efficiencyNumber as measurementNumber } from '../efficiencyPresentation.js'

/** Accept only a complete finite decimal value. Missing measurements stay missing. */
export { measurementNumber }
export const cloneParameters = value => JSON.parse(JSON.stringify(value))
export const finiteText = (value, places = 3) => {
  const number = measurementNumber(value)
  return number == null ? '--' : number.toFixed(places)
}

/** An explicit slot array replaces selection; old two-value arrays retain their positions. */
export function applyVoltageGroups(groups, values) {
  if (!Array.isArray(values)) return
  groups.forEach(group => { group.enabled = false })
  values.forEach((value, position) => {
    if (!Array.isArray(value)) return
    const slot = value.length >= 3 ? measurementNumber(value[0]) : position + 1
    const voltage = measurementNumber(value[value.length >= 3 ? 1 : 0])
    const frequency = measurementNumber(value[value.length >= 3 ? 2 : 1])
    if (!Number.isInteger(slot) || slot < 1 || slot > groups.length) return
    groups[slot - 1] = { enabled: true, v: voltage, f: frequency }
  })
}
export const collectVoltageGroups = groups => groups.flatMap((group, index) => group.enabled ? [[index + 1, group.v, group.f]] : [])
export const scopeFieldMap = { scope_scale: 'scopeScale', scope_coupling: 'scopeCoupling', scope_bandwidth: 'scopeBandwidth',
  scope_timebase: 'scopeTimebase', scope_trigger: 'scopeTrigger', scope_auto_scale: 'scopeAutoScale', settle_time: 'settleTime', screenshot: 'screenshot' }
export function collectScopeParameters(state) {
  const values = Object.fromEntries(Object.entries(scopeFieldMap).filter(([, key]) => state[key]).map(([field, key]) => [field, state[key].value]))
  if (state.scopeScale) values.scope_channel = 3
  return values
}
export function applyScopeParameters(state, params) { for (const [field, key] of Object.entries(scopeFieldMap)) if (state[key] && Object.prototype.hasOwnProperty.call(params, field)) state[key].value = params[field] }

/** Storage, peer sync and history use a complete detached form, not a compact test matrix. */
export function createWaveConfiguration({ key, state, fieldMap, form, publish, normalize = () => {}, restorePower = () => {}, storage = globalThis.localStorage, onError = () => {}, delay = 400 }) {
  let paused = 0, timer = null, disposed = false, preview = false, queuedShared = null
  const persistence = createParameterStorage(key, { storage, onError: error => onError('参数保存失败：' + error.message) })
  const savedFields = new Set()
  function capture() { return Object.fromEntries(Object.entries(fieldMap).map(([field, name]) => [field, cloneParameters(state[name].value)])) }
  function withoutPublish(callback) {
    if (timer) clearTimeout(timer)
    timer = null; paused++
    try { return callback() } finally { paused-- }
  }
  function applyLocal(value) {
    if (disposed || !value || typeof value !== 'object' || Array.isArray(value)) return
    withoutPublish(() => {
      for (const [field, name] of Object.entries(fieldMap)) {
        if (!Object.prototype.hasOwnProperty.call(value, field)) continue
        savedFields.add(field)
        // The legacy active label is migrated after the protocol and both tables.
        if (['pd_rated_power', 'protocol_rated_powers'].includes(field) && state.protocolRatedPowers) continue
        const previous = state[name].value, incoming = value[field]
        if (Array.isArray(previous)) {
          if (!Array.isArray(incoming)) continue
          if (['pd_rows', 'qc_rows', 'pd_dynamic_rows', 'qc_dynamic_rows'].includes(field)) {
            // Voltage is not identity: custom PD groups may share a voltage or change it.
            const dynamic = field.includes('dynamic')
            if (incoming.length <= 30 && incoming.every(row => row && typeof row === 'object' && !Array.isArray(row)
              && measurementNumber(row.v) != null && (dynamic
                ? Object.prototype.hasOwnProperty.call(row, 'low') && Object.prototype.hasOwnProperty.call(row, 'high')
                : Array.isArray(row.currents) && row.currents.length === 6))) {
              state[name].value = cloneParameters(incoming)
            }
            continue
          }
          previous.forEach((item, index) => {
            const next = field !== 'vf_groups' && item && typeof item === 'object' && Object.prototype.hasOwnProperty.call(item, 'v')
              ? incoming.find(row => row && measurementNumber(row.v) === measurementNumber(item.v)) : incoming[index]
            if (next == null) return
            if (item && typeof item === 'object') previous[index] = { ...item, ...cloneParameters(next) }
            else previous[index] = cloneParameters(next)
          })
        } else state[name].value = cloneParameters(incoming)
      }
      restorePower(value)
      normalize()
    })
  }
  function save() { if (!disposed && !preview) persistence.save(capture()) }
  function applyParams(params, persist = true) {
    if (disposed || !params || typeof params !== 'object') return
    withoutPublish(() => { form.apply(params); if (params.form_state || params.ui_config) applyLocal(params.form_state || params.ui_config); else restorePower(params); normalize() })
    if (persist) save()
  }
  function load() { const saved = persistence.load(); if (saved) applyLocal(saved) }
  const stopWatch = watch(Object.values(state), () => {
    if (paused || disposed || preview) return
    save()
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => { timer = null; if (!disposed && !preview) publish({ ...form.collect(), form_state: capture() }) }, delay)
  }, { deep: true, flush: 'sync' })
  function dispose() { disposed = true; stopWatch(); if (timer) clearTimeout(timer); timer = null; persistence.flush() }
  function startPreview() { if (timer) clearTimeout(timer); timer = null; preview = true }
  function finishPreview() { preview = false; if (queuedShared) { const params = queuedShared; queuedShared = null; applyParams(params) } }
  return { capture, save, load, applyLocal, applyShared: params => { if (preview) queuedShared = cloneParameters(params); else applyParams(params) }, applyBackup: params => applyParams(params, false), withoutPublish, startPreview, finishPreview,
    hasSaved: key => savedFields.has(key), dispose }
}

/** Validate every selected input rather than quietly dropping an invalid test point. */
export function samplingWindowReason(sampleCount, interval, timeout) {
  const count = measurementNumber(sampleCount), seconds = measurementNumber(interval), deadline = measurementNumber(timeout)
  if (count == null || seconds == null || deadline == null) return ''
  const minimumWindow = (count - 1) * seconds
  return minimumWindow >= deadline ? `所选样本间隔至少需要 ${finiteText(minimumWindow, 3)}s，单次测量超时必须更大；请减少样本数或采样间隔，或增加超时` : ''
}
export function validateWavePlan(snapshot, kind) {
  if (!snapshot || typeof snapshot !== 'object' || Array.isArray(snapshot)) return { error: '测试参数格式无效' }
  const options = [['sample_interval_s', '采样间隔', .05, 2, false], ['measurement_timeout_s', '单次测量超时', 2, 60, false],
    ['sample_count', '有效样本数', 1, 25, true], ['max_retries', '最大尝试次数', 1, 5, true], ['scope_scale', '垂直档位(V/div)', .0005, 10, false], ['settle_time', '工况稳定等待(s)', 0, 30, false],
    ...(snapshot.scope_timebase === null && kind === 'ripple' ? [] : [['scope_timebase', '时基(s/div)', 1e-9, 100, false]]),
    ...(kind === 'dynamic' ? [['cycles', '动态测量周期数', 1, 100, true], ['freq_hz', '动态频率(Hz)', .1, 1000, false], ['duty_pct', '占空比(%)', .1, 99.9, false]] : [])]
  const normalizedOptions = {}
  for (const [key, label, minimum, maximum, integer] of options) {
    if (snapshot[key] === undefined) continue
    const value = measurementNumber(snapshot[key])
    if (value == null || value < minimum || value > maximum || (integer && !Number.isInteger(value))) return { error: `${label}需为 ${minimum}～${maximum} 的有效${integer ? '整数' : '数值'}` }
    normalizedOptions[key] = value
  }
  if (kind === 'dynamic' && snapshot.slew_a_per_us !== undefined && snapshot.slew_a_per_us !== null) return { error: '当前驱动未实现动态斜率设置，本次不能应用变化率；请使用空值' }
  const samplingError = samplingWindowReason(normalizedOptions.sample_count ?? 1, normalizedOptions.sample_interval_s ?? .2, normalizedOptions.measurement_timeout_s ?? 12)
  if (samplingError) return { error: samplingError }
  for (const [key, label, choices] of [['scope_coupling', '耦合', ['AC', 'DC']], ['scope_bandwidth', '带宽', ['20M', '200M', 'FULL']], ['scope_trigger', '触发', ['AUTO', 'NORM', 'SINGLE']]]) {
    if (snapshot[key] !== undefined && !choices.includes(snapshot[key])) return { error: `请选择有效的示波器${label}` }
  }
  if (kind === 'dynamic' && snapshot.scope_coupling !== undefined && snapshot.scope_coupling !== 'DC') return { error: '动态测试固定使用 DC 耦合，以测量绝对 Vmax/Vmin' }
  for (const key of ['scope_auto_scale', 'screenshot', 'use_pd']) if (snapshot[key] !== undefined && typeof snapshot[key] !== 'boolean') return { error: key + '需为布尔选项' }
  const vf = snapshot.vf_groups
  if (!Array.isArray(vf) || !vf.length) return { error: '请勾选并填写至少一组 AC 电压/频率' }
  const groups = []
  for (const group of vf) {
    if (!Array.isArray(group) || group.length !== 3) return { error: 'AC 电压/频率组格式无效' }
    const [slot, voltage, frequency] = group.map(measurementNumber)
    if (!Number.isInteger(slot) || slot < 1 || slot > 6 || voltage == null || voltage < 0 || voltage > 300) return { error: `第${slot ?? '?'}组 AC 电压需为 0～300V 的有效数值，组号需为 1～6` }
    if (frequency == null || frequency < 45 || frequency > 65) return { error: `第${slot}组 AC 频率需为 45～65Hz 的有效数值` }
    groups.push([slot, voltage, frequency])
  }
  if (new Set(groups.map(group => group[0])).size !== groups.length) return { error: 'AC 组号不能重复' }
  const voltages = snapshot.pd_v_list
  if (!Array.isArray(voltages) || !voltages.length) return { error: snapshot.use_pd ? '快充模式：请勾选至少一个电压并配置电流' : '请配置至少一个电流点' }
  if (!['pd', 'qc', 'ufcs'].includes(snapshot.fast_charge_protocol)) return { error: '请选择有效的快充协议' }
  if (snapshot.scope_channel !== undefined && snapshot.scope_channel !== 3) return { error: '本测试接线固定为示波器 CH3' }
  const currents = {}, normalizedVolts = [], normalizedGroups = []
  for (const [index, rawVoltage] of voltages.entries()) {
    const group = snapshot.use_pd ? snapshot.pd_groups?.[index] : null
    const voltage = snapshot.use_pd ? measurementNumber(group ? group.v : rawVoltage) : null
    const protocol = snapshot.fast_charge_protocol
    if (snapshot.use_pd && (voltage == null || voltage < (protocol === 'ufcs' ? 3 : 5) || voltage > (protocol === 'ufcs' ? 20 : 48) || (protocol === 'qc' && ![5, 9, 12, 20].includes(voltage)))) return { error: '快充电压不是协议范围内的有效数值' }
    const values = group ? group.currents : snapshot.test_currents?.[String(rawVoltage)]
    if (!Array.isArray(values) || !values.length) return { error: `${voltage == null ? '适配器' : voltage + 'V'}：请配置至少一个电流点` }
    const parsed = values.map(measurementNumber)
    if (parsed.some(value => value == null || value < 0 || value > 30)) return { error: `${voltage == null ? '适配器' : voltage + 'V'}：所选电流需为 0～30A 的有限数值` }
    if (kind === 'dynamic' && (parsed.length !== 2 || parsed[0] >= parsed[1])) return { error: `${voltage == null ? '适配器' : voltage + 'V'}：起始电流需小于目标电流` }
    currents[String(voltage)] = parsed
    normalizedVolts.push(voltage)
    if (group) normalizedGroups.push({ ...group, v: voltage, currents: parsed })
  }
  if (!normalizedGroups.length && new Set(normalizedVolts).size !== normalizedVolts.length) return { error: '快充电压档位不能重复' }
  const config = { ...snapshot, ...normalizedOptions, vf_groups: groups, pd_v_list: normalizedVolts, test_currents: currents }
  if (normalizedGroups.length) config.pd_groups = normalizedGroups
  else delete config.pd_groups
  return { config }
}

/** Delegates admission and stop to the shared session. Rejected starts retain all old records. */
export function createWaveExecution({ kind, label, form, session, records, currentPage, discardBackup, captureParams, onReset = () => {}, isActive = () => true }) {
  async function startTest() {
    if (session.running.value || !isActive()) return false
    discardBackup()
    const plan = validateWavePlan(form.collect(), kind)
    if (plan.error) return session.rejectStart(plan.error)
    // The server owns required-instrument reconnection and admission. Cached
    // device lamps can be stale and must not prevent that single start request.
    if (captureParams) plan.config.form_state = captureParams()
    const previous = { records: records.value.slice(), page: currentPage.value }
    session.begin(); records.value = []; currentPage.value = 1; onReset()
    try {
      const response = await session.postStart(plan.config)
      if (response?.ok !== true) throw new Error(response?.error || '服务器未接受启动请求')
      if (isActive()) session.announceStart(response, label + '已启动' + (measurementNumber(response.total) != null ? ` (${response.total} 点)` : ''))
      else session.accepted(response)
      return true
    } catch (error) {
      if (isActive()) { records.value = previous.records; currentPage.value = previous.page }
      session.failStart(error)
      return false
    }
  }
  return { startTest, stopTest: () => session.stop() }
}

export function waveFailureMessages(type, store) {
  const messages = store.task.type === type ? taskErrorMessages(store.task) : []
  if (store.requestError?.type === type) messages.push(store.requestError.title + '：' + store.requestError.message)
  return [...new Set(messages)]
}
