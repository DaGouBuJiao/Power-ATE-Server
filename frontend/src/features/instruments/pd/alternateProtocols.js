import { ref } from 'vue';
import { pdNumber, requirePdInteger } from './pdInput.js';
/** alternate Protocols responsibility with explicit per-page ports. */
export function createAlternateProtocols(context) {
  const protocol = ref('pd');
  const protocolSwitching = ref(false);
  const protocolOptions = [{
    key: 'pd',
    label: 'PD'
  }, {
    key: 'qc',
    label: 'QC 2.0/3.0'
  }, {
    key: 'ufcs',
    label: 'UFCS'
  }, {
    key: 'fcp',
    label: 'FCP'
  }, {
    key: 'scp',
    label: 'SCP'
  }, {
    key: 'afc',
    label: 'AFC'
  }];
  const qcSelectedVoltage = ref(0);
  const qc3Voltage = ref(5000);
  const qc3Step = ref(1);
  const qcBusy = ref(false);
  const ufcsPdoList = ref([]);
  const ufcsTotalPower = ref(0);
  const ufcsPos = ref(1);
  const ufcsVolt = ref(5000);
  const ufcsCur = ref(3000);
  const ufcsBusy = ref(false);
  const fcpSelectedVoltage = ref(0);
  const fcpBusy = ref(false);
  const afcSelectedVoltage = ref(0);
  const afcBusy = ref(false);
  const scpVolt = ref(9000);
  const scpCur = ref(2000);
  const scpBusy = ref(false);
  const detecting = ref(false);
  const detectResult = ref(null);
  // ==================== 协议切换 ====================
  async function syncProtocol(silent = false) {
    if (context.controlsDisabled.value) return;
    const r = await context.pdGet('/api/pd/protocol', { silent: silent === true });
    if (r.ignored) return;
    if (r && r.protocol) {
      protocol.value = r.protocol;
      context.tmLog(`当前协议: ${r.protocol.toUpperCase()}`);
    }
  }
  async function switchProtocol(key) {
    if (context.controlsDisabled.value || protocolSwitching.value || protocol.value === key) return;
    if (!protocolOptions.some(option => option.key === key)) return;
    context.cancelSlider();
    protocolSwitching.value = true;
    const prev = protocol.value;
    protocol.value = key;
    context.tmLog(`切换协议: ${prev.toUpperCase()} → ${key.toUpperCase()}`);
    const r = await context.pdPost('/api/pd/protocol', {
      protocol: key
    });
    protocolSwitching.value = false;
    if (r.ignored) return;
    if (!r.ok) {
      protocol.value = prev;
      context.tmLog(`协议切换失败: ${r.error || ''}`);
    } else {
      context.tmLog(`协议切换成功: ${key.toUpperCase()}`);
      context.updateOutput(null, null);
      // 清除旧协议的输出状态
      if (key === 'ufcs') {
        ufcsGetPdo();
      }
    }
  }
  // ==================== QC 2.0/3.0 ====================

  async function qcRequest(v) {
    if (context.controlsDisabled.value) return;
    if (![5, 9, 12, 20].includes(pdNumber(v))) { context.requestError.value = 'QC2.0 电压仅支持 5/9/12/20V'; return; }
    qcBusy.value = true;
    qcSelectedVoltage.value = v;
    context.tmLog(`QC2.0 请求 ${v}V...`);
    const r = await context.pdPost('/api/qc/request', {
      voltage: v
    });
    qcBusy.value = false;
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog(`QC2.0 成功: ${v}V (实际 ${r.actual_mv || 0}mV)`);
      context.refreshStatus();
    } else {
      context.tmLog(`QC2.0 失败: ${r.error || ''}`);
      qcSelectedVoltage.value = 0;
    }
  }
  async function qc3Set() {
    if (context.controlsDisabled.value) return;
    const voltage = requirePdInteger(context, qc3Voltage.value, 3600, 20000, 'QC3.0 电压(mV)', 200);
    if (voltage === null) return;
    qcBusy.value = true;
    context.tmLog(`QC3.0 设置 ${qc3Voltage.value}mV...`);
    const r = await context.pdPost('/api/qc3/set', {
      voltage_mv: voltage
    });
    qcBusy.value = false;
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog(`QC3.0 设置成功 (实际 ${r.actual_mv || 0}mV)`);
      context.refreshStatus();
    } else {
      context.tmLog(`QC3.0 设置失败: ${r.error || ''}`);
    }
  }
  async function qc3StepApi(action, label, step) {
    if (context.controlsDisabled.value) return;
    step = requirePdInteger(context, step, 1, 100, 'QC3.0 步数');
    if (step === null) return;
    qcBusy.value = true;
    context.tmLog(`QC3.0 ${label} ${step} 步...`);
    const r = await context.pdPost(`/api/qc3/${action}`, {
      step
    });
    qcBusy.value = false;
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog(`QC3.0 ${label}成功 (实际 ${r.actual_mv || 0}mV)`);
      context.refreshStatus();
    } else {
      context.tmLog(`QC3.0 ${label}失败: ${r.error || ''}`);
    }
  }
  function qc3Inc(step) {
    return qc3StepApi('inc', '递增', step);
  }
  function qc3Dec(step) {
    return qc3StepApi('dec', '递减', step);
  }
  // ==================== UFCS ====================

  async function ufcsGetPdo() {
    if (context.controlsDisabled.value) return;
    ufcsBusy.value = true;
    context.tmLog('读取 UFCS PDO...');
    const r = await context.pdGet('/api/ufcs/pdo');
    ufcsBusy.value = false;
    if (r.ignored) return;
    if (r.ok) {
      ufcsPdoList.value = Array.isArray(r.pdo) ? r.pdo : [];
      ufcsTotalPower.value = r.total_power || 0;
      context.tmLog(`UFCS PDO: ${ufcsPdoList.value.length} 条, 总功率 ${ufcsTotalPower.value}W`);
      if (ufcsPdoList.value.length > 0) {
        selectUfcsPdo(ufcsPdoList.value[0]);
      }
    } else {
      context.tmLog(`UFCS PDO 读取失败: ${r.error || ''}`);
    }
  }
  function selectUfcsPdo(pdo) {
    if (!pdo || context.controlsDisabled.value) return;
    const voltage = pdNumber(pdo.voltage_max ?? pdo.voltage), current = pdNumber(pdo.current);
    if (voltage === null || current === null || voltage <= 0 || current <= 0) { context.requestError.value = '当前 UFCS 档位电压或电流无效，请重新读取 PDO'; return; }
    ufcsPos.value = pdo.pos;
    ufcsVolt.value = Math.round(voltage * 1000);
    ufcsCur.value = Math.round(current * 1000);
  }
  async function ufcsRequest() {
    if (context.controlsDisabled.value) return;
    const pos = requirePdInteger(context, ufcsPos.value, 1, 255, 'UFCS PDO 位置');
    const voltage = requirePdInteger(context, ufcsVolt.value, 1, 48000, 'UFCS 电压(mV)');
    const current = requirePdInteger(context, ufcsCur.value, 1, 10000, 'UFCS 电流(mA)');
    if ([pos, voltage, current].includes(null)) return;
    ufcsBusy.value = true;
    context.tmLog(`UFCS 请求: pos=${ufcsPos.value} ${ufcsVolt.value}mV / ${ufcsCur.value}mA`);
    const r = await context.pdPost('/api/ufcs/request', {
      pos,
      volt_mv: voltage,
      cur_ma: current
    });
    ufcsBusy.value = false;
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog(`UFCS 请求成功 (实际 ${r.actual_mv || 0}mV)`);
      context.refreshStatus();
    } else {
      context.tmLog(`UFCS 请求失败: ${r.error || ''}`);
    }
  }
  // ==================== FCP/AFC ====================

  async function fcpAfcRequest(proto, v) {
    if (context.controlsDisabled.value || !['fcp', 'afc'].includes(proto)) return;
    if (![5, 9, 12].includes(pdNumber(v))) { context.requestError.value = `${proto.toUpperCase()} 电压仅支持 5/9/12V`; return; }
    const busyRef = proto === 'fcp' ? fcpBusy : afcBusy;
    const selRef = proto === 'fcp' ? fcpSelectedVoltage : afcSelectedVoltage;
    busyRef.value = true;
    selRef.value = v;
    context.tmLog(`${proto.toUpperCase()} 请求 ${v}V...`);
    const r = await context.pdPost(`/api/${proto}/request`, {
      voltage: v
    });
    busyRef.value = false;
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog(`${proto.toUpperCase()} 成功: ${r.voltage}V`);
      context.refreshStatus();
    } else {
      context.tmLog(`${proto.toUpperCase()} 失败: ${r.error || '未知错误'}`);
      if (r.raw) context.tmLog(`设备响应: ${r.raw}`);
      selRef.value = 0;
    }
  }
  // ==================== SCP ====================

  async function scpRequest() {
    if (context.controlsDisabled.value) return;
    const voltage = requirePdInteger(context, scpVolt.value, 1, 20000, 'SCP 电压(mV)');
    const current = requirePdInteger(context, scpCur.value, 1, 10000, 'SCP 电流(mA)');
    if ([voltage, current].includes(null)) return;
    scpBusy.value = true;
    context.tmLog(`SCP 请求: ${scpVolt.value}mV / ${scpCur.value}mA`);
    const r = await context.pdPost('/api/scp/request', {
      volt_mv: voltage,
      cur_ma: current
    });
    scpBusy.value = false;
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog(`SCP 成功: ${r.volt_mv}mV / ${r.cur_ma}mA`);
      context.refreshStatus();
    } else {
      context.tmLog(`SCP 失败: ${r.error || '未知错误'}`);
      if (r.raw) context.tmLog(`设备响应: ${r.raw}`);
    }
  }
  // ==================== 自动检测 ====================

  async function detectProtocols() {
    if (context.controlsDisabled.value) return;
    context.cancelSlider();
    detecting.value = true;
    detectResult.value = null;
    context.tmLog('开始自动检测协议 (约30-60秒)...');
    const r = await context.pdPost('/api/pd/detect', {});
    detecting.value = false;
    if (r.ignored) return;
    if (r.ok) {
      detectResult.value = r;
      detectResult.value = { ...r, protocols: Array.isArray(r.protocols) ? r.protocols : [] };
      context.tmLog(`检测完成: 支持 ${detectResult.value.protocols.join(', ')}`);
    } else {
      context.tmLog(`检测失败: ${r.error}`);
    }
  }
  // ==================== 快捷键 Alt+Shift+T ====================

  return {
    protocol,
    protocolSwitching,
    protocolOptions,
    qcSelectedVoltage,
    qc3Voltage,
    qc3Step,
    qcBusy,
    ufcsPdoList,
    ufcsTotalPower,
    ufcsPos,
    ufcsVolt,
    ufcsCur,
    ufcsBusy,
    fcpSelectedVoltage,
    fcpBusy,
    afcSelectedVoltage,
    afcBusy,
    scpVolt,
    scpCur,
    scpBusy,
    detecting,
    detectResult,
    syncProtocol,
    switchProtocol,
    qcRequest,
    qc3Set,
    qc3StepApi,
    qc3Inc,
    qc3Dec,
    ufcsGetPdo,
    selectUfcsPdo,
    ufcsRequest,
    fcpAfcRequest,
    scpRequest,
    detectProtocols
  };
}
