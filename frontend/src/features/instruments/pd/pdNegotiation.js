import { computed, ref } from 'vue';
import { pdNumber, requirePdInteger } from './pdInput.js';
/** pd Negotiation responsibility with explicit per-page ports. */
export function createPdNegotiation(context) {
  let disposed = false;
  const pdos = ref([]);
  const em = ref(0);
  const negotiating = ref(false);
  const negotiateStatus = ref('');
  const negotiateStatusColor = ref('var(--text-muted)');
  const maxPower = ref(0);
  const selectedPPSPos = ref('');
  const sliderMV = ref(9000);
  const sliderMin = ref(3300);
  const sliderMax = ref(50000);
  const curMA = ref(5000);
  const selectedAVSPos = ref(''), avsMV = ref(15000), avsMA = ref(3000);
  const avsPDO = computed(() => pdos.value.find(p => p.type === 'AVS' && Number(p.pos) === Number(selectedAVSPos.value)));
  const avsMin = computed(() => Math.round((pdNumber(avsPDO.value?.vmin) || 0) * 1000));
  const avsMax = computed(() => Math.round((pdNumber(avsPDO.value?.vmax) || 0) * 1000));
  const avsMaxMA = computed(() => Math.min(5000, Math.round((pdNumber(avsPDO.value?.imax) || 0) * 1000)));
  const voltSlider = ref(null);
  let sliderTimer = null;
  // ==================== PD 协商 ====================
  async function negotiate(targetEm) {
    if (disposed || context.controlsDisabled.value) return;
    negotiating.value = true;
    const label = targetEm === 2 ? 'EPR' : 'SPR';
    negotiateStatus.value = `正在 PD 协商 (${label}模式, 约 1~2 秒)...`;
    negotiateStatusColor.value = 'var(--warning)';
    context.tmLog(`开始 PD 协商 (em=${targetEm} ${label}模式)...`);
    const r = await context.pdPost('/api/pd/negotiate', {
      em: targetEm
    });
    negotiating.value = false;
    if (r.ignored) return;
    if (r.ok) {
      pdos.value = Array.isArray(r.pdos) ? r.pdos : [];
      em.value = r.em || targetEm;
      maxPower.value = r.max_power || 0;
      negotiateStatus.value = `协商成功, 读取到 ${pdos.value.length} 个 PDO (em=${em.value})`;
      negotiateStatusColor.value = 'var(--success)';
      context.tmLog(`PD 协商成功, 获取 ${pdos.value.length} 个 PDO, 最大功率 ${maxPower.value}W, em=${em.value}`);
      // 默认选第一个 PPS
      initPPSSelect(false);
      initAVSSelect();
    } else {
      negotiateStatus.value = `协商失败: ${r.error || ''}`;
      negotiateStatusColor.value = 'var(--danger)';
      context.tmLog(`PD 协商失败: ${r.error || ''}`);
    }
  }
  // ==================== 读取 PDO ====================

  async function readPDO(silent = false) {
    if (disposed || context.controlsDisabled.value) return;
    negotiateStatus.value = '读取 PDO...';
    negotiateStatusColor.value = 'var(--warning)';
    const r = await context.pdGet('/api/pd/pdo', { silent: silent === true });
    if (r.ignored) return;
    if (r.ok) {
      pdos.value = Array.isArray(r.pdos) ? r.pdos : [];
      maxPower.value = r.max_power || 0;
      negotiateStatus.value = `已读取 ${pdos.value.length} 个 PDO`;
      negotiateStatusColor.value = 'var(--success)';
      context.tmLog(`读取 PDO: ${pdos.value.length} 个`);
      // 修复: 页面加载自动读 PDO 时只回填选择不自动诱骗 —
      // 原链路 readPDO→initPPSSelect→onPPSSelect→onSliderInput→applyVoltage
      // 会在用户零操作时 POST /api/pd/request 改动被测电源电压 (前端#1)
      initPPSSelect(false);
      initAVSSelect();
    } else {
      negotiateStatus.value = `读取失败: ${r.error || ''}`;
      negotiateStatusColor.value = 'var(--danger)';
      context.tmLog(`读取 PDO 失败: ${r.error || ''}`);
    }
  }
  // ==================== 初始化 PPS 选择 ====================

  function initPPSSelect(autoApply = true) {
    if (context.ppsPDOS.value.length > 0) {
      selectedPPSPos.value = String(context.ppsPDOS.value[0].pos);
      onPPSSelect(autoApply);
    } else {
      selectedPPSPos.value = '';
    }
  }
  // ==================== PPS 档位选择变化 ====================

  function onPPSSelect(autoApply = true) {
    if (!selectedPPSPos.value) return;
    const pos = Number(selectedPPSPos.value);
    const pdo = pdos.value.find(p => Number(p.pos) === pos);
    if (!pdo) return;
    sliderMin.value = Math.round(pdo.vmin * 1000);
    sliderMax.value = Math.round(pdo.vmax * 1000);
    sliderMV.value = Math.round(pdo.vmin * 1000);
    // 更新电流上限为 PDO 满载电流
    curMA.value = Math.round(pdo.imax * 1000);
    if (autoApply) onSliderInput();
  }
  function initAVSSelect() {
    if (!avsPDO.value) selectedAVSPos.value = String(context.avsPDOS.value[0]?.pos || '');
    onAVSSelect();
  }
  function onAVSSelect() {
    if (!avsPDO.value) return;
    avsMV.value = avsMin.value;
    avsMA.value = avsMaxMA.value;
  }
  async function applyAVS() {
    if (disposed || context.controlsDisabled.value) return;
    if (context.capabilities.value?.avs_request !== true || !avsPDO.value) {
      context.requestError.value = context.capabilityReasons.value.avs_request || '当前无可用 AVS 档位，请先检测 EPR 协议'; return;
    }
    const pos = requirePdInteger(context, selectedAVSPos.value, 1, 255, 'AVS PDO 位置');
    const voltage = requirePdInteger(context, avsMV.value, avsMin.value, avsMax.value, 'AVS 电压(mV)');
    const current = requirePdInteger(context, avsMA.value, 1, avsMaxMA.value, 'AVS 电流(mA)');
    if ([pos, voltage, current].includes(null)) return;
    context.tmLog(`AVS 请求 #${pos}: ${voltage}mV / ${current}mA`);
    const result = await context.pdPost('/api/pd/request', { pos, volt_mv: voltage, cur_ma: current, pdo_type: 'AVS' });
    handleRequestResult(result, em.value, false);
  }
  // ==================== 滑条变化 (防抖自动诱骗) ====================

  function onSliderInput() {
    if (disposed || context.controlsDisabled.value) return;
    // 防抖: 停止滑动 500ms 后自动诱骗
    if (sliderTimer) context.clearTimeout(sliderTimer);
    sliderTimer = context.setTimeout(() => applyVoltage(true), 500);
  }
  // ==================== 诱骗固定电压档位 ====================

  async function applyFixed(pdo) {
    if (!pdo || disposed || context.controlsDisabled.value) return;
    // Fixed/EPR 始终用 PDO 声明的满载电流 (imax)
    const imax = pdNumber(pdo.imax), voltage = pdNumber(pdo.vmin);
    if (imax === null || voltage === null || imax <= 0 || voltage <= 0) { context.requestError.value = '当前 PDO 电压或电流无效，请刷新档位'; return; }
    const pos = requirePdInteger(context, pdo.pos, 1, 255, 'PDO 位置');
    if (pos === null) return;
    const imax_ma = requirePdInteger(context, Math.round(imax * 1000), 1, 5000, 'PDO 电流(mA)');
    if (imax_ma === null) return;
    const cur_ma = imax_ma;
    // 更新显示为当前 Fixed PDO 电流
    curMA.value = imax_ma;
    context.tmLog(`诱骗 Fixed #${pos} ${voltage.toFixed(1)}V / ${cur_ma}mA${voltage > 20 ? ' (EPR)' : ''}`);
    const prevEm = em.value;
    const r = await context.pdPost('/api/pd/request', {
      pos,
      cur_ma: cur_ma,
      vmin_mv: Math.round(voltage * 1000)
    });
    handleRequestResult(r, prevEm, false);
  }
  // ==================== 诱骗 PPS 电压 ====================

  async function applyVoltage(silent) {
    if (disposed || context.controlsDisabled.value) return;
    if (!selectedPPSPos.value) {
      if (!silent) context.tmLog('请先选择 PPS 档位');
      return;
    }
    const pos = requirePdInteger(context, selectedPPSPos.value, 1, 255, 'PDO 位置');
    const volt_mv = requirePdInteger(context, sliderMV.value, sliderMin.value, sliderMax.value, 'PPS 电压(mV)');
    const cur_ma = requirePdInteger(context, curMA.value, 1, 5000, 'PPS 电流(mA)');
    if ([pos, volt_mv, cur_ma].includes(null)) return;
    if (!silent) context.tmLog(`诱骗 PPS #${pos} ${(volt_mv / 1000).toFixed(3)}V / ${cur_ma}mA`);
    const prevEm = em.value;
    const r = await context.pdPost('/api/pd/request', {
      pos: pos,
      volt_mv: volt_mv,
      cur_ma: cur_ma,
      ...(context.enableOperationIds === true ? { pdo_type: 'PPS' } : {})
    });
    handleRequestResult(r, prevEm, silent);
  }
  // ==================== 重置 PD ====================

  async function resetPD() {
    if (disposed || context.controlsDisabled.value) return;
    cancelSlider();
    context.tmLog('重置 PD 模块...');
    const r = await context.pdPost('/api/pd/reset', {});
    if (r.ignored) return;
    if (r.ok) {
      context.tmLog('PD 已重置');
      pdos.value = [];
      em.value = 0;
      maxPower.value = 0;
      selectedPPSPos.value = '';
      selectedAVSPos.value = '';
      context.updateOutput(null, null);
      negotiateStatus.value = '已重置, 需重新协商';
      negotiateStatusColor.value = 'var(--text-muted)';
    } else {
      context.tmLog(`PD 重置失败: ${r.error || ''}`);
    }
  }
  // ==================== 刷新状态 ====================

  function handleRequestResult(r, prevEm, silent) {
    if (disposed || r.ignored) return;
    if (r.ok) {
      const validReadback = context.updateOutput(r.mv, r.ma);
      context.updateContract(r.contract_ma);
      if (r.em) {
        em.value = r.em;
      }
      if (!validReadback) {
        context.requestError.value = '请求已受理，但输出回读无效；请刷新状态，勿重复发送电压请求';
        context.tmLog(context.requestError.value);
      } else if (!silent) context.tmLog(`诱骗成功: ${context.outVoltText.value} / ${context.outCurText.value} (em=${r.em || em.value})`);
      if (r.em && r.em !== prevEm) {
        context.tmLog(`检测到 em 切换 (${prevEm}→${r.em}), 重新拉取 PDO 列表...`);
        readPDO();
      }
    } else {
      context.tmLog(`诱骗失败: ${r.error || '服务器未提供原因'}`);
    }
  }
  // ==================== 协议切换 ====================
  function cancelSlider() {
    if (sliderTimer) context.clearTimeout(sliderTimer);
    sliderTimer = null;
  }
  function dispose() { disposed = true; cancelSlider(); }
  return {
    pdos,
    em,
    negotiating,
    negotiateStatus,
    negotiateStatusColor,
    maxPower,
    selectedPPSPos,
    sliderMV,
    sliderMin,
    sliderMax,
    curMA,
    selectedAVSPos, avsMV, avsMA, avsMin, avsMax, avsMaxMA, onAVSSelect, applyAVS,
    voltSlider,
    negotiate,
    readPDO,
    initPPSSelect,
    onPPSSelect,
    onSliderInput,
    applyFixed,
    applyVoltage,
    cancelSlider,
    resetPD,
    handleRequestResult,
    get sliderTimer() {
      return sliderTimer;
    },
    set sliderTimer(value) {
      sliderTimer = value;
    },
    dispose
  };
}
