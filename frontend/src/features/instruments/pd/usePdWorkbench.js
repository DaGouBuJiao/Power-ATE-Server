import { watch, onMounted, onUnmounted } from 'vue';
import { createProtocolRequests } from './protocolRequests.js';
import { createPdNegotiation } from './pdNegotiation.js';
import { createPdPresentation } from './pdPresentation.js';
import { createAlternateProtocols } from './alternateProtocols.js';
import { createPdConfiguration } from './pdConfiguration.js';
import { createPdPageLifecycle } from './pdPageLifecycle.js';
import { createPdConnection } from './pdConnection.js';
import { createManualOperation } from './manualOperation.js';
export function createPdWorkbench(ports) {
  const context = {
      ...ports
    },
    owners = [];
  function attach(part) {
    if (part.dispose) owners.push(part);
    const descriptors = Object.getOwnPropertyDescriptors(part);
    delete descriptors.dispose;
    Object.defineProperties(context, descriptors);
  }
  attach(createProtocolRequests(context));
  attach(createManualOperation(context));
  attach(createPdNegotiation(context));
  attach(createPdPresentation(context));
  attach(createAlternateProtocols(context));
  attach(createPdConfiguration(context));
  attach(createPdPageLifecycle(context));
  attach(createPdConnection(context));
  return {
    context,
    dispose() {
      for (const owner of owners) owner.dispose();
    }
  };
}
export function usePdWorkbench(ports) {
  const {
    context,
    dispose
  } = createPdWorkbench(ports);
  context.publishPdTestParams = ports.useUISync('pdtest', params => context.applyCfg(params)).publishParams;
  // 配置变化自动保存(无需每个输入加 @change)
  watch([context.selectedPPSPos, context.sliderMV, context.curMA, context.protocol, context.qc3Voltage, context.qc3Step, context.ufcsPos, context.ufcsVolt, context.ufcsCur, context.scpVolt, context.scpCur], context.saveConfig);
  // 自动检测

  onMounted(() => {
    context.loadConfig();
    // 恢复持久化配置
    context.document.addEventListener('keydown', context.onKeydown);
    context.tmLog('协议诱骗测试模式已激活');
    // 修复163: 测试运行时跳过协议同步/PDO读取/状态轮询 — 避免干扰正在跑的测试
    if (context.running.value) return;
    // 同步当前协议
    context.syncProtocol();
    // 尝试读取 PDO (如果已连接)
    context.readPDO();
    // 启动状态轮询 (每秒)
    context.statusTimer = context.setInterval(() => context.refreshStatus(true), 1000);
  });
  onUnmounted(() => {
    context.document.removeEventListener('keydown', context.onKeydown);
    dispose();
  });
  return context;
}
