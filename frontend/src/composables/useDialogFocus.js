import { nextTick, onBeforeUnmount, unref, watch } from 'vue'

const stacks = new WeakMap()
const focusableSelector = 'button,input:not([type="hidden"]),select,textarea,a[href],[tabindex]:not([tabindex="-1"])'

/** Focus belongs to the top visible dialog; background shortcuts never consume it. */
export function createDialogFocus({ getDialog, onEscape, document: doc = globalThis.document }) {
  let active = false
  let disposed = false
  let opener = null
  let dialog = null
  const stack = doc ? (stacks.get(doc) || []) : []
  if (doc) stacks.set(doc, stack)
  const top = () => stack[stack.length - 1] === controller
  const usable = node => !!node && node.isConnected !== false && !node.disabled
    && !node.closest?.('[inert],[hidden],[aria-hidden="true"]')
    && (typeof node.getClientRects !== 'function' || node.getClientRects().length > 0)
  const targets = () => [...(dialog?.querySelectorAll(focusableSelector) || [])].filter(usable)
  const focus = node => { if (usable(node)) node.focus?.({ preventScroll: true }) }

  function onKeydown(event) {
    if (!active || disposed || !top() || event.defaultPrevented) return
    if (event.key === 'Escape') {
      event.preventDefault()
      event.stopPropagation()
      onEscape?.()
      return
    }
    if (event.key !== 'Tab' || event.altKey || event.ctrlKey || event.metaKey) return
    const elements = targets()
    if (!elements.length) {
      event.preventDefault()
      focus(dialog)
      return
    }
    const index = elements.indexOf(doc.activeElement)
    if (index < 0 || (!event.shiftKey && index === elements.length - 1)
      || (event.shiftKey && index === 0)) {
      event.preventDefault()
      focus(event.shiftKey ? elements[elements.length - 1] : elements[0])
    }
  }
  function open() {
    if (disposed || active || !doc) return
    dialog = getDialog()
    if (!dialog) return
    opener = doc.activeElement
    active = true
    stack.push(controller)
    doc.addEventListener('keydown', onKeydown)
    const preferred = dialog.querySelector('[data-dialog-autofocus],input:not([type="hidden"]),.modal-close,.tb-close,.confirm-cancel,[data-dialog-close]')
    focus(usable(preferred) ? preferred : targets()[0] || dialog)
  }
  function close() {
    if (!active) return
    const wasTop = top()
    active = false
    doc.removeEventListener('keydown', onKeydown)
    const index = stack.indexOf(controller)
    if (index >= 0) stack.splice(index, 1)
    if (wasTop) focus(opener)
    opener = null
    dialog = null
  }
  function dispose() {
    if (disposed) return
    close()
    disposed = true
  }
  const controller = { open, close, dispose, onKeydown }
  return controller
}

export function useDialogFocus(visible, dialogRef, options = {}) {
  const controller = createDialogFocus({ ...options, getDialog: () => unref(dialogRef) })
  let generation = 0
  let disposed = false
  const stop = watch(() => typeof visible === 'function' ? visible() : unref(visible), async shown => {
    const current = ++generation
    if (!shown) { controller.close(); return }
    await nextTick()
    if (!disposed && current === generation) controller.open()
  }, { immediate: true, flush: 'post' })
  onBeforeUnmount(() => { disposed = true; generation++; stop(); controller.dispose() })
  return controller
}
