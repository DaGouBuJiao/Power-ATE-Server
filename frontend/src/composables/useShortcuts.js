import { ref } from 'vue'

// ── 模块级单例状态 ──
const handlers = {}
const helpVisible = ref(false)

/**
 * 快捷键事件总线（全局单例）
 *
 * 设计：
 * - App.vue 在 onMounted 中注册全局 keydown 监听
 * - 根据按键组合调用 emit() 分发到已注册的处理器
 * - 各页面组件通过 on() 订阅自己关心的快捷键
 * - 全局快捷键（帮助面板、主题切换）由 App.vue 直接处理
 *
 * 用法:
 *   // 在子组件中（如 Efficiency.vue）
 *   const { on, emit, helpVisible, toggleHelp } = useShortcuts()
 *   const off = on('copyTable', () => { ... })
 *   onUnmounted(off)
 *
 *   // 在 App.vue 中
 *   const { emit, helpVisible, toggleHelp } = useShortcuts()
 *   // keydown handler -> emit('copyTable') etc.
 */
export function useShortcuts({ isActive = () => true } = {}) {
  /**
   * 订阅快捷键事件
   * @param {string} name - 事件名称
   * @param {Function} handler - 处理函数
   * @returns {Function} 取消订阅函数
   */
  function on(name, handler) {
    if (!handlers[name]) handlers[name] = new Set()
    const scoped = (...args) => { if (isActive()) return handler(...args) }
    handlers[name].add(scoped)
    return () => { handlers[name]?.delete(scoped) }
  }

  /**
   * 触发快捷键事件
   * @param {string} name - 事件名称
   * @param  {...any} args - 附加参数
   */
  function emit(name, ...args) {
    handlers[name]?.forEach(h => {
      try { h(...args) } catch (e) { console.error('Shortcut handler error [' + name + ']:', e) }
    })
  }

  /** 切换帮助面板显隐 */
  function toggleHelp() {
    helpVisible.value = !helpVisible.value
  }

  return { on, emit, helpVisible, toggleHelp }
}
