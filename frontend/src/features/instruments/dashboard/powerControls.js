import { ref, computed } from 'vue';
/** power Controls responsibility with explicit per-page ports. */
export function createPowerControls(context) {
  const acV = ref(0);
  const acF = ref(60);
  const acMeas = ref({
    v: null,
    i: null,
    p: null
  });
  const acOutputOn = ref(false);
  async function acApply() {
    try {
      await context.post('/api/ac/apply', {
        v: acV.value,
        f: acF.value
      });
    } catch (e) {/* ignore */}
  }
  async function acOn() {
    try {
      await context.post('/api/ac/on', {});
      acOutputOn.value = true;
    } catch (e) {}
  }
  async function acOff() {
    try {
      await context.post('/api/ac/off', {});
      acOutputOn.value = false;
    } catch (e) {}
  }
  // ==================== 电子负载 ====================
  const loadMode = ref('CC');
  const loadValue = ref(0);
  const loadMeas = ref({
    v: null,
    i: null,
    p: null
  });
  const loadUnits = {
    CC: 'A',
    CV: 'V',
    CR: 'Ω',
    CW: 'W'
  };
  const loadUnit = computed(() => loadUnits[loadMode.value] || '');
  const loadOutputOn = ref(false);
  const dynLow = ref(0.5);
  const dynHigh = ref(2.0);
  const dynFreq = ref(100);
  const dynDuty = ref(50);
  const dynExpanded = ref(false);
  function setLoadMode(m) {
    loadMode.value = m;
  }
  async function loadSet() {
    try {
      await context.post('/api/load/mode', {
        mode: loadMode.value,
        value: loadValue.value
      });
    } catch (e) {}
  }
  async function loadOn() {
    try {
      await context.post('/api/load/on', {});
      loadOutputOn.value = true;
    } catch (e) {}
  }
  async function loadOff() {
    try {
      await context.post('/api/load/off', {});
      loadOutputOn.value = false;
    } catch (e) {}
  }
  async function loadDynamic() {
    try {
      await context.post('/api/load/dynamic', {
        low_a: dynLow.value,
        high_a: dynHigh.value,
        freq: dynFreq.value,
        duty: dynDuty.value
      });
    } catch (e) {}
  }
  async function loadStopDynamic() {
    try {
      await context.post('/api/load/stop_dynamic', {});
    } catch (e) {}
  }
  // ==================== 万用表 ====================

  return {
    acV,
    acF,
    acMeas,
    acOutputOn,
    acApply,
    acOn,
    acOff,
    loadMode,
    loadValue,
    loadMeas,
    loadUnits,
    loadUnit,
    loadOutputOn,
    dynLow,
    dynHigh,
    dynFreq,
    dynDuty,
    dynExpanded,
    setLoadMode,
    loadSet,
    loadOn,
    loadOff,
    loadDynamic,
    loadStopDynamic
  };
}
