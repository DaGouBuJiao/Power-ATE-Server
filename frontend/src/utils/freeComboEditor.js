// Numeric literals stay numbers; expressions and channel specifications stay text.
// Unlike v-model.number/parseFloat, never consume only a numeric prefix.
export function parseStepValue(text) {
  const value = String(text ?? '')
  const trimmed = value.trim()
  if (/^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(trimmed)) {
    const number = Number(trimmed)
    if (Number.isFinite(number)) return number
  }
  return value
}

export function formatStepValue(value, channels = false) {
  if (value == null) return ''
  if (channels && Array.isArray(value) && value.every(item => item && item.channel != null && item.param != null)) {
    return value.map(item => `${item.channel}:${item.param}`).join(',')
  }
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

export function formatBindings(value) {
  if (value == null) return ''
  if (typeof value !== 'object' || Array.isArray(value)) return String(value)
  // JSON also preserves unusual imported keys containing commas or equals signs.
  return JSON.stringify(value)
}

export function parseBindings(text) {
  const value = String(text ?? '').trim()
  if (!value) return null
  let bindings
  if (value.startsWith('{')) {
    bindings = JSON.parse(value)
    if (!bindings || typeof bindings !== 'object' || Array.isArray(bindings)) {
      throw new Error('绑定需为 JSON 对象或 var=key,var2=key2')
    }
  } else {
    const entries = value.split(',').map(pair => {
      const separator = pair.indexOf('=')
      if (separator <= 0) throw new Error('绑定格式：var=key,var2=key2')
      return [pair.slice(0, separator).trim(), pair.slice(separator + 1).trim()]
    })
    if (new Set(entries.map(([key]) => key)).size !== entries.length) {
      throw new Error('绑定变量名称不可重复')
    }
    bindings = Object.fromEntries(entries)
  }
  if (Object.entries(bindings).some(([key, reading]) => !key.trim() || typeof reading !== 'string' || !reading.trim())) {
    throw new Error('每个绑定需有变量名和读数键名')
  }
  return bindings
}
