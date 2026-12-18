/** Stop acknowledgement keeps controls pending until the final task event. */
export function createStopController({ post, pending, status, canStop = () => true, onAccepted = () => {}, onFailed = () => {} }) {
  let attempt = 0
  async function requestStop() {
    if (pending.value || !canStop()) return false
    const current = ++attempt
    pending.value = true
    try {
      const response = await post('/api/stop', {})
      if (current !== attempt) return true
      if (response?.ok !== true) throw new Error(response?.error || '停止请求未被接受')
      onAccepted(response)
      status.value = '停止请求已发送，正在等待清理完成'
      return true
    } catch (error) {
      if (current !== attempt) return false
      pending.value = false
      status.value = '停止失败: ' + error.message
      onFailed(error)
      return false
    }
  }
  function finishStop() { attempt++; pending.value = false }
  return { stopPending: pending, requestStop, finishStop }
}
