// Native navigation is owned by CadUI; browser refresh/close needs its own guard.
export function installEditedUnloadGuard(target, getState) {
  function beforeUnload(event) {
    const state = getState()
    if (!state || !(state.dirty || state.hasDrafts || state.busy || state.saving)) return
    event.preventDefault()
    event.returnValue = ''
  }
  target.addEventListener('beforeunload', beforeUnload)
  return () => target.removeEventListener('beforeunload', beforeUnload)
}
