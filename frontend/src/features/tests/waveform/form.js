
import { measurementNumber } from './model.js'
import { collectMeasurementSettings, OCP_SETTING_FIELDS } from './request.js'
import { restoreProtocolRatedPowers } from '../../../utils/protocolPower.js'

/** WaveformTest: form. Dependencies are page refs and explicit callbacks. */
export function createWaveformTestForm(state) {
  const { vfGroups, testMode, fastChargeProtocol, usePd, ratedCurrent, ocpPdRows, ocpQcRows, ufcsVoltage, ufcsRated, pdVoltages, loadPointEmpty, loadPointFull, screenshotEnabled, scopeChannel, shortScopeCh1, shortScopeCh1Scale, shortScopeCh1Coupling, shortScopeCh1Bandwidth, shortScopeCh2, shortScopeCh2Scale, shortScopeCh2Coupling, shortScopeCh2Bandwidth, shortScopeTimebase, shortScopeTriggerSource, shortScopeTriggerEdge, shortScopeTriggerLevel, testType, cfg, isSingleVFTest } = state
  const snapshots = Object.fromEntries(Object.entries(state).filter(([key, reference]) => !['testType', 'cfg', 'isSingleVFTest'].includes(key) && reference && typeof reference === 'object' && 'value' in reference))
  const clone = value => JSON.parse(JSON.stringify(value))
  function restorePowers(params) {
    if (!state.protocolRatedPowers) return
    const source = params.form_state || {}
    state.protocolRatedPowers.value = restoreProtocolRatedPowers({ protocol: fastChargeProtocol.value,
      legacyPower: source.pdRatedPower ?? params.pd_rated_power, powers: params.protocol_rated_powers ?? source.protocolRatedPowers,
      tables: { pd: ocpPdRows.value, qc: ocpQcRows.value }, current: state.protocolRatedPowers.value })
  }
  function applyWaveformParams(params) {
    if (params.form_state && typeof params.form_state === 'object' && !Array.isArray(params.form_state)) {
      for (const [key, reference] of Object.entries(snapshots)) {
        if (!Object.hasOwn(params.form_state, key)) continue
        const value = params.form_state[key]
        if (Array.isArray(reference.value) && (!Array.isArray(value) || value.length > 1000 || value.some(row => !row || typeof row !== 'object' || Array.isArray(row)))) throw new Error(`备份表单 ${key} 包含无效行`)
        if (typeof reference.value === 'boolean' && typeof value !== 'boolean') throw new Error(`备份表单 ${key} 必须为布尔值`)
        if (reference.value && !Array.isArray(reference.value) && typeof reference.value === 'object' && (!value || typeof value !== 'object' || Array.isArray(value))) throw new Error(`备份表单 ${key} 必须为对象`)
      }
      for (const [key, reference] of Object.entries(snapshots)) if (Object.hasOwn(params.form_state, key)) reference.value = clone(params.form_state[key])
      if (state.thresholdAuto && !Object.hasOwn(params.form_state, 'thresholdAuto') && Object.hasOwn(params.form_state.ocpSettings || {}, 'ocp_threshold_pct')) state.thresholdAuto.value = false
      restorePowers(params)
      return
    }
    if (Array.isArray(params.vf_groups)) {
      vfGroups.value.forEach(group => { group.enabled = false })
      // 修复: 按组号(首位)对应槽位覆盖, 不再整体替换 — 远端只勾选 1 组时
      // 本端固定 6 组结构不被裁剪, 且不会把位置当槽号导致电压串位 (同 Ripple 回归#1)
      params.vf_groups.forEach((g) => {
        const arr = Array.isArray(g) ? g : [g]
        let idx = -1, v = 0, f = 50
        if (arr.length >= 3) {
          // [idx, v, f] 格式 (本页 collectVFGroups 发布)
          idx = measurementNumber(arr[0]); v = measurementNumber(arr[1]); f = measurementNumber(arr[2])
        } else if (arr.length === 2) {
          // [v, f] 格式: 回填到第一个未启用槽位
          v = measurementNumber(arr[0]); f = measurementNumber(arr[1])
          const t = vfGroups.value.findIndex(g => !g.enabled)
          if (t >= 0) idx = t + 1
        }
        if (Number.isInteger(idx) && idx >= 1 && idx <= vfGroups.value.length && v !== null && v >= 0 && f !== null) {
          vfGroups.value[idx - 1] = { enabled: true, v, f }
        }
      })
    }
    if (params.test_mode === 'adapter' || params.test_mode === 'pd') testMode.value = params.test_mode
    if (['pd', 'qc', 'ufcs'].includes(params.fast_charge_protocol)) fastChargeProtocol.value = params.fast_charge_protocol
    if (typeof params.use_pd === 'boolean') usePd.value = params.use_pd
    if (measurementNumber(params.rated_current) > 0) ratedCurrent.value = measurementNumber(params.rated_current)
    const pdList = Array.isArray(params.pd_v_list) ? params.pd_v_list : []
    const ratedMap = params.rated_map && typeof params.rated_map === 'object' ? params.rated_map : null
    if (ratedMap && Object.keys(ratedMap).length) {
      // OCP 快充: 勾选电压 + rated_map 回填各协议表 (仅 OCP 页显示, 其他页无 UI 影响)
      const rows = fastChargeProtocol.value === 'pd' ? ocpPdRows.value : fastChargeProtocol.value === 'qc' ? ocpQcRows.value : []
      rows.forEach(r => {
        r.checked = pdList.includes(r.v)
        if (measurementNumber(ratedMap[String(r.v)]) !== null) r.rated = measurementNumber(ratedMap[String(r.v)])
      })
      if (fastChargeProtocol.value === 'ufcs' && pdList.length) {
        if (measurementNumber(pdList[0]) !== null) ufcsVoltage.value = measurementNumber(pdList[0]) * 1000
        if (measurementNumber(ratedMap[String(pdList[0])]) !== null) ufcsRated.value = measurementNumber(ratedMap[String(pdList[0])])
      }
    } else if (pdList.length) {
      // 非 OCP 测试: 勾选 PD 电压
      pdVoltages.value.forEach(r => { r.checked = pdList.includes(r.v) })
    }
    // 修复168: 备份参数回填补充 (后端归档的请求体字段)
    // 兼容 OCP 后端配置仅含 use_pd (无 test_mode) 的情况
    if (!params.test_mode && typeof params.use_pd === 'boolean') {
      testMode.value = params.use_pd ? 'pd' : 'adapter'
    }
    if (Array.isArray(params.load_points)) {
      loadPointEmpty.value = params.load_points.some(p => p?.[1] === 'empty' || measurementNumber(p?.[1]) === 0 || /空/.test(String(p?.[0])))
      loadPointFull.value = params.load_points.some(p => p?.[1] === 'rated' || measurementNumber(p?.[1]) > 0)
    }
    if (typeof params.screenshot === 'boolean') screenshotEnabled.value = params.screenshot
    if (measurementNumber(params.scope_channel) > 0) scopeChannel.value = measurementNumber(params.scope_channel)
    const sc = params.scope
    if (sc && typeof sc === 'object') {
      // 短路双通道示波器配置 (后端归档 scope dict)
      const chMap = sc.ch_map || {}
      if (chMap.vout != null) shortScopeCh1.value = measurementNumber(chMap.vout)
      if (sc.vout_scale != null) shortScopeCh1Scale.value = measurementNumber(sc.vout_scale)
      if (sc.vout_coupling) shortScopeCh1Coupling.value = String(sc.vout_coupling)
      if (sc.vout_bandwidth) shortScopeCh1Bandwidth.value = String(sc.vout_bandwidth)
      if (chMap.vds != null) shortScopeCh2.value = measurementNumber(chMap.vds)
      if (sc.vds_scale != null) shortScopeCh2Scale.value = measurementNumber(sc.vds_scale)
      if (sc.vds_coupling) shortScopeCh2Coupling.value = String(sc.vds_coupling)
      if (sc.vds_bandwidth) shortScopeCh2Bandwidth.value = String(sc.vds_bandwidth)
      if (sc.timebase != null) shortScopeTimebase.value = measurementNumber(sc.timebase)
      if (sc.trigger_source != null) shortScopeTriggerSource.value = measurementNumber(sc.trigger_source)
      if (sc.trigger_edge) shortScopeTriggerEdge.value = String(sc.trigger_edge)
      if (sc.trigger_level != null) shortScopeTriggerLevel.value = measurementNumber(sc.trigger_level)
    }
    if (state.ocpSettings) for (const key of Object.keys(state.ocpSettings.value)) if (Object.hasOwn(params, key)) state.ocpSettings.value[key] = params[key]
    if (state.thresholdAuto && Object.hasOwn(params, 'ocp_threshold_pct')) state.thresholdAuto.value = false
    restorePowers(params)
  }
  
  function collectWaveformParams() {
    const p = { test_type: testType.value, vf_groups: collectVFGroups() }
    if (cfg.value.configKey === 'ocp') {
      if (state.protocolRatedPowers) { p.protocol_rated_powers = clone(state.protocolRatedPowers.value); p.pd_rated_power = state.pdRatedPower.value }
      Object.assign(p, collectMeasurementSettings(state.ocpSettings?.value, OCP_SETTING_FIELDS))
      p.test_mode = testMode.value
      p.use_pd = testMode.value === 'pd'
      if (testMode.value === 'pd') {
        p.fast_charge_protocol = fastChargeProtocol.value
        if (fastChargeProtocol.value === 'ufcs') {
          const uv = measurementNumber(ufcsVoltage.value) === null ? null : measurementNumber(ufcsVoltage.value) / 1000
          p.pd_v_list = [uv]
          p.rated_map = { [uv]: ufcsRated.value }
        } else {
          const rows = (fastChargeProtocol.value === 'qc' ? ocpQcRows.value : ocpPdRows.value)
            .filter(r => r.checked)
          p.pd_v_list = rows.map(r => r.v)
          p.rated_map = {}
          rows.forEach(r => { p.rated_map[r.v] = r.rated })
        }
      } else {
        p.rated_current = ratedCurrent.value
      }
    } else {
      p.use_pd = usePd.value
      p.rated_current = ratedCurrent.value
      p.pd_v_list = collectPDVoltages()
    }
    return p
  }
  
  function collectVFGroups() {
    const groups = []
    vfGroups.value.forEach((g, i) => {
      if (g.enabled) groups.push([i + 1, g.v, g.f])
    })
    return groups
  }
  
  function collectLoadPoints() {
    if (testType.value === 'cs') return [['满载', 'rated']]
    const pts = []
    if (loadPointEmpty.value) pts.push(['空载', 'empty'])
    if (loadPointFull.value) pts.push(['满载', 'rated'])
    return pts
  }
  
  function getFirstEnabledAC() {
    if (isSingleVFTest.value) return { v: 264, f: 50 }
    const g = vfGroups.value.find(g => g.enabled)
    return g ? { v: g.v, f: g.f } : { v: 264, f: 50 }
  }
  
  function collectPDVoltages() {
    if (!usePd.value) return [null]
    return pdVoltages.value.filter(p => p.checked).map(p => p.v)
  }
  
  function collectBackupFormState() {
    const p = collectWaveformParams()
    if (cfg.value.hasShortScope) {
      p.scope = {
        ch_map: { vout: shortScopeCh1.value, vds: shortScopeCh2.value },
        vout_scale: shortScopeCh1Scale.value, vout_coupling: shortScopeCh1Coupling.value,
        vout_bandwidth: shortScopeCh1Bandwidth.value,
        vds_scale: shortScopeCh2Scale.value, vds_coupling: shortScopeCh2Coupling.value,
        vds_bandwidth: shortScopeCh2Bandwidth.value,
        timebase: shortScopeTimebase.value, trigger_source: shortScopeTriggerSource.value,
        trigger_edge: shortScopeTriggerEdge.value, trigger_level: shortScopeTriggerLevel.value,
      }
    } else if (cfg.value.hasScope) {
      p.scope_channel = scopeChannel.value
    }
    if (cfg.value.hasLoadPoints) {
      p.load_points = collectLoadPoints()
    }
    if (cfg.value.hasScreenshot) p.screenshot = screenshotEnabled.value
    p.form_state = Object.fromEntries(Object.entries(snapshots).map(([key, reference]) => [key, clone(reference.value)]))
    return p
  }
  

  return { applyWaveformParams, collectWaveformParams, collectVFGroups, collectLoadPoints, getFirstEnabledAC, collectPDVoltages, collectBackupFormState }
}
