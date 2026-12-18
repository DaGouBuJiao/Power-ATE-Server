/** dashboard Configuration responsibility with explicit per-page ports. */
export function createDashboardConfiguration(context) {
  // 连续失败后暂停轮询时长, 到期自动恢复 (修复50)

  // ==================== 配置持久化 (localStorage) ====================
  function saveConfig() {
    try {
      context.localStorage.setItem('config_dashboard', JSON.stringify({
        acV: context.acV.value,
        acF: context.acF.value,
        loadMode: context.loadMode.value,
        loadValue: context.loadValue.value,
        dynLow: context.dynLow.value,
        dynHigh: context.dynHigh.value,
        dynFreq: context.dynFreq.value,
        dynDuty: context.dynDuty.value,
        pdProtocol: context.pdProtocol.value,
        qc3Voltage: context.qc3Voltage.value,
        ufcsPos: context.ufcsPos.value,
        ufcsVolt: context.ufcsVolt.value,
        ufcsCur: context.ufcsCur.value,
        autoRefresh: context.autoRefresh.value,
        refreshInterval: context.refreshInterval.value,
        refreshIntervalVersion: context.INTERVAL_VERSION
      }));
    } catch (e) {/* localStorage 不可用时忽略 */}
  }
  function loadConfig() {
    try {
      const raw = context.localStorage.getItem('config_dashboard');
      if (!raw) return;
      const c = JSON.parse(raw);
      if (c.acV != null) context.acV.value = c.acV;
      if (c.acF != null) context.acF.value = c.acF;
      if (c.loadMode) context.loadMode.value = c.loadMode;
      if (c.loadValue != null) context.loadValue.value = c.loadValue;
      if (c.dynLow != null) context.dynLow.value = c.dynLow;
      if (c.dynHigh != null) context.dynHigh.value = c.dynHigh;
      if (c.dynFreq != null) context.dynFreq.value = c.dynFreq;
      if (c.dynDuty != null) context.dynDuty.value = c.dynDuty;
      if (c.pdProtocol) context.pdProtocol.value = c.pdProtocol;
      if (c.qc3Voltage != null) context.qc3Voltage.value = c.qc3Voltage;
      if (c.ufcsPos != null) context.ufcsPos.value = c.ufcsPos;
      if (c.ufcsVolt != null) context.ufcsVolt.value = c.ufcsVolt;
      if (c.ufcsCur != null) context.ufcsCur.value = c.ufcsCur;
      if (c.autoRefresh != null) context.autoRefresh.value = c.autoRefresh;
      if (c.refreshInterval != null && c.refreshIntervalVersion === context.INTERVAL_VERSION) {
        // 值域校验 (修复54: 档位改 500ms/1s/2s/5s, 旧版本缓存作废换自适应默认)
        if ([500, 1000, 2000, 5000].includes(c.refreshInterval)) {
          context.refreshInterval.value = c.refreshInterval;
        } else {
          context.refreshInterval.value = context.DEFAULT_REFRESH_MS;
        }
      } else {
        context.refreshInterval.value = context.DEFAULT_REFRESH_MS;
      }
    } catch (e) {/* 解析失败忽略, 用默认值 */}
  }
  // 配置变化自动保存(无需每个输入加 @change)

  return {
    saveConfig,
    loadConfig
  };
}
