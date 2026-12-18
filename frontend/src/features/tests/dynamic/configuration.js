import { restoreProtocolRatedPowers } from '../../../utils/protocolPower.js'
import { createWaveConfiguration, scopeFieldMap } from '../ripple/workflow.js'
export function createDynamicConfiguration(options) {
  const restorePower = snapshot => {
    options.state.protocolRatedPowers.value = restoreProtocolRatedPowers({
      protocol: options.state.fastChargeProtocol.value,
      legacyPower: snapshot.test_currents && !snapshot.protocol_rated_powers ? 0 : snapshot.pd_rated_power,
      powers: snapshot.protocol_rated_powers,
      tables: { pd: snapshot.pd_dynamic_rows, qc: snapshot.qc_dynamic_rows },
      pcts: options.state.pdPcts?.value || [],
      current: options.state.protocolRatedPowers.value,
    })
  }
  return createWaveConfiguration({ ...options, restorePower, normalize: () => { options.state.scopeCoupling.value = 'DC'; options.state.sampleCount.value = 1; options.state.cycles.value = 1 }, key: 'config_dynamic', fieldMap: {
    vf_groups: 'vfGroups', test_mode: 'testMode', rated_current: 'ratedCurrent', cur_low: 'curLow', cur_high: 'curHigh',
    pd_dynamic_rows: 'pdDynamicRows', pd_rated_power: 'pdRatedPower', protocol_rated_powers: 'protocolRatedPowers', fast_charge_protocol: 'fastChargeProtocol',
    qc_dynamic_rows: 'qcDynamicRows', ufcs_voltage: 'ufcsVoltage', ufcs_cur_low: 'ufcsCurLow', ufcs_cur_high: 'ufcsCurHigh',
    sample_interval_s: 'sampleInterval', measurement_timeout_s: 'measurementTimeout', sample_count: 'sampleCount', max_retries: 'maxRetries', cycles: 'cycles',
    freq_hz: 'freqHz', duty_pct: 'dutyPct', slew_a_per_us: 'slewRate', slew_automatic: 'slewAutomatic', ...scopeFieldMap,
  } })
}
