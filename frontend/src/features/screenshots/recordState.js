import { screenshotToUrl } from './path.js'

const PENDING = new Set(['pending', 'queued', 'capturing', 'saving'])
const FAILED = new Set(['failed', 'error'])

/** Read-only projection: a measured point and its screenshot are separate outcomes. */
export function screenshotRecordState(record = {}) {
  if (!record || typeof record !== 'object') record = {}
  const row = record.readings && typeof record.readings === 'object'
    ? { ...record.readings, ...record } : record
  const declared = typeof row.screenshot_status === 'string' ? row.screenshot_status.toLowerCase() : ''
  const source = screenshotToUrl(row.screenshot)
  const rawError = row.screenshot_error
  const error = typeof rawError === 'string' ? rawError
    : typeof rawError?.message === 'string' ? rawError.message : ''
  return { source, error, status: PENDING.has(declared) ? 'saving'
    : FAILED.has(declared) ? 'failed' : declared === 'disabled' ? 'disabled' : declared === 'skipped' ? 'skipped'
      : source ? 'ready' : 'empty' }
}

export function screenshotStatusLabel(status) {
  return { saving: '截图保存中', failed: '截图采集失败', disabled: '未启用截图', skipped: '本点未采集截图', ready: '预览截图', empty: '未生成截图' }[status] || '预览截图'
}
