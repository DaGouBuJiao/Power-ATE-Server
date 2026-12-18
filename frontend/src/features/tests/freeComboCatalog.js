export const CATALOG = {
  ac: {
    label: 'AC电源', actions: {
      set_vf: { label: '设电压/频率', params: [{ k: 'v', label: 'V', def: 220 }, { k: 'f', label: 'Hz', def: 50 }] },
      output_on: { label: '输出ON', params: [] },
      output_off: { label: '输出OFF', params: [] },
      measure: { label: '测量', params: [] },
    }
  },
  load: {
    label: '电子负载', actions: {
      set_current: { label: '设电流', params: [{ k: 'current', label: 'A', def: 1 }] },
      set_mode: { label: '设模式', params: [{ k: 'mode', label: '模式', def: 'CC', opts: ['CC', 'CV', 'CR', 'CW'] }, { k: 'value', label: '值', def: 1 }] },
      set_voltage: { label: '设CV电压', params: [{ k: 'v', label: 'V', def: 5 }] },
      set_resistance: { label: '设CR电阻', params: [{ k: 'ohm', label: 'Ω', def: 10 }] },
      set_power: { label: '设CW功率', params: [{ k: 'w', label: 'W', def: 5 }] },
      set_slew: { label: '设斜率', params: [{ k: 'rise', label: '上升A/µs', def: 1 }, { k: 'fall', label: '下降A/µs', def: 1 }] },
      output_on: { label: '输出ON', params: [] },
      output_off: { label: '输出OFF', params: [] },
      short_on: { label: '短路ON', params: [] },
      short_off: { label: '短路OFF', params: [] },
      dynamic: { label: '动态', params: [{ k: 'low_a', label: '低A', def: 0.5 }, { k: 'high_a', label: '高A', def: 2 }, { k: 'freq', label: 'Hz', def: 100 }, { k: 'duty', label: '占空%', def: 50 }] },
      stop_dynamic: { label: '停止动态', params: [] },
      measure: { label: '测量', params: [] },
    }
  },
  dmm: { label: '万用表', actions: { measure: { label: '测电压', params: [] } } },
  pwr: {
    label: '功率计', actions: {
      measure: { label: '测量全部', params: [] },
      read_item: { label: '单项读数', params: [{ k: 'param', label: '项', def: 'pin', opts: ['pin', 'v_rms', 'i_rms', 'pf', 'thd', 'freq', 'apparent', 'reactive'] }] },
      integration_on: { label: '积分ON', params: [] },
      integration_off: { label: '积分OFF', params: [] },
    }
  },
  pd: {
    label: '快充诱骗', actions: {
      set_voltage: { label: 'PD设电压', params: [{ k: 'v', label: 'V', def: 9 }] },
      set_protocol: { label: '切协议', params: [{ k: 'protocol', label: '协议', def: 'pd', opts: ['pd', 'qc', 'ufcs'] }] },
      set_voltage_qc: { label: 'QC设电压', params: [{ k: 'v', label: 'V', def: 9 }] },
      set_voltage_qc3: { label: 'QC3设电压', params: [{ k: 'mv', label: 'mV', def: 9000 }] },
      qc3_inc: { label: 'QC3+200mV', params: [{ k: 'steps', label: '步数', def: 1 }] },
      qc3_dec: { label: 'QC3-200mV', params: [{ k: 'steps', label: '步数', def: 1 }] },
      set_voltage_fcp: { label: 'FCP设电压', params: [{ k: 'v', label: 'V', def: 9 }] },
      set_voltage_scp: { label: 'SCP设电压', params: [{ k: 'volt_mv', label: 'mV', def: 9000 }, { k: 'cur_ma', label: 'mA', def: 2000 }] },
      set_voltage_afc: { label: 'AFC设电压', params: [{ k: 'v', label: 'V', def: 9 }] },
      set_voltage_ufcs: { label: 'UFCS设电压', params: [{ k: 'pos', label: '档位', def: 0 }, { k: 'volt_mv', label: 'mV', def: 5000 }, { k: 'cur_ma', label: 'mA', def: 1000 }] },
      detect: { label: '协议检测', params: [] },
      read_status: { label: '读状态', params: [] },
    }
  },
  scope: {
    label: '示波器', actions: {
      auto_scale: { label: '自动档位', params: [{ k: 'channel', label: 'CH', def: 1 }] },
      auto_scale_fast: { label: '程序化档位(快)', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'probe_vdiv', label: '粗测V/div', def: 0.05 }] },
      setup_channel: { label: '通道设置', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'scale', label: 'V/div', def: 1 }, { k: 'offset', label: '偏移V', def: 0 }, { k: 'coupling', label: '耦合', def: 'DC', opts: ['DC', 'AC', 'GND'] }, { k: 'bandwidth', label: '带宽', def: 'FULL', opts: ['FULL', '20M'] }] },
      set_timebase: { label: '设时基', params: [{ k: 'tdiv', label: 's/div', def: 0.001 }] },
      setup_trigger: { label: '设触发', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'edge', label: '沿', def: 'rise', opts: ['rise', 'fall'] }, { k: 'level', label: '电平V', def: 1 }] },
      set_trigger_mode: { label: '切触发模式', params: [{ k: 'mode', label: '模式', def: 'AUTO', opts: ['AUTO', 'NORM', 'SINGLE', 'STOP'] }] },
      set_persistence: { label: '余辉开关', params: [{ k: 'on', label: '开', def: false, opts: [true, false] }] },
      set_attenuation: { label: '探头衰减', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'attn', label: '衰减比', def: 1 }] },
      dyn_vertical: { label: '动态垂直定位', params: [{ k: 'channel', label: 'CH', def: 3 }, { k: 'vout', label: 'Vout V', def: 0 }] },
      force_trigger: { label: '强制触发', params: [] },
      autoset: { label: '自动设置', params: [] },
      measure: { label: '测量', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'param', label: '项', def: 'vpp', opts: ['vpp', 'vmax', 'vmin', 'vavg', 'vrms', 'freq'] }] },
      screenshot: { label: '截图', params: [{ k: 'channel', label: 'CH', def: 1 }] },
      // measure_multi: 编辑态为文本 '1:vmax,2:vmax', 提交时由 serializeSteps() 转为后端契约列表 [{channel,param}]
      measure_multi: { label: '多通道测量', params: [{ k: 'channels', label: '通道x参数', def: '1:vmax,2:vmax' }] },
      arm_wait: { label: '布防等待触发', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'edge', label: '沿', def: 'rise', opts: ['rise', 'fall'] }, { k: 'level', label: '电平V', def: 1 }, { k: 'timeout', label: '超时s', def: 10 }] },
      freeze_capture: { label: '冻结截图', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'hold_s', label: '保持s', def: 5 }] },
      setup_measurements: { label: '配置动态测量(MEAS)', params: [{ k: 'channel', label: 'CH', def: 1 }] },
        setup_max_display: { label: '显示通道最大值', params: [{ k: 'channel', label: 'CH', def: 1 }] },
      add_measurement: { label: '添加测量项', params: [{ k: 'channel', label: 'CH', def: 1 }, { k: 'param', label: '项', def: 'vpp', opts: ['vpp', 'vmax', 'vmin', 'vavg', 'vrms', 'freq'] }] },
    }
  },
  temp: {
    label: '温度仪', actions: {
      read: { label: '读温度(全通道)', params: [] },
    }
  },
}

export const TYPE_LABEL = {
  action: '动作', delay: '延时', wait_until: '等待', loop: '循环',
  sweep: '扫描', wait_stable: '稳定判据', judge: '判定', recover_wait: '恢复等待', compute: '计算', record: '记录',
  sampler: '定时采样', test_case: '测试用例',
}

export function mk(type) {
  if (type === 'action') return { type: 'action', instrument: 'ac', action: 'set_vf', params: { v: 220, f: 50 }, record: false }
  if (type === 'delay') return { type: 'delay', seconds: 2 }
  if (type === 'wait_until') return { type: 'wait_until', source: 'dmm.voltage', op: '>=', target: 0, tol: 0.5, timeout: 15 }
  if (type === 'loop') return { type: 'loop', count: 2, steps: [] }
  if (type === 'sweep') return { type: 'sweep', var: 'cur', values: [0.5, 1, 1.5], steps: [] }
  if (type === 'wait_stable') return { type: 'wait_stable', source: 'load.current', window: 5, tol: 0.005, check_trend: false, timeout: 60 }
  if (type === 'judge') return { type: 'judge', source: 'load.voltage', op: '<=', target: 4.5, tol: 0.01, label: '判定' }
  if (type === 'recover_wait') return { type: 'recover_wait', source: 'load.voltage', op: '>=', target: 4.5, timeout: 30 }
  if (type === 'compute') return { type: 'compute', var: 'eff', expr: 'pout/pin*100' }
  if (type === 'record') return { type: 'record', test_type: 'ripple', fields: {} }
  if (type === 'sampler') return { type: 'sampler', test_type: 'aging', interval_s: 1, duration_s: 60, fields: {} }
  return { type: 'action', instrument: 'ac', action: 'set_vf', params: {}, record: false }
}
