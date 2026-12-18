/** Preserve ordinary event deduplication; an explicit retry replaces that row. */
export function upsertTestRecord(records, incoming) {
  const index = records.findIndex(record => String(record.n) === String(incoming.n))
  if (index >= 0) {
    if (incoming.retry !== true) return { changed: false, replaced: false }
    records[index] = { ...records[index], ...incoming }
    return { changed: true, replaced: true }
  }
  records.push(incoming)
  return { changed: true, replaced: false }
}
