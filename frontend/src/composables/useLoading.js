import { ref, computed } from 'vue'

// ── 模块级单例状态（全局共享） ──
const _loadingCount = ref(0)
const _loadingText = ref('处理中...')

/**
 * 全屏加载遮罩状态管理（全局单例）
 *
 * 用法:
 *   const { isLoading, showLoading, hideLoading, loadingText } = useLoading()
 *
 *   // 在 API 请求前后调用
 *   showLoading('正在导出...')
 *   try { await api(...) } finally { hideLoading() }
 *
 *   // 或用 withLoading 包装
 *   const result = await withLoading('请求中...', async () => { ... })
 *
 * 在 App.vue 中根据 isLoading 渲染遮罩。
 */
export function useLoading() {
  const isLoading = computed(() => _loadingCount.value > 0)

  function showLoading(text = '处理中...') {
    _loadingCount.value++
    _loadingText.value = text
  }

  function hideLoading() {
    if (_loadingCount.value > 0) _loadingCount.value--
  }

  /**
   * 包装异步操作，自动管理 loading 状态
   */
  async function withLoading(text, fn) {
    showLoading(text)
    try {
      return await fn()
    } finally {
      hideLoading()
    }
  }

  return {
    isLoading,
    loadingText: _loadingText,
    showLoading,
    hideLoading,
    withLoading,
  }
}
