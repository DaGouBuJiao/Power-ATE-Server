function cancelledRequest() {
  const error = new Error('请求已取消')
  error.name = 'AbortError'
  error.code = 'request_cancelled'
  return error
}

function retryAfter(delay, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(cancelledRequest()); return }
    const cleanup = () => signal?.removeEventListener('abort', onAbort)
    const onAbort = () => { clearTimeout(timer); cleanup(); reject(cancelledRequest()) }
    const timer = setTimeout(() => { cleanup(); resolve() }, delay)
    signal?.addEventListener('abort', onAbort, { once: true })
  })
}

export const HTTP_UPLOAD_RESPONSE_EVENT = 'powertest:http-upload-response'

/** Use XMLHttpRequest only for callers that need the browser's byte counts. */
function uploadResponse(url, { body, headers, method, signal }, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const abort = () => xhr.abort()
    const finish = (callback, value) => {
      signal.removeEventListener('abort', abort)
      callback(value)
    }
    xhr.upload.onprogress = event => onProgress(event.loaded, event.lengthComputable ? event.total : null)
    xhr.open(method, url)
    for (const [key, value] of Object.entries(headers)) xhr.setRequestHeader(key, value)
    xhr.onload = () => {
      const status = xhr.status
      const ok = status >= 200 && status < 300
      globalThis.window?.dispatchEvent(new CustomEvent(HTTP_UPLOAD_RESPONSE_EVENT, { detail: { url, status, ok } }))
      finish(resolve, { status, ok, json: async () => JSON.parse(xhr.responseText) })
    }
    xhr.onerror = () => finish(reject, new TypeError('上传连接中断，请确认网络后重试'))
    xhr.onabort = () => finish(reject, cancelledRequest())
    if (signal.aborted) { reject(cancelledRequest()); return }
    signal.addEventListener('abort', abort, { once: true })
    try { xhr.send(body) } catch (error) { finish(reject, error) }
  })
}

export function createHttpClient({ timeout = 30000, retries = 2, retryDelay = 500 } = {}) {
  const API_TIMEOUT = timeout
  const MAX_RETRIES = retries
  const RETRY_DELAY = retryDelay

  async function request(url, options = {}, onUploadProgress) {
    // FormData 自动带 multipart 边界, 不能手动设 Content-Type
    const isForm = typeof FormData !== 'undefined' && options.body instanceof FormData
    // A lost response may follow a successful hardware write. Only reads can
    // be replayed safely without an explicit server-side idempotency contract.
    const canRetry = ['GET', 'HEAD'].includes((options.method || 'GET').toUpperCase())
    const externalSignal = options.signal
    for (let retryCount = 0; ; retryCount++) {
      if (externalSignal?.aborted) throw cancelledRequest()
      const controller = new AbortController()
      const onAbort = () => controller.abort()
      externalSignal?.addEventListener('abort', onAbort, { once: true })
      const timer = setTimeout(() => controller.abort(), API_TIMEOUT)
      try {
        const requestOptions = {
          ...options,
          signal: controller.signal,
          headers: {
            ...(!isForm ? { 'Content-Type': 'application/json' } : {}),
            ...(isForm ? { 'X-PowerTest-Upload': '1' } : {}),
            ...options.headers
          }
        }
        const resp = isForm && onUploadProgress && typeof XMLHttpRequest !== 'undefined'
          ? await uploadResponse(url, requestOptions, onUploadProgress)
          : await fetch(url, requestOptions)
        if (!resp.ok) {
          if (canRetry && resp.status >= 500 && retryCount < MAX_RETRIES) {
            // Release this failed response before opening a retry connection.
            await resp.body?.cancel()
          } else {
            // 4xx keeps the server details and never amplifies invalid traffic.
            let body = {}
            try {
              const parsed = await resp.json()
              if (parsed && typeof parsed === 'object') body = parsed
            } catch (error) {
              if (error.name === 'AbortError') throw error
              // Non-JSON failures retain their HTTP status.
            }
            const detail = typeof body.error === 'string' ? body.error : typeof body.message === 'string' ? body.message : ''
            const error = new Error(detail || `HTTP ${resp.status}`)
            error.status = resp.status
            error.code = typeof body.code === 'string' ? body.code : ''
            throw error
          }
        } else {
          return await resp.json()
        }
      } catch (err) {
        if (externalSignal?.aborted) throw cancelledRequest()
        if (err.name === 'AbortError') {
          const error = new Error('请求超时，未收到服务器响应')
          error.code = 'request_timeout'
          throw error
        }
        // Only read network failures can retry; mutations are never replayed.
        if (!(canRetry && retryCount < MAX_RETRIES && err instanceof TypeError)) throw err
      } finally {
        clearTimeout(timer)
        externalSignal?.removeEventListener('abort', onAbort)
      }
      await retryAfter(RETRY_DELAY * (retryCount + 1), externalSignal)
    }
  }

  return {
    get: (url, options = {}) => request(url, { ...options, method: 'GET', body: undefined }),
    post: (url, data, options = {}) => request(url, { ...options, method: 'POST', body: JSON.stringify(data) }),
    put: (url, data) => request(url, { method: 'PUT', body: JSON.stringify(data) }),
    delete: (url, data) => request(url, { method: 'DELETE', body: JSON.stringify(data) }),
    // 文件上传: FormData, 不手动设 Content-Type
    upload: (url, formData, { onUploadProgress, ...options } = {}) => request(url, { ...options, method: 'POST', body: formData }, onUploadProgress)
  }
}

export const http = createHttpClient()
