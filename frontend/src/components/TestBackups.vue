<template>
  <span class="tb-wrap">
    <!-- 备份列表按钮: 测试运行中禁用 (后端同样拒绝, 双保险) -->
    <button
      class="btn btn-outline btn-sm tb-open"
      type="button"
      :disabled="running"
      :title="running ? '测试进行中，结束后可查看历史备份' : '查看历史备份（近 200 次）'"
      @click="open"
    >💾 历史备份</button>

    <!-- 备份列表弹层 -->
    <teleport to="body">
      <div v-if="visible" class="tb-overlay" @click.self="close">
        <div ref="dialogRef" class="tb-panel" role="dialog" aria-modal="true" :aria-label="label + '历史备份'" tabindex="-1">
          <div class="tb-header">
            <span>历史备份 · {{ label }}</span>
            <button type="button" class="tb-close" aria-label="关闭历史备份" @click="close">✕</button>
          </div>
          <div v-if="loading" class="tb-empty" role="status">正在读取历史备份…</div>
          <div v-else-if="listError" class="tb-error" role="alert">
            <span>{{ listError }}</span>
            <button type="button" class="btn btn-outline btn-sm" @click="refresh">重试</button>
          </div>
          <div v-else-if="list.length === 0" class="tb-empty">暂无历史备份（测试完成后自动保存，近 200 次）</div>
          <div v-else class="tb-list">
            <button
              v-for="(b, i) in list"
              :key="b.file"
              class="tb-item"
              type="button"
              :disabled="running || viewLoading"
              :aria-pressed="b.file === currentFile"
              :class="{ 'tb-active': b.file === currentFile }"
              @click="view(b)"
            >
              <span class="tb-item-main">
                <span class="tb-ts">{{ b.timestamp }}</span>
                <span class="tb-count">{{ b.count }} 条记录</span>
                <span class="tb-tag">#{{ list.length - i }}</span>
              </span>
              <span v-if="paramSummary(b.params)" class="tb-params">
                {{ paramSummary(b.params) }}
              </span>
            </button>
          </div>
          <div v-if="viewLoading" class="tb-feedback" role="status">正在读取记录…</div>
          <div v-else-if="viewError" class="tb-feedback tb-error" role="alert">{{ viewError }}</div>
          <div v-if="viewing" class="tb-viewing">
            <span class="tb-viewing-tip">已载入 {{ currentCount }} 条记录到本页（仅视图，不影响当前数据）</span>
            <button class="btn btn-sm" @click="clearView">恢复当前数据</button>
          </div>
        </div>
      </div>
    </teleport>
  </span>
</template>

<script setup>
import { computed, ref, onBeforeUnmount, onDeactivated } from 'vue'
import { useAPI } from '../composables/useAPI'
import { useDialogFocus } from '../composables/useDialogFocus.js'

const props = defineProps({
  // 归档类型键 (对齐后端 _ARCHIVE_MAP 的 type_label): efficiency/ripple/dynamic/
  // ocp/cpscan/short/vds_primary/vds_secondary/zvs/cs/aging/freecombo
  type: { type: String, required: true },
  label: { type: String, default: '' },
  running: { type: Boolean, default: false },
  selectedFile: { type: String, default: null },
})
const emit = defineEmits(['load', 'clear'])

const { get } = useAPI()
const visible = ref(false)
const loading = ref(false)
const list = ref([])
const activeFile = ref('')
const currentFile = computed(() => props.selectedFile ?? activeFile.value)
const viewing = computed(() => Boolean(currentFile.value))
const currentCount = ref(0)
const listError = ref('')
const viewError = ref('')
const viewLoading = ref(false)
const dialogRef = ref(null)
let listRequest = 0
let viewRequest = 0
let disposed = false
useDialogFocus(visible, dialogRef, { onEscape: close })
onDeactivated(close)
onBeforeUnmount(() => { disposed = true; listRequest++; viewRequest++ })

function paramSummary(params) {
  if (!params || typeof params !== 'object') return ''
  if (props.type === 'freecombo' && params.name) return String(params.name)
  const keys = Object.keys(params)
  if (!keys.length) return ''
  // 挑几个易读字段展示: 电流/电压/模式, 避免输出一长串
  const pick = ['currents', 'pd_v_list', 'cur', 'mode', 'ac_v', 'vf_groups', 'load_points', 'test_currents']
  for (const k of pick) {
    if (params[k] === undefined || params[k] === null) continue
    const v = params[k]
    const s = Array.isArray(v) ? '[' + v.length + '项]' : String(v)
    return k + ': ' + s
  }
  return '参数已保存'
}

async function open() {
  if (props.running) return
  visible.value = true
  await refresh()
}

function close() {
  visible.value = false
  listRequest++
  viewRequest++
  loading.value = false
  viewLoading.value = false
}

async function refresh() {
  const request = ++listRequest
  loading.value = true
  listError.value = ''
  try {
    const r = await get('/api/backups/list?type=' + encodeURIComponent(props.type))
    if (disposed || request !== listRequest || !visible.value) return
    if (!r || r.ok === false || !Array.isArray(r.backups)) throw new Error(r?.error || '备份列表返回异常')
    list.value = r.backups
  } catch (e) {
    if (!disposed && request === listRequest && visible.value) listError.value = e.message || '无法读取备份，请重试'
  } finally {
    if (!disposed && request === listRequest) loading.value = false
  }
}

async function view(b) {
  if (props.running) return
  const request = ++viewRequest
  viewLoading.value = true
  viewError.value = ''
  try {
    const r = await get('/api/backups/view?type=' + encodeURIComponent(props.type) + '&file=' + encodeURIComponent(b.file))
    if (disposed || request !== viewRequest || !visible.value || props.running) return
    if (r && r.ok && r.data && Array.isArray(r.data.records)) {
      emit('load', r.data.records, r.data.params || {}, b.file, r.data.timestamp, r.data.assessment)
      activeFile.value = b.file
      currentCount.value = r.data.records.length
    } else throw new Error(r?.error || '备份记录返回异常')
  } catch (e) {
    if (!disposed && request === viewRequest && visible.value) viewError.value = e.message || '无法读取记录，请重试'
  } finally {
    if (!disposed && request === viewRequest) viewLoading.value = false
  }
}

function clearView() {
  viewRequest++
  viewLoading.value = false
  viewError.value = ''
  emit('clear')
  currentCount.value = 0
  activeFile.value = ''
}
</script>

<style scoped>
.tb-wrap { display: inline-flex; align-items: center; }
.tb-overlay {
  position: fixed; inset: 0; z-index: 20000;
  background: rgba(0, 0, 0, 0.55);
  display: flex; align-items: center; justify-content: center;
}
.tb-panel {
  width: 460px; max-width: 92vw; max-height: 70vh;
  background: var(--bg-card, #1a1d28);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-dialog);
  display: flex; flex-direction: column;
  overflow: hidden;
}
.tb-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 14px 18px;
  font-size: 14px; font-weight: 600;
  border-bottom: 1px solid var(--border-default);
  background: var(--bg-elevated);
}
.tb-close {
  background: none; border: none; color: var(--text-secondary);
  font-size: 15px; cursor: pointer; width: 32px; height: 32px; border-radius: var(--radius-control);
}
.tb-list {
  overflow-y: auto; padding: 8px;
  flex: 1;
}
.tb-item {
  display: block; width: 100%; color: var(--text-primary); background: transparent;
  text-align: left; padding: 12px; border-radius: var(--radius-control); cursor: pointer;
  border: 1px solid transparent;
}
.tb-item:hover { background: var(--surface-hover); }
.tb-item:disabled { cursor: wait; opacity: .65; }
.tb-active { border-color: var(--accent); background: var(--accent-bg); }
.tb-item-main { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.tb-ts { font-size: 13px; }
.tb-count { font-size: 12px; color: var(--text-secondary); }
.tb-tag {
  margin-left: auto; font-size: 11px; padding: 1px 6px; border-radius: var(--radius-control);
  background: var(--bg-elevated); color: var(--text-secondary);
}
.tb-params {
  display: block;
  margin-top: 4px; font-size: 12px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.tb-empty { padding: 24px; text-align: center; color: var(--text-secondary); font-size: 13px; }
.tb-error { color: var(--danger); display: flex; align-items: center; gap: 12px; padding: 18px; overflow-wrap: anywhere; }
.tb-error > span { flex: 1; }
.tb-feedback { padding: 12px 18px; font-size: 13px; }
.tb-viewing {
  display: flex; justify-content: space-between; align-items: center; gap: 8px;
  padding: 8px 14px; border-top: 1px solid var(--border-default);
  font-size: 12px; color: var(--text-secondary);
}
.tb-viewing-tip { flex: 1; }
@media (max-width: 480px) {
  .tb-panel { max-height: 82vh; }
  .tb-viewing { align-items: flex-start; flex-direction: column; padding: 14px; }
}
</style>
