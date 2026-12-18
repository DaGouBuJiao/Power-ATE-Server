import { useShellResource } from './lifecycle.js'

const ALT_SHORTCUTS = Object.freeze({
  c: 'copyTable', a: 'selectAll', d: 'deleteSelected', h: '__help',
  e: 'exportChart', p: 'printTable', f: 'focusSearch', g: 'gotoRow',
  l: '__theme', q: 'checkIntegrity', t: 'toggleTestMode', r: 'resetConfig',
})
const CTRL_SHORTCUTS = Object.freeze({ S: 'exportSnapshot', D: 'connectPD', M: 'genMock' })

export function createShellShortcuts({ isRunning, requestStop, emitShortcut,
  toggleHelp, toggleTheme, toggleFps, target = globalThis.window }) {
  let active = false
  let disposed = false

  function onKeydown(e) {
    if (!active || e.defaultPrevented
      || e.target?.closest?.('[role="dialog"],[aria-modal="true"]')) return
    // Esc retains priority over the input guard.
    if (e.key === 'Escape' && isRunning()) {
      e.preventDefault()
      requestStop()
      return
    }
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target?.tagName)) return
    if (e.altKey && e.shiftKey && !e.ctrlKey) {
      const action = ALT_SHORTCUTS[e.key.toLowerCase()]
      if (action) {
        e.preventDefault()
        if (action === '__help') toggleHelp()
        else if (action === '__theme') toggleTheme()
        else emitShortcut(action)
      }
      return
    }
    if (e.ctrlKey && e.shiftKey && !e.altKey) {
      if (CTRL_SHORTCUTS[e.key]) {
        e.preventDefault()
        emitShortcut(CTRL_SHORTCUTS[e.key])
      } else if (e.key === 'F') {
        e.preventDefault()
        toggleFps()
      }
      return
    }
    const action = { Delete: 'deleteSelected', ArrowUp: 'navigateUp', ArrowDown: 'navigateDown' }[e.key]
    if (action) {
      e.preventDefault()
      emitShortcut(action)
    }
  }

  function onBeforeUnload(e) {
    if (active && isRunning()) {
      e.preventDefault()
      e.returnValue = '测试正在运行，确定要离开吗？'
    }
  }
  function start() {
    if (active || disposed) return
    active = true
    target.addEventListener('keydown', onKeydown)
    target.addEventListener('beforeunload', onBeforeUnload)
  }
  function dispose() {
    if (disposed) return
    disposed = true
    active = false
    target.removeEventListener('keydown', onKeydown)
    target.removeEventListener('beforeunload', onBeforeUnload)
  }
  return { start, dispose, onKeydown, onBeforeUnload }
}

export function useShellShortcuts(options) {
  return useShellResource(createShellShortcuts(options))
}
