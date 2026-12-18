/** Pure request construction: preserves current form values and protocol units. */
export function buildRippleRequest({ vf, usePd, pdVList, testCurrents, pdGroups = [] }, state) {
  const config = {
    vf_groups: vf,
    use_pd: usePd,
    pd_v_list: pdVList,
    test_currents: testCurrents,
    pd_groups: pdGroups,
    fast_charge_protocol: state.fastChargeProtocol,
    ...state.scopeParams,
  }
  for (const [key, value] of [['sample_interval_s', state.sampleInterval], ['measurement_timeout_s', state.measurementTimeout], ['max_retries', state.maxRetries]]) if (value !== undefined) config[key] = value
  // Older saved/shared forms must not silently restore repeated captures.
  config.sample_count = 1
  return JSON.parse(JSON.stringify(config))
}
