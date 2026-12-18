import { reactive, watch } from 'vue'
import { createParameterStorage } from '../parameterStorage.js'
import { ENERGY_CONFIG_KEY, energyDefaults, captureEnergyConfiguration, decodeEnergyConfiguration } from './model.js'

export function createEnergyConfiguration({ publish = () => {}, storage = globalThis.localStorage, delay = 400 } = {}) {
  const form = reactive(energyDefaults())
  const persistence = createParameterStorage(ENERGY_CONFIG_KEY, { storage, delay })
  let paused = false, disposed = false, timer = null
  const capture = () => captureEnergyConfiguration(form)
  function apply(value) {
    const decoded = decodeEnergyConfiguration(value)
    if (!decoded || disposed) return false
    clearTimeout(timer); timer = null; paused = true
    try { Object.assign(form, decoded) }
    finally { paused = false }
    persistence.save(capture())
    return true
  }
  function load() { return apply(persistence.load()) }
  function reset() { apply(energyDefaults()); publish(capture()) }
  const unwatch = watch(form, () => {
    if (paused || disposed) return
    persistence.save(capture()); clearTimeout(timer)
    timer = setTimeout(() => { timer = null; if (!disposed) publish(capture()) }, delay)
  }, { deep: true, flush: 'sync' })
  function dispose() { disposed = true; unwatch(); clearTimeout(timer); persistence.flush() }
  return { form, capture, apply, load, reset, dispose, flush: persistence.flush }
}
