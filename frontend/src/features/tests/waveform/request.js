import { measurementNumber } from './model.js'

export const OCP_SETTING_FIELDS = [
  { key: 'coarse_step', label: '粗扫步进', unit: 'A', default: .1, min: .001, max: 5, step: .01 },
  { key: 'fine_step', label: '精扫步进', unit: 'A', default: .01, min: .001, max: 1, step: .001 },
  { key: 'ocp_threshold_pct', label: '电压跌落阈值', unit: '%', default: 20, min: 1, max: 99, step: 1 },
  { key: 'step_wait', label: '步进等待', unit: 's', default: 1, min: .05, max: 10, step: .05 },
  { key: 'recover_timeout', label: '恢复超时', unit: 's', default: 15, min: 1, max: 120, step: 1 },
  { key: 'settle_time', label: '初始稳定等待', unit: 's', default: 2, min: 0, max: 30, step: .1 },
  { key: 'voltage_samples', label: '每步电压样本', unit: '个', default: 3, min: 1, max: 7, integer: true },
  { key: 'confirm_count', label: '独立恢复确认', unit: '次', default: 2, min: 1, max: 5, integer: true },
  { key: 'max_scan_steps', label: '扫描步数上限', unit: '步', default: 500, min: 10, max: 5000, integer: true },
  { key: 'measurement_timeout_s', label: '单次测量超时', unit: 's', default: 12, min: 2, max: 60, step: 1 },
  { key: 'sample_interval_s', label: '测量间隔', unit: 's', default: .2, min: .05, max: 2, step: .05 },
  { key: 'max_retries', label: '测量尝试上限', unit: '次', default: 3, min: 1, max: 5, integer: true },
]

export const ocpProtocolThreshold = (mode, protocol) => mode === 'pd' && ['qc', 'ufcs'].includes(protocol) ? 80 : 20

/** Only executable knobs are published; obsolete snapshot values remain archived. */
export function collectMeasurementSettings(settings, fields) {
  return Object.fromEntries(fields.filter(field => settings && Object.hasOwn(settings, field.key)).map(field => [field.key, settings[field.key]]))
}

export function validateMeasurementSettings(settings, fields) {
  const config = {}
  for (const field of fields) {
    const value = measurementNumber(settings && Object.hasOwn(settings, field.key) ? settings[field.key] : field.default)
    if (value === null || value < field.min || value > field.max || (field.integer && !Number.isInteger(value))) return { error: `${field.label}须为${field.min}~${field.max}${field.unit}${field.integer ? '的整数' : '内的有效数值'}` }
    config[field.key] = value
  }
  return { config }
}

/** Six waveform tests share form policy, while requests retain per-test scope defaults. */
export function buildWaveformRequest(t, testType, state, pdVList, groups, loadPoints, firstAC) {
  let config = {}

  if (t.configKey === 'ocp') {
    const vf = groups
    if (!vf.length) { return { error: '请勾选并填写至少一组 AC 电压/频率' } }
    const selectedGroups = []
    for (const [index, v, f] of vf) {
      const voltage = measurementNumber(v), frequency = measurementNumber(f)
      if (voltage === null || voltage < 0 || voltage > 300 || frequency === null || frequency < 45 || frequency > 65) return { error: `第${index}组 AC 配置无效：电压须0~300V，频率须45~65Hz` }
      selectedGroups.push([index, voltage, frequency])
    }
    if (!['adapter', 'pd'].includes(state.testMode)) return { error: '测试模式无效' }
    const settings = validateMeasurementSettings({ ocp_threshold_pct: ocpProtocolThreshold(state.testMode, state.fastChargeProtocol), ...state.ocpSettings }, OCP_SETTING_FIELDS)
    if (settings.error) return settings
    if (settings.config.fine_step > settings.config.coarse_step) return { error: '精扫步进不能大于粗扫步进' }
    if ((settings.config.voltage_samples - 1) * settings.config.sample_interval_s >= settings.config.measurement_timeout_s) return { error: '电压采集时限不足以完成要求的独立样本间隔' }
    config = { ...settings.config, vf_groups: selectedGroups, test_mode: state.testMode, use_pd: state.testMode === 'pd' }
    if (state.testMode === 'pd') {
      config.fast_charge_protocol = state.fastChargeProtocol
      if (!['pd', 'qc', 'ufcs'].includes(state.fastChargeProtocol)) return { error: '快充协议无效' }
      if (state.fastChargeProtocol === 'ufcs') {
        const voltage = measurementNumber(state.ufcsVoltage), rated = measurementNumber(state.ufcsRated)
        if (voltage === null || voltage < 3000 || voltage > 20000 || rated === null || rated <= 0 || rated > 30) {
          return { error: 'UFCS模式：电压须3000~20000mV，额定电流须>0且≤30A', toast: true }
        }
        const uv = voltage / 1000
        config.pd_v_list = [uv]
        config.rated_map = { [uv]: rated }
      } else {
        const rows = (state.fastChargeProtocol === 'qc' ? state.ocpQcRows : state.ocpPdRows).filter(r => r.checked)
        if (!rows.length) { return { error: '快充模式: 请勾选至少一个电压并填写额定电流', toast: true } }
        const allowed = state.fastChargeProtocol === 'qc' ? [5, 9, 12, 20] : [5, 9, 12, 15, 20, 28, 36, 48]
        if (rows.some(row => !allowed.includes(measurementNumber(row.v)) || measurementNumber(row.rated) === null || measurementNumber(row.rated) <= 0 || measurementNumber(row.rated) > 30)) return { error: '快充额定表无效：请核对协议电压，额定电流须>0且≤30A', toast: true }
        config.pd_v_list = rows.map(r => measurementNumber(r.v))
        config.rated_map = {}
        rows.forEach(r => { config.rated_map[r.v] = measurementNumber(r.rated) })
      }
    } else {
      const rated = measurementNumber(state.ratedCurrent)
      if (rated === null || rated <= 0 || rated > 30) { return { error: '适配器模式：额定电流须>0且≤30A', toast: true } }
      config.rated_current = rated
    }
  } else {
    const lp = testType === 'cs' ? [['满载', 'rated']] : loadPoints
    if (!lp.length) { return { error: '请至少选择一个负载点' } }
    const ac = firstAC
    config = {
      use_pd: state.usePd,
      rated_current: state.ratedCurrent,
      pd_v_list: pdVList,
      load_points: lp,
      ac_v: ac.v,
      ac_f: ac.f,
      screenshot: state.screenshotEnabled,
    }
    if (t.hasScope) {
      if (testType === 'vds-primary') {
        // 原边Vds: 示波器参数固定(前端不可设置) — CH4/500x差分/等效档位200V/div/DC/FULL/10ms, 削顶与触发由后端自动处理
        config.scope_channel = 4
        config.scope = {
          ch_map: { vds: 4 },
          scale: 200,
          attn: 500,
          coupling: 'DC',
          bandwidth: 'FULL',
          timebase: 0.01,
        }
      } else if (testType === 'vds-secondary') {
        // 副边Vds: 固定 CH4/10x探头/等效档位20V/div/DC/FULL/10ms, 与后端 _run_vds_test secondary 默认一致
        config.scope_channel = 4
        config.scope = {
          ch_map: { vds: 4 },
          scale: 20,
          attn: 10,
          coupling: 'DC',
          bandwidth: 'FULL',
          timebase: 0.01,
        }
      } else if (testType === 'cs') {
        config.scope_channel = state.scopeChannel
        config.scope = {
          ch_map: { cs: state.scopeChannel },
          scale: state.scopeScale,
          coupling: state.scopeCoupling,
          bandwidth: state.scopeBandwidth ?? '20M',
          timebase: state.scopeTimebase,
          trigger: state.scopeTrigger ?? 'AUTO',
        }
      } else {
        config.scope_channel = state.scopeChannel
        // 后端从 cfg['scope'] 读档位/衰减/耦合/带宽/时基 (ch_map.vds 为Vds通道); 仅传 scope_channel 会被忽略
        config.scope = {
          ch_map: { vds: state.scopeChannel },
          scale: state.scopeScale,
          attn: state.scopeAttn,
          coupling: state.scopeCoupling,
          bandwidth: state.scopeBandwidth,
          timebase: state.scopeTimebase,
        }
      }
    }
    if (t.hasShortScope) {
      config.scope_ch1 = state.shortScopeCh1
      config.scope_ch1_scale = state.shortScopeCh1Scale
      config.scope_ch1_coupling = state.shortScopeCh1Coupling
      config.scope_ch1_bandwidth = state.shortScopeCh1Bandwidth
      config.scope_ch2 = state.shortScopeCh2
      config.scope_ch2_scale = state.shortScopeCh2Scale
      config.scope_ch2_coupling = state.shortScopeCh2Coupling
      config.scope_ch2_bandwidth = state.shortScopeCh2Bandwidth
      config.scope_timebase = state.shortScopeTimebase
      config.scope_trigger_source = state.shortScopeTriggerSource
      config.scope_trigger_edge = state.shortScopeTriggerEdge
      config.scope_trigger_level = state.shortScopeTriggerLevel
    }
  }


  return { config }
}
