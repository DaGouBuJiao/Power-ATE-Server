import { TYPE_LABEL, mk } from '../freeComboCatalog.js'
import { CASE_LABELS } from '../testCases/catalog.js'

export const clone = (x) => JSON.parse(JSON.stringify(x))

export function typeLabel(step) { return step.type === 'test_case' ? CASE_LABELS[step.case_type] || '测试用例' : TYPE_LABEL[step.type] || step.type }

// UI identity follows the object through moves; no editor IDs enter saved JSON.
const identities = new WeakMap()
let nextIdentity = 0
export function stepKey(step) {
  if (!identities.has(step)) identities.set(step, 'fc-step-' + ++nextIdentity)
  return identities.get(step)
}

export function fmtReadings(d) {
  if (!d || typeof d !== 'object') return '--'
  const keys = Object.keys(d)
  if (!keys.length) return '--'
  return keys.map(k => {
    const v = d[k]
    if (v == null) return k + '=-'
    return k + '=' + (typeof v === 'number' ? (Number.isFinite(v) ? Math.round(v * 10000) / 10000 : '--') : typeof v === 'object' ? JSON.stringify(v) : v)
  }).join(', ')
}

export function add(arr, type) { arr.push(mk(type)) }

export function remove(arr, i) { arr.splice(i, 1) }

export function dup(arr, i) { arr.splice(i + 1, 0, clone(arr[i])) }

export function move(arr, i, d) {
  const j = i + d
  if (j < 0 || j >= arr.length) return
  const t = arr[i]; arr[i] = arr[j]; arr[j] = t
}

export function serializeSteps(rows) {
  const out = clone(rows)
  const walk = (arr) => {
    for (const s of arr) {
      if (s.type === 'action' && s.instrument === 'scope' && s.action === 'measure_multi' && typeof s.params?.channels === 'string') {
        s.params.channels = s.params.channels.split(',').map(t => {
          const i = t.indexOf(':')
          if (i <= 0) return null
          return { channel: Number(t.slice(0, i).trim()), param: t.slice(i + 1).trim() }
        }).filter(x => x && !Number.isNaN(x.channel) && x.channel > 0 && x.param)
      }
      if (s.type === 'test_case' && s.config && typeof s.config === 'object') delete s.config.total
      if ((s.type === 'loop' || s.type === 'sweep') && Array.isArray(s.steps)) walk(s.steps)
    }
  }
  walk(out)
  return out
}
