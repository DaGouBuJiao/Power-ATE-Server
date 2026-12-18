import { computed, effectScope, ref, watch, onMounted, onUnmounted, onActivated, onDeactivated } from 'vue';
import { createPowerControls } from './powerControls.js';
import { createDashboardProtocols } from './dashboardProtocols.js';
import { createAuxiliaryMeasurements } from './auxiliaryMeasurements.js';
import { createDashboardPolling } from './dashboardPolling.js';
import { createDashboardConfiguration } from './dashboardConfiguration.js';
export function createDashboard(ports) {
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
  attach(createPowerControls(context));
  attach(createDashboardProtocols(context));
  attach(createAuxiliaryMeasurements(context));
  attach(createDashboardPolling(context));
  attach(createDashboardConfiguration(context));
  return {
    context,
    dispose() {
      for (const owner of owners) owner.dispose();
    }
  };
}
export function createDashboardSession(ports) {
  const visible = ref(0), leases = new Map();
  const active = computed(() => visible.value > 0);
  const service = createDashboard({ ...ports, active }), { context } = service;
  context.loadConfig();
  const stopConfig = watch([context.acV, context.acF, context.loadMode, context.loadValue,
    context.dynLow, context.dynHigh, context.dynFreq, context.dynDuty,
    context.autoRefresh, context.refreshInterval], context.saveConfig);
  const stopActive = watch(active, value => {
    context.pausePolling();
    if (!value) return;
    if (context.autoRefresh.value) context.toggleAutoRefresh();
    else context.refreshAll();
    context.startStatusSync(); context.startPwrSlow();
  }, { flush: 'sync' });
  const count = () => { visible.value = [...leases.values()].filter(Boolean).length; };
  return {
    context,
    acquire() {
      const token = Symbol('dashboard'); leases.set(token, false);
      let released = false;
      return {
        setActive(value) { if (!released) { leases.set(token, !!value); count(); } },
        release() { if (!released) { released = true; leases.delete(token); count(); } }
      };
    },
    dispose() { leases.clear(); count(); stopConfig(); stopActive(); service.dispose(); }
  };
}
let session = null;
export function useDashboard(ports) {
  if (!session) session = effectScope(true).run(() => createDashboardSession(ports));
  const lease = session.acquire();
  let showing = true;
  onMounted(() => lease.setActive(ports.active?.value !== false));
  onActivated(() => { showing = true; lease.setActive(ports.active?.value !== false); });
  onDeactivated(() => { showing = false; lease.setActive(false); });
  if (ports.active) watch(ports.active, value => lease.setActive(showing && value), { flush: 'sync' });
  onUnmounted(() => lease.release());
  return session.context;
}
