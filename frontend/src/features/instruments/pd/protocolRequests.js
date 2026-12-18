import { computed, ref } from 'vue';
/** One in-flight KM003C exchange. Commands are never queued or replayed. */
export function createProtocolRequests(context) {
  let disposed = false, generation = 0;
  const networkPending = ref(false), requestError = ref('');
  const requestPending = computed(() => networkPending.value || context.manualBusy?.value === true);
  const value = (port, fallback) => port === undefined ? fallback : typeof port === 'function' ? port() : port.value;
  const active = () => !disposed && value(context.active, true);
  const connected = () => value(context.connected, true);
  const running = () => value(context.running, false);
  const controlsDisabled = computed(() => !active() || running() || !connected() || requestPending.value);
  const ignored = () => ({ ok: false, ignored: true, error: '仪表会话已变化，已忽略迟到响应' });
  function invalidateRequests() { generation++; context.cancelSlider?.(); }
  // ==================== API 封装 ====================
  // 后端在错误时返回 400/500 + {ok:false, error:'...'}
  // useAPI 统一超时/重试, 失败时抛错 → 这里转成与后端一致的 {ok:false, error} 结构返回
  async function pdAPI(url, options = {}) {
    if (!active()) return ignored();
    const connectRequest = url === '/api/pd/connect';
    const reason = running() ? '测试运行中，KM003C 控制已锁定'
      : !connectRequest && !connected() ? 'KM003C 未连接'
      : requestPending.value ? 'KM003C 操作进行中，请等待当前操作完成' : '';
    if (reason) { requestError.value = reason; return { ok: false, error: reason }; }
    const started = generation;
    networkPending.value = true;
    let operationId = null;
    if (!options.silent) requestError.value = '';
    try {
      operationId = context.prepareOperation?.(url, options.method || 'GET');
      const transportOptions = operationId ? { headers: { 'X-Operation-ID': operationId } } : undefined;
      let result;
      if (options.method === 'POST') {
        const data = options.body ? JSON.parse(options.body) : {};
        result = await context.post(url, data, transportOptions);
      } else {
        result = await context.get(url, transportOptions);
      }
      if (!active() || started !== generation || running()) return ignored();
      const response = result && typeof result === 'object' ? result : { ok: false, error: '服务器未返回有效结果' };
      if (response.ok === false) {
        response.error = response.error || response.info || response.message || '操作失败，服务器未提供原因';
        if (!options.silent) requestError.value = response.error;
      }
      context.finishOperation?.(operationId, response);
      return response;
    } catch (e) {
      if (!active() || started !== generation) return ignored();
      const error = e.message || String(e);
      // A returned HTTP rejection ended this request. A lost response does not
      // prove the reservation or the instrument action has finished.
      if (e.status) context.finishOperation?.(operationId, { ok: false, state: 'failed', error });
      if (!options.silent) requestError.value = error;
      return { ok: false, error, code: e.code || '', status: e.status };
    } finally { networkPending.value = false; }
  }
  const pdGet = (url, options) => pdAPI(url, options);
  const pdPost = (url, data) => pdAPI(url, {
    method: 'POST',
    body: JSON.stringify(data)
  });
  return {
    pdAPI,
    pdGet,
    pdPost,
    networkPending, requestPending, requestError, controlsDisabled, invalidateRequests,
    get requestGeneration() { return generation; },
    isSessionActive: active,
    dispose() {
      disposed = true;
      invalidateRequests();
    }
  };
}
