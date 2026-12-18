import { ref, computed, nextTick } from 'vue';
/** pd Presentation responsibility with explicit per-page ports. */
export function createPdPresentation(context) {
  const outMV = ref(null);
  const outMA = ref(null);
  const contractMA = ref(null);
  const contractCurText = computed(() => contractMA.value === null ? '' : (contractMA.value / 1000).toFixed(3) + ' A');
  const logEl = ref(null);
  const logEntries = ref([]);
  const MAX_LOG = 50;
  const emBadge = computed(() => {
    if (context.em.value === 2) return 'EPR 模式 (50V5A)';
    if (context.em.value === 1) return 'SPR 模式 (20V5A)';
    return '';
  });
  const emBadgeClass = computed(() => {
    if (context.em.value === 2) return 'badge-epr';
    if (context.em.value === 1) return 'badge-spr';
    return '';
  });
  const maxPowerText = computed(() => {
    return context.maxPower.value ? `(最大 ${context.maxPower.value}W)` : '';
  });
  const fixedPDOS = computed(() => {
    return context.pdos.value.filter(p => p.type === 'Fixed' || p.type === 'EPR');
  });
  const ppsPDOS = computed(() => {
    return context.pdos.value.filter(p => p.type === 'PPS');
  });
  const avsPDOS = computed(() => context.pdos.value.filter(p => p.type === 'AVS'));
  const outVoltText = computed(() => {
    return outMV.value !== null ? (outMV.value / 1000).toFixed(3) + ' V' : '-- V';
  });
  const outCurText = computed(() => {
    return outMA.value !== null ? (outMA.value / 1000).toFixed(3) + ' A' : '-- A';
  });
  const outPwrText = computed(() => {
    if (outMV.value !== null && outMA.value !== null) {
      return (outMV.value * outMA.value / 1e6).toFixed(2) + ' W';
    }
    return '-- W';
  });
  // ==================== 日志 ====================
  function tmLog(msg) {
    if (!context.isSessionActive()) return;
    const ts = new Date().toLocaleTimeString('zh-CN', {
      hour12: false
    });
    logEntries.value.push({
      time: ts,
      msg
    });
    if (logEntries.value.length > MAX_LOG) {
      logEntries.value.shift();
    }
    nextTick(() => {
      if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight;
    });
  }
  function pdoTypeClass(type) {
    const map = {
      'Fixed': 'type-fixed',
      'EPR': 'type-epr',
      'PPS': 'type-pps',
      'AVS': 'type-avs'
    };
    return map[type] || '';
  }
  // ==================== PD 协商 ====================

  // ==================== 刷新状态 ====================
  async function refreshStatus(silent = false) {
    if (context.controlsDisabled.value) return;
    const r = await context.pdGet('/api/pd/status', { silent });
    if (r.ignored) return;
    if (r.ok) {
      if (!updateOutput(r.mv, r.ma)) {
        if (!silent) { context.requestError.value = '状态读取未返回有效电压、电流'; tmLog(context.requestError.value); }
      } else if (!silent) tmLog(`状态: ${outVoltText.value} / ${outCurText.value}`);
    } else if (!silent) {
      tmLog(`状态查询失败: ${r.error || ''}`);
    }
  }
  // ==================== 更新输出显示 ====================

  function updateOutput(mv, ma) {
    outMV.value = typeof mv === 'number' && Number.isFinite(mv) && mv >= 0 ? mv : null;
    outMA.value = typeof ma === 'number' && Number.isFinite(ma) && ma >= 0 ? ma : null;
    if (mv === null && ma === null) contractMA.value = null;
    return outMV.value !== null && outMA.value !== null;
  }
  function updateContract(current) { contractMA.value = typeof current === 'number' && Number.isFinite(current) && current > 0 ? current : null; }
  return {
    outMV,
    outMA,
    contractMA, contractCurText, updateContract,
    logEl,
    logEntries,
    MAX_LOG,
    emBadge,
    emBadgeClass,
    maxPowerText,
    fixedPDOS,
    ppsPDOS,
    avsPDOS,
    outVoltText,
    outCurText,
    outPwrText,
    tmLog,
    pdoTypeClass,
    updateOutput,
    refreshStatus
  };
}
