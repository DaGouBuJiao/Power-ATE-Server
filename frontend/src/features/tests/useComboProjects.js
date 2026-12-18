import { ref } from 'vue'
import { useAPI } from '../../composables/useAPI.js'
import { downloadBlob } from '../../utils/download.js'
import { serializeSteps } from './freecombo/model.js'

const CACHE_KEY = 'freecombo_projects'
const clone = value => JSON.parse(JSON.stringify(value))
const isSteps = rows => Array.isArray(rows) && rows.every(row => row && !Array.isArray(row) && typeof row === 'object' && typeof row.type === 'string' && (!['loop', 'sweep'].includes(row.type) || isSteps(row.steps)))
const isLibrary = value => value && !Array.isArray(value) && typeof value === 'object' && Object.values(value).every(isSteps)

/** Canonical shared library, with explicit legacy-cache import and offline view. */
export function useComboProjects(steps, status, { isActive = () => true } = {}) {
  const { get, post, delete: remove } = useAPI()
  const projects = ref({}), projName = ref(''), loadName = ref(''), pending = ref(false)
  const cachedCount = ref(0)
  function readCache() { try { const data = JSON.parse(localStorage.getItem(CACHE_KEY) || '{}'); return isLibrary(data) ? data : {} } catch { return {} } }
  function cache() { try { localStorage.setItem(CACHE_KEY, JSON.stringify(projects.value)) } catch { /* Optional local cache. */ } }
  async function operation(action, success) {
    if (pending.value || !isActive()) return false
    pending.value = true
    try { await action(); if (isActive() && success) status.value = success; return true }
    catch (error) { if (isActive()) status.value = error.message; return false }
    finally { if (isActive()) pending.value = false }
  }
  function accepted(response, label) { if (response?.ok !== true) throw new Error(label + ': ' + (response?.error || '请求未被接受')) }
  async function loadProjects() {
    const local = readCache()
    return operation(async () => {
      try {
        const response = await get('/api/freecombo/projects')
        if (!isActive()) return
        accepted(response, '项目库加载失败')
        if (!isLibrary(response.projects)) throw new Error('项目库响应格式错误')
        projects.value = response.projects
        cachedCount.value = Object.keys(local).filter(name => !(name in projects.value)).length
        // Preserve old cache until the user explicitly imports its missing entries.
        if (!cachedCount.value) cache()
      } catch (error) {
        if (!isActive()) return
        projects.value = local
        throw new Error('共享项目库不可用，显示本地缓存: ' + error.message)
      }
    })
  }
  async function saveProject() {
    const name = projName.value.trim()
    if (!name) { status.value = '请填写项目名称'; return false }
    if (!steps.value.length) { status.value = '步骤为空, 无法保存'; return false }
    const rows = serializeSteps(steps.value)
    return operation(async () => {
      accepted(await post('/api/freecombo/projects', { name, steps: rows }), '保存失败')
      if (!isActive()) return
      projects.value = { ...projects.value, [name]: rows }; cache()
    }, '已保存到共享项目库: ' + name)
  }
  function loadProject() {
    const name = loadName.value
    if (!isActive() || !name || !projects.value[name]) return
    steps.value = clone(projects.value[name]); projName.value = name; status.value = '已加载项目: ' + name
  }
  async function deleteProject() {
    const name = loadName.value
    if (!name) return false
    return operation(async () => {
      accepted(await remove('/api/freecombo/projects', { name }), '删除失败')
      if (!isActive()) return
      const next = { ...projects.value }; delete next[name]
      projects.value = next; loadName.value = ''; cache()
    }, '已从共享项目库删除: ' + name)
  }
  async function renameProject() {
    const oldName = loadName.value, newName = projName.value.trim()
    if (!oldName || !newName || oldName === newName) { status.value = '请加载项目并填写不同的新名称'; return false }
    return operation(async () => {
      accepted(await post('/api/freecombo/projects/rename', { old_name: oldName, new_name: newName }), '重命名失败')
      if (!isActive()) return
      const next = { ...projects.value, [newName]: projects.value[oldName] }; delete next[oldName]
      projects.value = next; loadName.value = newName; cache()
    }, '已重命名: ' + oldName + ' → ' + newName)
  }
  async function importLibrary(data) {
    if (!isLibrary(data)) { status.value = '导入失败: 项目必须是名称到步骤数组的 JSON 对象'; return false }
    return operation(async () => {
      let imported = 0
      for (const [name, rows] of Object.entries(data)) {
        if (!isActive()) return
        const serialized = serializeSteps(rows)
        accepted(await post('/api/freecombo/projects', { name, steps: serialized }), '导入失败')
        if (!isActive()) return
        projects.value = { ...projects.value, [name]: serialized }; imported++
      }
      cache(); cachedCount.value = 0; status.value = '已导入 ' + imported + ' 个项目到共享库'
    })
  }
  async function importProjects(event) {
    const file = event.target.files?.[0]
    if (!file) return
    try { await importLibrary(JSON.parse(await file.text())) }
    catch { if (isActive()) status.value = '导入失败: JSON 解析错误' }
    finally { event.target.value = '' }
  }
  function importCache() { const local = readCache(); return importLibrary(Object.fromEntries(Object.entries(local).filter(([name]) => !(name in projects.value)))) }
  function exportProjects() { downloadBlob(new Blob([JSON.stringify(projects.value, null, 2)], { type: 'application/json' }), 'freecombo_projects.json') }
  return { projects, projName, loadName, pending, cachedCount, loadProjects, saveProject, loadProject, deleteProject, renameProject, importProjects, importCache, exportProjects }
}
