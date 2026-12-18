import { computed, ref } from 'vue';

/** The server reservation outlives an HTTP timeout. Only its terminal state releases it. */
export function createManualOperation(context) {
  const manualOperation = ref(null), cancelPending = ref(false), operationError = ref('');
  const capabilities = ref(null), capabilityReasons = ref({});
  let ownedId = '', generation = 0, pollPending = false, capabilityPending = false, lastCapabilityAttempt = -Infinity;
  const enabled = () => context.enableOperationIds === true;
  const manualBusy = computed(() => enabled() && manualOperation.value?.active === true);
  const canCancel = computed(() => manualBusy.value && capabilities.value?.cancel_operation === true && manualOperation.value?.id === ownedId && !cancelPending.value && manualOperation.value?.state !== 'stopping');
  const isNative = (url, method) => !(method === 'GET' && ['/api/pd/protocol', '/api/pd/operation', '/api/pd/capabilities'].includes(url));
  function prepareOperation(url, method) {
    if (!enabled() || !isNative(url, method)) return null;
    const id = context.newOperationId();
    ownedId = id; generation++;
    manualOperation.value = { id, operation: url, state: 'running', active: true, error: '' };
    if (method === 'POST') operationError.value = '';
    return id;
  }
  function finishOperation(id, response) {
    if (!id || ownedId !== id) return;
    generation++;
    const state = response.operation?.state || response.state || response.operation_state || (response.ok ? 'completed' : 'failed');
    manualOperation.value = { ...manualOperation.value, ...response.operation, id,
      state, active: ['running', 'stopping'].includes(state), error: response.error || response.operation?.error || '' };
    if (state === 'failed' || state === 'cancelled') operationError.value = manualOperation.value.error || (state === 'cancelled' ? '操作已取消' : '操作失败');
  }
  async function refreshOperation() {
    if (!enabled() || !context.isSessionActive() || pollPending) return;
    const started = generation;
    const lifecycle = context.requestGeneration;
    pollPending = true;
    try {
      const id = manualOperation.value?.id === ownedId && (manualBusy.value || context.networkPending.value) ? ownedId : '';
      const response = await context.get('/api/pd/operation' + (id ? `?operation_id=${encodeURIComponent(id)}` : ''));
      if (!context.isSessionActive() || started !== generation || lifecycle !== context.requestGeneration || !response?.ok) return;
      const operation = response.operation;
      // Before the original request reaches its reservation, a memory snapshot may
      // still contain the preceding terminal operation. Do not release our write.
      if (operation?.id !== ownedId && context.networkPending.value) return;
      if (operation?.id === manualOperation.value?.id && operation?.active === true &&
          (manualOperation.value?.active === false || manualOperation.value?.state === 'stopping' && operation.state === 'running')) return;
      manualOperation.value = operation && typeof operation === 'object' ? { ...operation } : null;
      if (operation?.state === 'failed' || operation?.state === 'cancelled') operationError.value = operation.error || (operation.state === 'cancelled' ? '操作已取消' : '操作失败');
    } catch (error) {
      if (error.status === 404 && context.networkPending.value) return;
      if (context.isSessionActive() && started === generation && lifecycle === context.requestGeneration) operationError.value = `无法确认仪表操作状态: ${error.message || error}`;
    } finally { pollPending = false; }
  }
  async function readCapabilities(force = true) {
    if (!enabled() || !context.isSessionActive() || capabilityPending) return;
    if (force === false && Date.now() - lastCapabilityAttempt < 5000) return;
    const lifecycle = context.requestGeneration;
    lastCapabilityAttempt = Date.now();
    capabilityPending = true;
    try {
      const response = await context.get('/api/pd/capabilities');
      if (!context.isSessionActive() || lifecycle !== context.requestGeneration) return;
      if (response?.ok) { capabilities.value = response.capabilities || {}; capabilityReasons.value = response.reasons || {}; }
    } catch (error) {
      if (context.isSessionActive() && lifecycle === context.requestGeneration) capabilityReasons.value = { avs_request: `能力读取失败: ${error.message || error}` };
    } finally { capabilityPending = false; }
  }
  async function cancelOperation() {
    if (!canCancel.value || context.running.value || !context.isSessionActive()) return;
    const id = manualOperation.value.id;
    cancelPending.value = true;
    context.cancelSlider();
    context.invalidateRequests();
    const lifecycle = context.requestGeneration;
    try {
      const response = await context.post('/api/pd/cancel', { operation_id: id });
      if (!context.isSessionActive() || ownedId !== id || lifecycle !== context.requestGeneration) return;
      if (!response?.ok) { operationError.value = response?.error || '停止请求失败，服务器未提供原因'; return; }
      if (manualOperation.value?.id === id && manualOperation.value?.active === false && response.operation?.active !== false) return;
      if (response.operation?.id === id) manualOperation.value = { ...response.operation };
      else manualOperation.value = { ...manualOperation.value, state: response.state || 'stopping', active: true };
    } catch (error) {
      if (context.isSessionActive() && ownedId === id && lifecycle === context.requestGeneration) operationError.value = `停止请求失败: ${error.message || error}`;
    } finally { cancelPending.value = false; }
  }
  return { manualOperation, manualBusy, canCancel, cancelPending, operationError,
    capabilities, capabilityReasons, prepareOperation, finishOperation,
    refreshOperation, readCapabilities, cancelOperation };
}

// getRandomValues remains available on ordinary LAN HTTP pages where randomUUID
// is unavailable. A v4 UUID without separators matches the server's ID contract.
export function createOperationId(crypto) {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  return [...bytes].map(byte => byte.toString(16).padStart(2, '0')).join('');
}
