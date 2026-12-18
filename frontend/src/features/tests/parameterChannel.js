import { canonicalTestType } from './registry.js'

export function matchesParameterChannel(value, type, legacy = false) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false
  return value.test_type ? canonicalTestType(value.test_type) === canonicalTestType(type) : !legacy
}

export function selectParameterSnapshot(state, type, legacyTypes = []) {
  const value = state['params:' + type]
  if (matchesParameterChannel(value, type)) return value
  for (const legacyType of legacyTypes) {
    const oldValue = state['params:' + legacyType]
    if (matchesParameterChannel(oldValue, type, true)) return oldValue
  }
  return null
}
