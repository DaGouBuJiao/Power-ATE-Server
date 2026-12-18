import { restoreProtocolRatedPowers } from '../../../utils/protocolPower.js'
import { createWaveConfiguration, scopeFieldMap } from './workflow.js'
import { normalizeRippleZeroLoad } from './zeroLoad.js'
export function createRippleConfiguration(options) {
  const restorePower = snapshot => {
    options.state.protocolRatedPowers.value = restoreProtocolRatedPowers({
      protocol: options.state.fastChargeProtocol.value,
      legacyPower: snapshot.test_currents && !snapshot.protocol_rated_powers ? 0 : snapshot.pd_rated_power,
      powers: snapshot.protocol_rated_powers,
      tables: { pd: snapshot.pd_rows, qc: snapshot.qc_rows },
      pcts: options.state.pdPcts?.value || [],
      current: options.state.protocolRatedPowers.value,
    })
  }
  return createWaveConfiguration({ ...options, restorePower, normalize: () => { normalizeRippleZeroLoad(options.state); options.state.sampleCount.value = 1 }, key: 'config_ripple', fieldMap: {
    vf_groups: 'vfGroups', test_mode: 'testMode', rated_current: 'ratedCurrent', adapter_currents: 'adapterCurrents',
    pd_rows: 'pdRows', pd_pcts: 'pdPcts', pd_rated_power: 'pdRatedPower', protocol_rated_powers: 'protocolRatedPowers', fast_charge_protocol: 'fastChargeProtocol',
    qc_rows: 'qcRows', ufcs_voltage: 'ufcsVoltage', ufcs_full_load: 'ufcsFullLoad', ufcs_currents: 'ufcsCurrents',
    sample_interval_s: 'sampleInterval', measurement_timeout_s: 'measurementTimeout', sample_count: 'sampleCount', max_retries: 'maxRetries',
    ...scopeFieldMap,
  } })
}
