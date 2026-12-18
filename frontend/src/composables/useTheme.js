import { ref } from 'vue'

// ── 模块级单例状态（全局共享） ──
// 导航栏主题按钮与设置页主题按钮共用同一 isDark, 保证运行时切换后状态一致。
const isDark = ref(true)
let _initialized = false

/**
 * 主题系统（全局单例, 深色/浅色）
 *
 * 用法:
 *   const { isDark, toggleTheme, setTheme, initTheme } = useTheme()
 *   initTheme()                 // 应用启动时从 localStorage 恢复一次
 *   toggleTheme()               // 切换深/浅 (带过渡)
 *   setTheme('light' | 'dark')  // 指定主题 (带过渡)
 *
 * CSS 变量由 styles/tokens.css 提供; 浅色通过 :root.light-theme 覆盖。
 */
function applyTheme(dark, { transition = false } = {}) {
  const el = document.documentElement
  if (transition) el.classList.add('theme-transition')
  isDark.value = dark
  el.classList.toggle('light-theme', !dark)
  localStorage.setItem('theme', dark ? 'dark' : 'light')
  if (transition) {
    setTimeout(() => el.classList.remove('theme-transition'), 350)
  }
}

export function useTheme() {
  function setTheme(theme) {
    applyTheme(theme === 'dark', { transition: true })
  }

  function toggleTheme() {
    applyTheme(!isDark.value, { transition: true })
  }

  // 从 localStorage 恢复主题（仅首个调用者生效, 无过渡, 不重复写入）
  function initTheme() {
    if (_initialized) return
    _initialized = true
    const saved = localStorage.getItem('theme')
    const dark = saved !== 'light'
    isDark.value = dark
    document.documentElement.classList.toggle('light-theme', !dark)
  }

  return { isDark, setTheme, toggleTheme, initTheme }
}
