import { onMounted, onUnmounted } from 'vue'
import { useToast } from './useToast'
import { useAPI } from './useAPI'
import { useSharedUI } from './useSharedUI'
import { matchesParameterChannel, selectParameterSnapshot } from '../features/tests/parameterChannel.js'

/**
 * 多客户端测试参数同步 (共享前端架构)
 *
 * 任一客户端修改测试表单 (输入/勾选/切换) 时, 通过共享状态通道发布
 * 'params:<test_type>' 键, 其他客户端实时收到并回填表单; 新客户端挂载时
 * 从共享快照 (GET /api/ui/state) 恢复现场, 兼容旧的 /api/ui/params 快照。
 *
 * 防回显: publishParams 在发布前与共享快照做值比较, 回填触发的 watch
 * 因值相同不会再次发布, 多端循环广播自然收敛。
 *
 * 用法:
 *   const { publishParams } = useUISync('efficiency', (params) => { ...回填表单... })
 *   // 页面 watch 表单变化后调用: publishParams(collectParams())
 */
export function useUISync(testType, applyParams, options = {}) {
  const shared = useSharedUI()
  const { showToast } = useToast()
  const { get } = useAPI()
  const key = 'params:' + testType

  const legacyTypes = options.legacyTypes || []
  const off = []
  let disposed = false
  const active = () => !disposed && (!options.isActive || options.isActive())

  async function fetchLegacySnapshot() {
    try {
      const r = await get('/api/ui/params?test_type=' + encodeURIComponent(testType))
      if (r && r.ok && r.params && Object.keys(r.params).length > 0) {
        return r.params
      }
    } catch (e) {
      // 无快照或网络异常: 保持本地表单默认值, 不打扰用户
    }
    return null
  }

  async function applyRemote(value, notify = true, legacy = false) {
    if (!active() || !matchesParameterChannel(value, testType, legacy) || Object.keys(value).length === 0) return
    applyParams(value)
    if (notify) showToast('测试参数已由其他用户更新', 'info')
  }

  onMounted(async () => {
    // 优先使用共享通道快照 (实时), 缺失时回退旧 /api/ui/params 快照 (兼容历史)
    await shared.ready
    if (!active()) return
    const snapshot = () => selectParameterSnapshot(shared.state, testType, legacyTypes)
    let snap = snapshot()
    if (!snap) {
      const fallback = await fetchLegacySnapshot()
      snap = snapshot() || fallback
    }
    if (!active()) return
    if (snap) applyRemote(snap, false)
    if (!active()) return
    off.push(shared.subscribe(key, (value) => { applyRemote(value, true) }))
    for (const legacyType of legacyTypes) off.push(shared.subscribe('params:' + legacyType, (value) => { applyRemote(value, true, true) }))
  })

  onUnmounted(() => {
    disposed = true
    off.forEach(unsubscribe => unsubscribe())
  })

  /**
   * 发布当前表单参数到共享通道 (实时同步给所有用户)。
   * 与共享快照值相同则跳过 (防远程回填触发回显循环)。
   */
  function publishParams(params) {
    if (!active() || !params || typeof params !== 'object') return
    const cur = shared.state[key]
    try {
      if (cur && JSON.stringify(cur) === JSON.stringify(params)) return
    } catch (e) {
      // 序列化异常 (含循环引用等): 跳过比较直接发布
    }
    shared.publish(key, params)
  }

  return { publishParams }
}
