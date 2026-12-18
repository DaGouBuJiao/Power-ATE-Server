import { computed, effectScope, onMounted, onUnmounted, watch } from 'vue';
import { createHttpClient } from '../../../api/http.js';
import { useDeviceStore } from '../../../stores/device.js';
import { useTestStore } from '../../../stores/test.js';
import { useSharedUI } from '../../../composables/useSharedUI.js';
import { createKm003cSession } from './km003cSession.js';
import { createOperationId } from './manualOperation.js';

let session = null;
export function useKm003cWorkbench(active) {
  const devices = useDeviceStore(), tests = useTestStore(), shared = useSharedUI();
  const running = computed(() => tests.running);
  const connected = computed(() => devices.pdConnected);
  if (!session) {
    // Detection includes six handshakes. One bounded attempt must span the existing 30–60s contract.
    const { get, post } = createHttpClient({ timeout: 90000, retries: 0 });
    session = effectScope(true).run(() => createKm003cSession({ get, post, running, connected, shared,
      enableOperationIds: true, newOperationId: () => createOperationId(window.crypto),
      deviceStore: devices, localStorage, window, document,
      publishPdTestParams: params => shared.publish('params:pdtest', params),
      setTimeout: window.setTimeout.bind(window), clearTimeout: window.clearTimeout.bind(window),
      setInterval: window.setInterval.bind(window), clearInterval: window.clearInterval.bind(window) }));
  }
  const lease = session.acquire(false);
  onMounted(() => lease.setActive(active.value));
  watch(active, value => lease.setActive(value), { flush: 'sync' });
  onUnmounted(() => lease.release());
  const commands = {};
  for (const name of ['connectPd', 'disconnectPd', 'negotiate', 'readPDO', 'onPPSSelect', 'onSliderInput',
    'applyFixed', 'applyVoltage', 'onAVSSelect', 'applyAVS', 'resetPD', 'refreshStatus', 'switchProtocol', 'qcRequest', 'qc3Set',
    'qc3Inc', 'qc3Dec', 'ufcsGetPdo', 'selectUfcsPdo', 'ufcsRequest', 'fcpAfcRequest', 'scpRequest', 'detectProtocols', 'cancelOperation', 'readCapabilities']) {
    commands[name] = (...args) => { if (active.value) return lease.context[name](...args); };
  }
  return { ...lease.context, ...commands, running, connected,
    controlsDisabled: computed(() => !active.value || lease.context.controlsDisabled.value) };
}
