import { fixedZeroPercentCurrents } from './form.js'

/** Pure request construction: preserves current form values and protocol units. */
export function buildEfficiencyRequest({ vf, pdVList, cur, pdCurrentsMap, pdGroups, loadMode }, state) {
const config = {
    vf_groups: vf,
    pd_v_list: pdVList,
    currents: cur,
    pd_currents: pdCurrentsMap,
    pd_groups: pdGroups,

    use_pd: state.usePD,
    full_load_current: state.fullLoadCurrent,
    use_integ: state.useInteg,
    integ_wait: state.integWait,
    use_pm_integ: state.pmInteg,
    pm_integ_s: state.pmIntegS,
    use_thd_pf: true,
    fast_mode: state.fastMode,
    load_mode: loadMode,
    use_warmup: state.useWarmup,
    warmup_min_time: state.minAgingTime,
    warmup_pd_voltage: state.pdVoltage,
    warmup_pd_current: state.pdCurrent,
    fast_charge_protocol: state.fastChargeProtocol,
    pd_rated_power: state.pdRatedPower,
    protocol_rated_powers: state.protocolRatedPowers ? { ...state.protocolRatedPowers } : undefined,
    pd_pcts: state.pdPcts.map(pct => ({ val: pct.val, checked: pct.checked })),
    // 修复166续81①: 整表下发 — 满载列与百分比格可独立编辑, 后端以本结构为准
    // 对齐 100% 列 (消除历史矛盾态: 满载 2.5 但 100% 格 2.75 时测试点与显示不符)
    pd_table: state.pdRows.map(r => ({ id: r.id, v: r.v, checked: r.checked, fullLoad: r.fullLoad, currents: fixedZeroPercentCurrents(r.currents, state.pdPcts) })),
    qc_table: state.qcRows.map(r => ({ v: r.v, checked: r.checked, fullLoad: r.fullLoad, currents: fixedZeroPercentCurrents(r.currents, state.pdPcts) })),
    ufcs_full_load: state.ufcsFullLoad,
    ufcs_voltage: state.ufcsVoltage,
  }
  return config
}
