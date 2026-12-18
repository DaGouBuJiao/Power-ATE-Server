import { ref, computed } from 'vue';
/** auxiliary Measurements responsibility with explicit per-page ports. */
export function createAuxiliaryMeasurements(context) {
  const scopeMeas = ref(null);
  const scopeMeasLoading = ref(false);
  const scopeMeasError = ref('');
  const tempMeas = ref({});
  const tempLoading = ref(false);
  const tempError = ref('');
  const tempTime = ref('');
  const tempDisabled = computed(() => context.testRunning.value || !(context.deviceStore.devices['SHX'] && context.deviceStore.devices['SHX'].connected));
  async function tempRead() {
    tempLoading.value = true;
    tempError.value = '';
    try {
      const r = await context.get('/api/temp/read');
      if (r && r.ok) {
        const obj = {};
        (r.temps || []).forEach((t, i) => {
          obj['t' + (i + 1)] = t;
        });
        tempMeas.value = obj;
        tempTime.value = new Date().toLocaleTimeString('zh-CN', {
          hour12: false
        });
      } else {
        tempError.value = r?.error || '读取失败';
      }
    } catch (e) {
      tempError.value = '异常: ' + e.message;
    } finally {
      tempLoading.value = false;
    }
  }
  // ==================== PD 独立连接/断开 ====================

  // ==================== 示波器测量 / 截图 ====================
  async function scopeMeasure() {
    scopeMeasLoading.value = true;
    scopeMeasError.value = '';
    try {
      const r = await context.get('/api/scope/measure?channel=1');
      if (r && r.ok && r.measurements) {
        const m = r.measurements;
        scopeMeas.value = {
          vpp_mV: m.vpp != null ? m.vpp * 1000 : null,
          vrms_mV: m.vrms != null ? m.vrms * 1000 : null,
          vavg: m.vavg,
          freq: m.freq
        };
      } else {
        scopeMeasError.value = '读取失败或无信号';
      }
    } catch (e) {
      scopeMeasError.value = '异常: ' + e.message;
    } finally {
      scopeMeasLoading.value = false;
    }
  }
  function scopeScreenshot() {
    // 直接触发浏览器下载 (后端返回 BMP/PNG 二进制)
    const url = `/api/scope/screenshot?download=1&_t=${Date.now()}`;
    const a = context.document.createElement('a');
    a.href = url;
    a.download = `scope_${new Date().toISOString().replace(/[:.]/g, '-')}.png`;
    context.document.body.appendChild(a);
    a.click();
    context.document.body.removeChild(a);
  }
  // ==================== 刷新数据 ====================

  return {
    scopeMeas,
    scopeMeasLoading,
    scopeMeasError,
    tempMeas,
    tempLoading,
    tempError,
    tempTime,
    tempDisabled,
    tempRead,
    scopeMeasure,
    scopeScreenshot
  };
}
