import { reactive } from 'vue'
import { useSSE } from './useSSE'
import { useAPI } from './useAPI'
import { tabClientId } from '../features/shell/clientIdentity.js'

/**
 * 共享前端状态通道 (一个用户改动, 所有用户实时显示)
 *
 * 模块级单例: 所有组件共享同一份全局状态与同一连接。
 * - 挂载时拉取后端全量快照 (GET /api/ui/state), 恢复表单参数；页面位置仅保留在当前客户端
 * - 订阅 ui_sync SSE 事件, 收到其他用户变更后更新本地 state 并通知订阅者
 * - publish(key, value) 发布本地变更 (POST /api/ui/state), 后端广播给其他用户
 * - 冲突规则: 最后写入者生效 (LWW); 广播携带来源 client_id, 自身变更不回显
 *
 * 用法:
 *   const shared = useSharedUI()
 *   shared.publish('params:efficiency', params)  // 发布表单变更
 *   const off = shared.subscribe('params:x', (v) => {...})  // 订阅 key 变更
 *   await shared.ready                             // 快照拉取完成
 */
let _instance = null

function _create() {
  const state = reactive({})          // key -> value (全局共享状态)
  const subscribers = {}              // key -> Set<callback(value, from)>
  let storage
  try { storage = globalThis.sessionStorage } catch { /* Storage can be restricted. */ }
  const clientId = tabClientId(storage)
  let resolveReady = null

  const ready = new Promise((resolve) => { resolveReady = resolve })

  function handleSync(data) {
    if (!data || typeof data.key !== 'string') return
    // 自身发布的变更已在本地应用, 跳过回显
    if (data.from && data.from === clientId) return
    state[data.key] = data.value
    const cbs = subscribers[data.key]
    if (cbs) cbs.forEach(cb => {
      try { cb(data.value, data.from) } catch (e) { console.error('ui_sync listener error:', e) }
    })
  }

  async function init() {
    // 单例常驻: 订阅不随组件卸载取消 (useSharedUI 为全局通道)
    const { onMessage } = useSSE()
    onMessage('ui_sync', handleSync)
    try {
      const { get } = useAPI()
      const rState = await get('/api/ui/state')
      if (rState && rState.ok && rState.state && typeof rState.state === 'object') {
        for (const [key, value] of Object.entries(rState.state)) {
          // An SSE update or local edit can land while the initial GET is in flight.
          if (!Object.prototype.hasOwnProperty.call(state, key)) state[key] = value
        }
      }
    } catch (e) {
      // 快照拉取失败 (服务未就绪等): 保持空状态, 后续 ui_sync 事件仍可同步
    }
    resolveReady()
  }

  function publish(key, value) {
    state[key] = value
    const { post } = useAPI()
    post('/api/ui/state', { key, value, client_id: clientId }).catch(() => {
      // 发布失败 (网络抖动): 本地状态已更新, 待下次变更或刷新时由快照兜底
    })
  }

  function subscribe(key, cb) {
    if (!subscribers[key]) subscribers[key] = new Set()
    subscribers[key].add(cb)
    return () => { subscribers[key]?.delete(cb) }
  }

  init()  // 幂等: 单例只初始化一次

  return {
    state, publish, subscribe, ready, clientId,
  }
}

export function useSharedUI() {
  if (!_instance) _instance = _create()
  return _instance
}
