import { computed, ref } from 'vue'
import { screenshotToUrl } from './path.js'

export function createScreenshotModal({ toUrl = screenshotToUrl } = {}) {
  const screenshotModal = ref({ show: false, record: null })
  const screenshotUrl = computed(() => screenshotModal.value.show
    ? toUrl(screenshotModal.value.record?.screenshot) : '')
  return {
    screenshotModal, screenshotUrl,
    openScreenshot(record) { screenshotModal.value = { show: true, record } },
    closeScreenshot() { screenshotModal.value = { show: false, record: null } },
  }
}
