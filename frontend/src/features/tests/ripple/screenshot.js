import { createScreenshotModal } from '../../screenshots/modal.js'

export function createRippleScreenshot({ screenshotToUrl } = {}) {
  return createScreenshotModal({ toUrl: screenshotToUrl })
}
