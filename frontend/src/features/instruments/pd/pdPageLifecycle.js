/** pd Page Lifecycle responsibility with explicit per-page ports. */
export function createPdPageLifecycle(context) {
  let statusTimer = null;
  // ==================== 快捷键 Alt+Shift+T ====================
  function onKeydown(e) {
    const tag = e.target.tagName;
    if ((tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') && e.key !== 'Escape') return;
    // Alt+Shift+T: 如果在当前页面, 滚动到顶部 (作为独立路由页面, 快捷键仅做提示)
    if (e.altKey && e.shiftKey && (e.key === 't' || e.key === 'T')) {
      e.preventDefault();
      context.window.scrollTo({
        top: 0,
        behavior: 'smooth'
      });
    }
  }
  function dispose() {
    if (statusTimer) context.clearInterval(statusTimer);
    statusTimer = null;
  }
  return {
    onKeydown,
    get statusTimer() {
      return statusTimer;
    },
    set statusTimer(value) {
      statusTimer = value;
    },
    dispose
  };
}
