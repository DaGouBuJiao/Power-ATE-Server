import { ref } from 'vue'

// ── 模块级单例状态（全局共享） ──
const toasts = ref([])
let idCounter = 0

/**
 * Toast 通知系统（全局单例）
 *
 * 用法:
 *   const { showToast, removeToast, toasts } = useToast()
 *   showToast('消息内容', 'success')          // type: info|success|warning|error
 *   showToast('持久消息', 'error', 0)          // duration=0 表示不自动消失
 *
 * 在模板中渲染 toasts 列表即可显示浮动通知。
 */
export function useToast() {
  function showToast(message, type = 'info', duration = 4000) {
    const toastId = ++idCounter
    toasts.value.push({ id: toastId, message, type, duration })
    if (duration > 0) {
      setTimeout(() => removeToast(toastId), duration)
    }
    return toastId
  }

  function removeToast(toastId) {
    const idx = toasts.value.findIndex(t => t.id === toastId)
    if (idx !== -1) {
      toasts.value.splice(idx, 1)
    }
  }

  function clearAll() {
    toasts.value.splice(0, toasts.value.length)
  }

  return { toasts, showToast, removeToast, clearAll }
}
