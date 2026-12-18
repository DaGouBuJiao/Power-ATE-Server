/**
 * 文件下载工具
 *
 * 两种策略, 按文件大小选择:
 * - downloadUrl: 浏览器原生下载, 不把响应体读入 JS 内存, 适合大文件(整机报告可达 50MB+)
 * - downloadBlob: 前端已生成 Blob 的小文件(CSV/JSON/XLSX)
 *
 * 移动端适配: 手机浏览器上异步 fetch/生成后的编程式 a.click() 会因丢失
 * 用户手势(transient activation)而不触发下载。因此:
 * - downloadUrl 在移动端改为顶层导航 (window.location.href), 在用户手势内
 *   同步跳转到 attachment 响应, 由浏览器原生下载 (iOS Safari/Android/WebView 均可靠)
 * - downloadBlob 在移动端优先走 Web Share API (系统分享面板→保存文件)
 */

/**
 * 移动端浏览器检测 (UA 特征)
 * @returns {boolean}
 */
export function isMobileBrowser() {
  return /Android|iPhone|iPad|iPod|Mobile|HarmonyOS/i.test(navigator.userAgent || '')
}

/**
 * 浏览器原生下载: 由浏览器下载管理器负责传输, 主线程不阻塞。
 *
 * 要求后端在响应头设置 Content-Disposition: attachment,
 * 否则浏览器可能直接在标签页内渲染而非下载
 * (bp_export._download_response 已设置)。
 *
 * 代价: 无法读取错误响应体, 故调用方需先用预检接口确认有数据可下载。
 *
 * @param {string} url - 下载端点 URL
 */
export function downloadUrl(url) {
  if (isMobileBrowser()) {
    // 移动端: 顶层导航到 attachment 端点 (手势内同步执行, 触发原生下载);
    // 编程式 a.click() 在部分移动浏览器(尤其 iOS WebView)不可靠
    window.location.href = url
    return
  }
  const a = document.createElement('a')
  a.href = url
  a.rel = 'noopener'
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
}

/**
 * Blob 下载: 适合前端已生成 Blob 的小文件。
 *
 * revoke 延后执行 —— 紧跟 click 立即 revokeObjectURL 会在部分浏览器中
 * 中断尚未开始的下载。
 *
 * @param {Blob} blob - 待下载的数据
 * @param {string} filename - 建议的保存文件名
 */
export function downloadBlob(blob, filename) {
  // 移动端优先 Web Share API: 弹出系统分享面板, 用户可选"保存到文件",
  // iOS/Android 现代浏览器均支持 File 分享; 不支持时回退 a.click()
  if (isMobileBrowser() && typeof navigator.canShare === 'function') {
    try {
      const file = new File([blob], filename, { type: blob.type || 'application/octet-stream' })
      if (navigator.canShare({ files: [file] })) {
        navigator.share({ files: [file], title: filename }).catch(() => {})
        return
      }
    } catch (e) { /* File/share 不可用, 回退下方 a.click 路径 */ }
  }
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}

/**
 * 后端导出下载 (POST 触发式, 如 /api/export/ripple):
 * fetch → blob → downloadBlob。成功返回 {ok:true}, 失败返回 {ok:false, error}。
 * 调用方按 ok 决定回退策略 (如转前端本地导出)。
 * 注: 这是二进制下载路径, 不属于 useAPI(JSON API 客户端) 职责, 集中在此。
 *
 * @param {string} url - 导出端点
 * @param {string} filename - 固定保存文件名
 * @returns {Promise<{ok: boolean, error?: string}>}
 */
export async function fetchBlobPost(url, filename) {
  try {
    const resp = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' } })
    if (!resp.ok) return { ok: false, error: 'HTTP ' + resp.status }
    downloadBlob(await resp.blob(), filename)
    return { ok: true }
  } catch (e) {
    return { ok: false, error: e.message || String(e) }
  }
}

/**
 * 后端导出下载 (GET 触发式, 文件名取自 Content-Disposition):
 * 响应头无 filename* 时用 fallbackName 兜底。
 *
 * @param {string} url - 导出端点
 * @param {string} fallbackName - 兜底保存文件名
 * @returns {Promise<{ok: boolean, error?: string}>}
 */
export async function fetchBlobGet(url, fallbackName) {
  try {
    const resp = await fetch(url, { method: 'GET' })
    if (!resp.ok) {
      const d = await resp.json().catch(() => ({}))
      return { ok: false, error: d.error || 'HTTP ' + resp.status }
    }
    const blob = await resp.blob()
    const cd = resp.headers.get('Content-Disposition') || ''
    const match = cd.match(/filename\*=UTF-8''(.+)/)
    downloadBlob(blob, match ? decodeURIComponent(match[1]) : fallbackName)
    return { ok: true }
  } catch (e) {
    return { ok: false, error: e.message || String(e) }
  }
}
