/** Pure request construction: preserves current form values and protocol units. */
export function buildDynamicRequest({ vf, usePd, pdVList, testCurrents }, state) {
  const config = {
    vf_groups: vf,
    use_pd: usePd,
    pd_v_list: pdVList,
    test_currents: testCurrents,
    fast_charge_protocol: state.fastChargeProtocol,
    ...state.scopeParams,
    // The current driver does not implement dynamic slew control. Archived values are metadata only.
    slew_a_per_us: null,
  }
  for (const [key, value] of [['sample_interval_s', state.sampleInterval], ['measurement_timeout_s', state.measurementTimeout], ['max_retries', state.maxRetries], ['freq_hz', state.freqHz], ['duty_pct', state.dutyPct]]) if (value !== undefined) config[key] = value
  config.sample_count = 1
  config.cycles = 1
  return JSON.parse(JSON.stringify(config))
}
