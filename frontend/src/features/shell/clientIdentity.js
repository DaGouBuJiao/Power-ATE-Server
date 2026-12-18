/** A browser-tab identity survives refresh together with its assistant history. */
function generateClientId() {
  // The production LAN uses HTTP; randomUUID is unavailable in that context.
  if (globalThis.crypto?.getRandomValues) {
    const bytes = globalThis.crypto.getRandomValues(new Uint8Array(16))
    return 'c' + Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
  }
  return 'c' + Math.random().toString(36).slice(2) + Date.now().toString(36)
}

export function tabClientId(storage, generate = generateClientId) {
  const key = 'pt_ui_client_id'
  try {
    const existing = storage?.getItem(key)
    if (typeof existing === 'string' && /^[a-zA-Z0-9_-]{8,64}$/.test(existing)) return existing
  } catch { /* Restricted storage still permits an in-memory session. */ }
  const id = generate()
  try { storage?.setItem(key, id) } catch { /* No persistence when storage is disabled. */ }
  return id
}
