import { PD_POWER_PROFILES } from '../../../utils/testConstants.js'
import { efficiencyNumber } from '../efficiencyPresentation.js'

export const ENERGY_PD_VOLTAGES = Object.freeze([5, 9, 12, 15, 20, 28, 36, 48])
export const ENERGY_PD_POWERS = Object.freeze(Object.keys(PD_POWER_PROFILES).map(Number))

export function energyPdProfiles(source) {
  const rows = (Array.isArray(source) ? source : []).map(row => ({
    voltage: row?.voltage, current: row?.current, enabled: row?.enabled !== false,
    custom: row?.custom === true || !ENERGY_PD_VOLTAGES.includes(efficiencyNumber(row?.voltage)),
  }))
  for (const voltage of ENERGY_PD_VOLTAGES) {
    if (!rows.some(row => efficiencyNumber(row.voltage) === voltage)) rows.push({ voltage, current: '', enabled: false, custom: false })
  }
  return rows
}

export function energyPdPreset(power, source) {
  const preset = PD_POWER_PROFILES[power]
  if (!preset) return energyPdProfiles(source)
  return energyPdProfiles(source).map(row => {
    const current = preset[efficiencyNumber(row.voltage)]
    return { ...row, enabled: current !== undefined && !row.custom,
      current: current !== undefined && !row.custom ? current : row.custom ? row.current : '' }
  })
}

export function energyPdPower(source) {
  const active = (Array.isArray(source) ? source : []).filter(row => row?.enabled !== false)
  if (new Set(active.map(row => efficiencyNumber(row.voltage))).size !== active.length) return 0
  return ENERGY_PD_POWERS.find(power => {
    const profile = PD_POWER_PROFILES[power]
    return active.length === Object.keys(profile).length && active.every(row =>
      profile[efficiencyNumber(row.voltage)] !== undefined && efficiencyNumber(row.current) !== null
      && Math.abs(profile[efficiencyNumber(row.voltage)] - efficiencyNumber(row.current)) < 1e-9)
  }) || 0
}
