// The Android workspace keeps the same Vue controllers and uses an empty route
// to deactivate them while another native screen is visible.
export const MOBILE_WORKSPACE = typeof window !== 'undefined'
  && new URLSearchParams(window.location.search).get('pt_mobile') === '1'

export const DESKTOP_CACHED_VIEWS = [
  'Calculator', 'Efficiency', 'Ripple', 'Dynamic', 'WaveformTest', 'CpScan', 'Assistant', 'AiTools', 'Drawings',
]

export const MOBILE_CACHED_VIEWS = [
  ...DESKTOP_CACHED_VIEWS, 'Dashboard', 'Settings', 'Aging', 'FreeCombo',
]
