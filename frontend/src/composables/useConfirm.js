import { ref } from 'vue'

// ── 模块级单例状态（全局共享） ──
const confirmState = ref({
  visible: false,
  message: '',
  confirmText: '确认',
  cancelText: '取消',
  input: null,        // 非空时显示输入框: { placeholder, value } (prompt 模式)
  _resolve: null,
})

/**
 * 自定义确认对话框（全局单例）
 *
 * 用法:
 *   const { confirm } = useConfirm()
 *   const ok = await confirm('确定要删除吗？')
 *   if (ok) { ... }
 *
 * prompt 模式 (opts.input): 返回输入值, 取消返回 null
 *   const val = await confirm('编辑数值:', { input: { placeholder: '0-100', value: '80' } })
 *   if (val != null) { ... }
 *
 * 在 App.vue 中渲染确认对话框组件，其他组件调用 confirm() 即可。
 */
export function useConfirm() {
  /**
   * 显示确认对话框，返回 Promise<boolean>
   * @param {string} message - 提示消息
   * @param {object} opts - { confirmText, cancelText, input: { placeholder, value, type, name, autocomplete } }
   * @returns {Promise<boolean|null|string>} 无 input 返回 boolean; 有 input 返回输入值或 null(取消)
   */
  function confirm(message, opts = {}) {
    return new Promise((resolve) => {
      confirmState.value = {
        visible: true,
        message,
        confirmText: opts.confirmText || '确认',
        cancelText: opts.cancelText || '取消',
        input: opts.input || null,
        _resolve: resolve,
      }
    })
  }

  function _resolve(ok) {
    const r = confirmState.value._resolve
    const input = confirmState.value.input
    confirmState.value.visible = false
    confirmState.value._resolve = null
    confirmState.value.input = null
    if (r) r(input ? (ok ? input.value : null) : ok)
  }

  return {
    confirmState,
    confirm,
    _resolve,
  }
}
