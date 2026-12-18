/** pd Configuration responsibility with explicit per-page ports. */
export function createPdConfiguration(context) {
  // ==================== 配置持久化 (localStorage) + 多端实时同步 ====================
  // 修复144: 控制者改动表单实时发布到共享通道 (params:pdtest), 其他观察者回填同一表单。
  // applyCfg 同时被 loadConfig (本地) 与 useUISync (远端同步) 复用。
  function applyCfg(cfg) {
    if (!cfg || typeof cfg !== 'object') return;
    if (cfg.selectedPPSPos != null) context.selectedPPSPos.value = cfg.selectedPPSPos;
    if (cfg.sliderMV != null) context.sliderMV.value = cfg.sliderMV;
    if (cfg.curMA != null) context.curMA.value = cfg.curMA;
    if (cfg.selectedAVSPos != null) context.selectedAVSPos.value = cfg.selectedAVSPos;
    if (cfg.avsMV != null) context.avsMV.value = cfg.avsMV;
    if (cfg.avsMA != null) context.avsMA.value = cfg.avsMA;
    if (cfg.protocol) context.protocol.value = cfg.protocol;
    if (cfg.qc3Voltage != null) context.qc3Voltage.value = cfg.qc3Voltage;
    if (cfg.qc3Step != null) context.qc3Step.value = cfg.qc3Step;
    if (cfg.ufcsPos != null) context.ufcsPos.value = cfg.ufcsPos;
    if (cfg.ufcsVolt != null) context.ufcsVolt.value = cfg.ufcsVolt;
    if (cfg.ufcsCur != null) context.ufcsCur.value = cfg.ufcsCur;
    if (cfg.scpVolt != null) context.scpVolt.value = cfg.scpVolt;
    if (cfg.scpCur != null) context.scpCur.value = cfg.scpCur;
  }
  // 多客户端参数同步 (共享前端架构): 其他用户改动本页表单后实时跟随回填

  function saveConfig() {
    const cfg = {
      selectedPPSPos: context.selectedPPSPos.value,
      sliderMV: context.sliderMV.value,
      curMA: context.curMA.value,
      selectedAVSPos: context.selectedAVSPos.value,
      avsMV: context.avsMV.value,
      avsMA: context.avsMA.value,
      protocol: context.protocol.value,
      qc3Voltage: context.qc3Voltage.value,
      qc3Step: context.qc3Step.value,
      ufcsPos: context.ufcsPos.value,
      ufcsVolt: context.ufcsVolt.value,
      ufcsCur: context.ufcsCur.value,
      scpVolt: context.scpVolt.value,
      scpCur: context.scpCur.value
    };
    try {
      context.localStorage.setItem('config_pdtest', JSON.stringify(cfg));
    } catch (e) {/* localStorage 不可用时忽略 */}
    context.publishPdTestParams(cfg);
  }
  function loadConfig() {
    try {
      const raw = context.localStorage.getItem('config_pdtest');
      if (raw) applyCfg(JSON.parse(raw));
      else {
        // The former compact dashboard had a separate namespace. Migrate its
        // drafts only when no full protocol workbench configuration exists.
        const old = context.localStorage.getItem('config_dashboard');
        if (old) {
          const cfg = JSON.parse(old);
          applyCfg({ protocol: cfg.pdProtocol, qc3Voltage: cfg.qc3Voltage,
            ufcsPos: cfg.ufcsPos, ufcsVolt: cfg.ufcsVolt, ufcsCur: cfg.ufcsCur });
        }
      }
    } catch (e) {/* 解析失败忽略, 用默认值 */}
  }
  // 配置变化自动保存(无需每个输入加 @change)

  return {
    applyCfg,
    saveConfig,
    loadConfig
  };
}
