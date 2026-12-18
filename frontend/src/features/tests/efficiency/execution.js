import { buildEfficiencyRequest } from './request.js'
import { efficiencyCurrentValue } from './form.js'

/** Validate the form snapshot once; shared/persisted parameters use the same collector. */
export function efficiencyStartPlan(state, form) {
  if (!state.usePD.value && state.testMode.value === 'sweep') {
    const start = parseFloat(state.sweepStart.value), end = parseFloat(state.sweepEnd.value), step = parseFloat(state.sweepStep.value)
    if (![start, end, step].every(Number.isFinite) || step <= 0 || end <= start) return { error: '请配置有效的扫描参数' }
  }
  const snapshot = form.collectEfficiencyParams()
  if (!snapshot.vf_groups.length) return { error: '请配置至少一组电压/频率' }
  if (state.usePD.value && !snapshot.pd_v_list.length) return { error: '快充模式: 请勾选至少一个电压并配置电流' }
  if (!snapshot.currents.length) return { error: '请配置至少一个电流点' }
  if (state.usePD.value) {
    for (const [index, group] of snapshot.pd_groups.entries()) {
      if (group.currents.some(value => efficiencyCurrentValue(value) === null)) {
        return { error: `${String(state.fastChargeProtocol.value).toUpperCase()} ${group.v}V 第${index + 1}组：所选电流需为 0～30A 的有限数值，请检查空白或超限电流` }
      }
    }
  } else if (snapshot.currents.some(value => efficiencyCurrentValue(value) === null)) {
    return { error: '所选电流需为 0～30A 的有限数值，请检查空白或超限电流' }
  }
  // Retired page switches must not be re-enabled by old local/shared/backup values.
  const values = { ...Object.fromEntries(Object.entries(state).map(([key, value]) => [key, value.value])), pmInteg: false, fastMode: false }
  return { config: buildEfficiencyRequest({ vf: snapshot.vf_groups, pdVList: snapshot.pd_v_list, cur: snapshot.currents, pdCurrentsMap: snapshot.pd_currents, pdGroups: snapshot.pd_groups, loadMode: snapshot.load_mode }, values) }
}

/** Task admission and rollback only; instrument actions belong to the backend. */
export function createEfficiencyExecution({ state, form, session, records, chartController, hasTHD, selectedIds, confirm, discardBackup, fetchGroupStats }) {
  async function startTest() {
    if (session.running.value) return
    discardBackup()
    if (records.value.length && !await confirm('当前已有 ' + records.value.length + ' 条记录。\n开始新测试将清空现有数据，确定继续？')) return
    const plan = efficiencyStartPlan(state, form)
    if (plan.error) return session.rejectStart(plan.error)
    const previous = { records: records.value.slice(), datasets: chartController.datasets, thd: hasTHD.value, selection: selectedIds.value }
    const restore = () => { records.value = previous.records; chartController.datasets = previous.datasets; hasTHD.value = previous.thd; selectedIds.value = previous.selection }
    session.begin()
    try {
      records.value = []; chartController.datasets = {}; hasTHD.value = false; selectedIds.value = new Set()
      const response = await session.postStart(plan.config)
      if (!response.ok) { restore(); session.failStart('启动失败: ' + (response.error || '未知错误')); return }
      session.announceStart(response, '启动测试...')
    } catch (error) { restore(); session.failStart(error) }
  }
  async function stopTest() { if (session.running.value) return session.stop() }
  function onTestDone() { chartController.cancelPending(); chartController.updateChart(); fetchGroupStats() }
  return { startTest, stopTest, onTestDone }
}
