/** Map legacy Windows/Linux screenshot paths to the existing server namespace. */
export function screenshotToUrl(value) {
  if (typeof value !== 'string' || !value.trim()) return ''
  const path = value.replace(/\\/g, '/')
  const match = path.match(/(?:^|\/)screenshots\/(.+)/i)
  return match ? '/screenshots/' + match[1] : ''
}

export function bustScreenshotCache(url, token) {
  const hash = url.indexOf('#')
  const path = hash < 0 ? url : url.slice(0, hash)
  const fragment = hash < 0 ? '' : url.slice(hash)
  return path + (path.includes('?') ? '&' : '?') + '_pt_image=' + encodeURIComponent(token) + fragment
}
