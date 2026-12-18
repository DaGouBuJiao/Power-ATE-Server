import { ref } from 'vue'

/** Results are owned by a record snapshot, never by the currently edited form. */
export function createEnergyAssessment({ get, readRecords, readTaskId }) {
  const assessment = ref(null), error = ref(''), loading = ref(false)
  let generation = 0, disposed = false
  const key = () => JSON.stringify(readRecords())
  function invalidate() { generation++; assessment.value = null; error.value = ''; loading.value = false }
  async function load() {
    const current = ++generation, taskId = readTaskId(), snapshot = key()
    assessment.value = null; error.value = ''; loading.value = true
    try {
      const response = await get('/api/energy_efficiency/assessment')
      if (disposed || generation !== current || taskId !== readTaskId() || snapshot !== key()) return false
      if (response?.ok !== true || !response.assessment) throw new Error(response?.error || '判定响应不完整')
      assessment.value = response.assessment
      return true
    } catch (failure) {
      if (!disposed && generation === current) error.value = '判定加载失败：' + failure.message
      return false
    } finally { if (!disposed && generation === current) loading.value = false }
  }
  function dispose() { disposed = true; generation++ }
  return { assessment, error, loading, invalidate, load, dispose }
}
