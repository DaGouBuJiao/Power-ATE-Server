import { computed, ref, watch } from 'vue';
import { createPdWorkbench } from './usePdWorkbench.js';

/** Visible panels share one session; hidden panels release their observation lifecycle. */
export function createKm003cSession(ports) {
  const leases = new Map(), visible = ref(0);
  const active = computed(() => visible.value > 0);
  const service = createPdWorkbench({ ...ports, active });
  const context = service.context;
  let timer = null, syncGeneration = 0, offParams = null, disposed = false, needsSynchronization = false;
  const count = () => { visible.value = [...leases.values()].filter(Boolean).length; };
  const stopPolling = () => { if (timer !== null) ports.clearInterval(timer); timer = null; };
  const canPoll = () => active.value && !ports.running.value && ports.connected.value;
  async function synchronize(generation) {
    await context.syncProtocol(true);
    if (generation !== syncGeneration || !canPoll()) return;
    if (context.protocol.value === 'pd') await context.readPDO(true);
    else if (context.protocol.value === 'ufcs') await context.ufcsGetPdo();
    if (generation === syncGeneration && canPoll()) await context.refreshStatus(true);
  }
  async function poll() {
    if (!active.value) return;
    const started = syncGeneration;
    if (ports.enableOperationIds === true && !context.capabilities.value) context.readCapabilities(false);
    await context.refreshOperation();
    if (started !== syncGeneration || !canPoll() || context.requestPending.value) return;
    if (needsSynchronization) { needsSynchronization = false; synchronize(syncGeneration); }
    else context.refreshStatus(true);
  }
  function resume() {
    stopPolling();
    syncGeneration++;
    context.invalidateRequests();
    if (!active.value) return;
    context.readCapabilities(false);
    if (!canPoll() && ports.enableOperationIds !== true) return;
    needsSynchronization = true;
    poll();
    timer = ports.setInterval(poll, 1000);
  }
  const stopPolicy = watch([active, ports.running, ports.connected], resume, { flush: 'sync' });
  const stopConfig = watch([context.selectedPPSPos, context.sliderMV, context.curMA, context.protocol,
    context.qc3Voltage, context.qc3Step, context.ufcsPos, context.ufcsVolt, context.ufcsCur,
    context.scpVolt, context.scpCur, context.selectedAVSPos, context.avsMV, context.avsMA], () => { if (active.value) context.saveConfig(); });
  context.loadConfig();
  async function subscribeParams() {
    await ports.shared?.ready;
    if (disposed || !active.value || offParams) return;
    const key = 'params:pdtest';
    context.applyCfg(ports.shared?.state[key]);
    offParams = ports.shared?.subscribe(key, params => { if (active.value) context.applyCfg(params); }) || null;
  }
  function acquire(initialActive = true) {
    if (disposed) throw new Error('KM003C session is closed');
    const token = Symbol('KM003C panel');
    leases.set(token, !!initialActive); count(); subscribeParams();
    let released = false;
    return {
      context,
      setActive(value) { if (!released) { leases.set(token, !!value); count(); subscribeParams(); } },
      release() {
        if (released) return;
        released = true; leases.delete(token); count();
        if (leases.size === 0) { offParams?.(); offParams = null; }
      }
    };
  }
  return {
    context, acquire,
    get visiblePanels() { return visible.value; },
    dispose() {
      disposed = true; leases.clear(); count(); stopPolicy(); stopConfig(); stopPolling();
      offParams?.(); offParams = null; service.dispose();
    }
  };
}
