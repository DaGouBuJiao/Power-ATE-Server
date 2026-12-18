import { computed, nextTick, ref, watch } from 'vue'
import { useShellResource } from './lifecycle.js'

export function createFloatingPanel({ target = globalThis.document,
  viewport = target?.defaultView || globalThis.window,
  getPanel = () => target?.querySelector?.('.dashboard-float'),
  ResizeObserver = viewport?.ResizeObserver } = {}) {
  const dashboardMinimized = ref(true)
  const position = ref({ x: 0, y: 0 })
  let dragging = false
  let moved = false
  let origin = null
  let dragElement = null
  let started = false
  let disposed = false
  let scheduled = false
  let stopWatching = null
  let observer = null
  let observedElement = null
  const floatStyle = computed(() => {
    if (position.value.x === 0 && position.value.y === 0) return {}
    return { left: position.value.x + 'px', top: position.value.y + 'px', right: 'auto', bottom: 'auto' }
  })
  function bounds() {
    const visual = viewport?.visualViewport
    const width = visual?.width || viewport?.innerWidth || target?.documentElement?.clientWidth
    const height = visual?.height || viewport?.innerHeight || target?.documentElement?.clientHeight
    if (!(Number.isFinite(width) && width > 0 && Number.isFinite(height) && height > 0)) return null
    return { left: visual?.offsetLeft || 0, top: visual?.offsetTop || 0, width, height }
  }
  function constrain(point, element) {
    const box = bounds()
    if (!box) return point
    const rect = element.getBoundingClientRect()
    const width = rect.width ?? Math.max(0, (rect.right || 0) - rect.left)
    const height = rect.height ?? Math.max(0, (rect.bottom || 0) - rect.top)
    const left = box.left + Math.min(8, box.width / 2)
    const top = box.top + Math.min(8, box.height / 2)
    // If a panel exceeds the visible height, keep its header and close control reachable.
    return { x: Math.max(left, Math.min(point.x, box.left + box.width - 8 - width)),
      y: Math.max(top, Math.min(point.y, box.top + box.height - 8 - height)) }
  }
  function observe(element) {
    if (observedElement === element) return
    observer?.disconnect()
    observedElement = element
    if (element && ResizeObserver) {
      observer ||= new ResizeObserver(scheduleClamp)
      observer.observe(element)
    }
  }
  function scheduleClamp() {
    if (!started || disposed || dashboardMinimized.value || scheduled) return
    scheduled = true
    nextTick().then(() => {
      scheduled = false
      if (disposed || !started || dashboardMinimized.value) return
      const element = getPanel()
      observe(element)
      if (!element) return
      const rect = element.getBoundingClientRect()
      const point = { x: rect.left, y: rect.top }
      const next = constrain(point, element)
      // Preserve the default bottom/right dock until moving it is actually necessary.
      if (next.x !== point.x || next.y !== point.y) position.value = next
    })
  }
  function stopDrag() {
    dragging = false
    moved = false
    origin = dragElement = null
    target.removeEventListener('mousemove', onDrag)
    target.removeEventListener('mouseup', stopDrag)
  }
  function startDrag(e) {
    if (disposed || ['BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'IMG'].includes(e.target.tagName)
      || e.target.closest?.('button,input,select,textarea,img')) return
    const element = e.currentTarget.closest('.dashboard-float')
    if (!element) return
    stopDrag()
    const rect = element.getBoundingClientRect()
    origin = { x: e.clientX, y: e.clientY, posX: rect.left, posY: rect.top }
    dragElement = element
    dragging = true
    target.addEventListener('mousemove', onDrag)
    target.addEventListener('mouseup', stopDrag)
  }
  function onDrag(e) {
    if (!dragging) return
    const dx = e.clientX - origin.x, dy = e.clientY - origin.y
    // The existing 4px threshold leaves header clicks and slight jitter intact.
    if (!moved && Math.abs(dx) < 4 && Math.abs(dy) < 4) return
    moved = true
    position.value = constrain({ x: origin.posX + dx, y: origin.posY + dy }, dragElement)
  }
  function start() {
    if (started || disposed) return
    started = true
    viewport?.addEventListener?.('resize', scheduleClamp)
    viewport?.visualViewport?.addEventListener?.('resize', scheduleClamp)
    viewport?.visualViewport?.addEventListener?.('scroll', scheduleClamp)
    stopWatching = watch(dashboardMinimized, minimized => {
      if (minimized) { stopDrag(); observe(null) }
      else scheduleClamp()
    }, { flush: 'post' })
    scheduleClamp()
  }
  function dispose() {
    if (disposed) return
    disposed = true
    started = false
    stopWatching?.()
    viewport?.removeEventListener?.('resize', scheduleClamp)
    viewport?.visualViewport?.removeEventListener?.('resize', scheduleClamp)
    viewport?.visualViewport?.removeEventListener?.('scroll', scheduleClamp)
    observe(null)
    stopDrag()
  }
  return { dashboardMinimized, floatStyle, startDrag, stopDrag, start, dispose }
}

export function useFloatingPanel(options) {
  return useShellResource(createFloatingPanel(options))
}
