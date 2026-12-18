import { createScreenshotModal } from '../../screenshots/modal.js'
export function createDynamicScreenshot({ screenshotToUrl } = {}) { return createScreenshotModal({ toUrl: screenshotToUrl }) }
