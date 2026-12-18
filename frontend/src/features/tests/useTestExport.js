import { ref } from 'vue'
import { canonicalTestType, testExportUrl } from './registry.js'
import { downloadUrl, fetchBlobGet, isMobileBrowser } from '../../utils/download.js'

function downloadXlsxInFrame(endpoint, notify) {
  const frame = document.createElement('iframe')
  frame.hidden = true
  frame.setAttribute('sandbox', 'allow-same-origin allow-downloads')
  frame.src = endpoint

  // An attachment is handed to the browser without loading a frame document.
  const cleanupTimer = setTimeout(() => frame.remove(), 120_000)
  frame.addEventListener('load', () => {
    if (frame.contentDocument?.URL === 'about:blank') return

    clearTimeout(cleanupTimer)
    const body = frame.contentDocument?.body?.textContent
    frame.remove()
    let message = '服务器未返回 XLSX 文件'
    try {
      const error = JSON.parse(body)?.error
      if (typeof error === 'string' && error) message = error
    } catch {
      // Proxies and authentication redirects can return an HTML error page.
    }
    notify('导出失败: ' + message, 'error')
  })
  document.body.appendChild(frame)
}

export function useTestExport(type, notify = () => {}, options = {}) {
  const exporting = ref(false)
  let lastNativeRequest = -Infinity
  async function exportXlsx() {
    if (exporting.value) return false
    const backup = options.backup?.()
    const base = testExportUrl(type)
    const endpoint = backup ? base + (base.includes('?') ? '&' : '?') + 'backup=' + encodeURIComponent(backup) : base
    const mobile = isMobileBrowser()
    const canonical = canonicalTestType(type)
    if (mobile || !type || canonical === 'ripple' || canonical === 'freecombo') {
      const now = performance.now()
      if (now - lastNativeRequest < 1_000) return false
      if (mobile) downloadUrl(endpoint)
      else downloadXlsxInFrame(endpoint, notify)
      lastNativeRequest = now
      notify('XLSX 下载已请求', 'info')
      return true
    }
    exporting.value = true
    try {
      const response = await fetchBlobGet(endpoint, '测试数据.xlsx')
      notify(response.ok ? 'XLSX 已下载' : '导出失败: ' + response.error, response.ok ? 'success' : 'error')
      return response.ok
    } finally { exporting.value = false }
  }
  return { exporting, exportXlsx }
}
