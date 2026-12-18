<template>
  <div class="fc-fields">
    <TestCaseConfig v-if="step.type === 'test_case'" :step="step" />
    <!-- 动作步骤 -->
    <template v-if="step.type === 'action'">
      <select v-model="step.instrument" class="fc-sel" @change="onInstChange">
        <option v-for="(cfg, key) in catalog" :key="key" :value="key">{{ cfg.label }}</option>
      </select>
      <select v-model="step.action" class="fc-sel" @change="onActionChange">
        <option v-for="(a, key) in curActions" :key="key" :value="key">{{ a.label }}</option>
      </select>
      <template v-for="pf in curParams" :key="pf.k">
        <label class="fc-plabel">{{ pf.label }}</label>
        <select v-if="pf.opts" v-model="step.params[pf.k]" class="fc-in">
          <option v-for="o in pf.opts" :key="o" :value="o">{{ o }}</option>
        </select>
        <StepValueInput v-else v-model="step.params[pf.k]" :channels="pf.k === 'channels'" class="fc-in" />
      </template>
      <label class="chk-label"><input type="checkbox" v-model="step.record"> 记录读数</label>
      <!-- 绑定变量: 文本 var=readingsKey,var2=key2; 清空则删除 step.bind 字段 -->
      <input v-model="bindDraft" type="text" class="fc-txt fc-bind" :title="bindDraft"
        :style="{ width: Math.min(560, Math.max(220, bindDraft.length * 7 + 20)) + 'px' }"
        placeholder="绑定：JSON 或 var=key,var2=key2" @change="commitBindings">
      <span v-if="bindError" class="fc-bind-error" role="alert">{{ bindError }}</span>
    </template>

    <!-- 延时步骤 -->
    <template v-else-if="step.type === 'delay'">
      <label class="fc-plabel">延时</label>
      <StepValueInput v-model="step.seconds" class="fc-in" />
      <span class="unit">s</span>
    </template>

    <!-- 等待条件步骤 -->
    <template v-else-if="step.type === 'wait_until'">
      <label class="fc-plabel">等待</label>
      <select v-model="step.source" class="fc-sel">
        <option v-for="o in SOURCE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <select v-model="step.op" class="fc-op">
        <option v-for="o in OP_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <StepValueInput v-model="step.target" class="fc-in" placeholder="目标" />
      <label class="fc-plabel">±</label>
      <StepValueInput v-model="step.tol" class="fc-in" placeholder="容差" />
      <label class="fc-plabel">超时</label>
      <StepValueInput v-model="step.timeout" class="fc-in" />
      <span class="unit">s</span>
    </template>

    <!-- 扫描步骤 (子步骤在父组件 FreeCombo.vue 渲染, 同 loop) -->
    <template v-else-if="step.type === 'sweep'">
      <!-- 多变量形态 (配方库官方配方: vars + values 矩阵, 每行与 vars 等长, 元素可为数字或空串) -->
      <template v-if="Array.isArray(step.vars)">
        <label class="fc-plabel">变量</label>
        <input v-model="varsText" type="text" class="fc-txt" placeholder="逗号分隔, 如 vf,f,pdv,cur">
        <label class="fc-plabel">扫描值</label>
        <textarea v-model="matrixValuesText" class="fc-fields-ta" rows="2" placeholder="每行一条, 行内逗号分隔, 与变量对齐"></textarea>
      </template>
      <!-- 单变量形态 (原有) -->
      <template v-else>
        <label class="fc-plabel">变量</label>
        <input v-model="step.var" type="text" class="fc-txt" placeholder="如 cur">
        <label class="fc-plabel">扫描值</label>
        <input v-model="valuesText" type="text" class="fc-txt" placeholder="逗号分隔, 如 0.5,1,1.5">
      </template>
      <!-- break_when: 可选中断条件, 变量与值均留空则删除字段 -->
      <label class="fc-plabel">中断条件</label>
      <input v-model="breakVarText" type="text" class="fc-in" placeholder="变量">
      <StepValueInput v-model="breakValue" class="fc-in" placeholder="值" />
      <span class="fc-plabel">(共 {{ (step.steps || []).length }} 子步)</span>
    </template>

    <!-- 稳定判据步骤 -->
    <template v-else-if="step.type === 'wait_stable'">
      <label class="fc-plabel">稳定源</label>
      <select v-model="step.source" class="fc-sel">
        <option v-for="o in SOURCE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <label class="fc-plabel">窗口</label>
      <StepValueInput v-model="step.window" class="fc-in" />
      <span class="unit">s</span>
      <label class="fc-plabel">容差</label>
      <StepValueInput v-model="step.tol" class="fc-in" />
      <label class="fc-plabel">超时</label>
      <StepValueInput v-model="step.timeout" class="fc-in" />
      <span class="unit">s</span>
      <label class="chk-label"><input type="checkbox" v-model="step.check_trend"> 判趋势</label>
    </template>

    <!-- 判定步骤 -->
    <template v-else-if="step.type === 'judge'">
      <label class="fc-plabel">源</label>
      <select v-model="step.source" class="fc-sel">
        <option v-for="o in SOURCE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <select v-model="step.op" class="fc-op">
        <option v-for="o in OP_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <StepValueInput v-model="step.target" class="fc-in" placeholder="目标" />
      <label class="fc-plabel">±</label>
      <StepValueInput v-model="step.tol" class="fc-in" placeholder="容差" />
      <label class="fc-plabel">标签</label>
      <input v-model="step.label" type="text" class="fc-txt">
    </template>

    <!-- 恢复等待步骤 -->
    <template v-else-if="step.type === 'recover_wait'">
      <label class="fc-plabel">等待</label>
      <select v-model="step.source" class="fc-sel">
        <option v-for="o in SOURCE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <select v-model="step.op" class="fc-op">
        <option v-for="o in OP_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <StepValueInput v-model="step.target" class="fc-in" placeholder="目标" />
      <label class="fc-plabel">超时</label>
      <StepValueInput v-model="step.timeout" class="fc-in" />
      <span class="unit">s</span>
    </template>

    <!-- 计算步骤 -->
    <template v-else-if="step.type === 'compute'">
      <label class="fc-plabel">变量</label>
      <input v-model="step.var" type="text" class="fc-txt" placeholder="如 eff">
      <label class="fc-plabel">表达式</label>
      <input v-model="step.expr" type="text" class="fc-txt" placeholder="如 pout/pin*100">
    </template>

    <!-- 记录步骤 -->
    <template v-else-if="step.type === 'record'">
      <label class="fc-plabel">类型</label>
      <select v-model="step.test_type" class="fc-sel">
        <option v-for="o in TEST_TYPE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <label class="fc-plabel">字段</label>
      <textarea v-model="fieldsText" class="fc-fields-ta" rows="2" :placeholder="'每行 键=值, 值支持 {{变量}}'"></textarea>
    </template>

    <!-- 定时采样步骤 (配方库单元: 无子步骤, 按 test_type 定时记录字段) -->
    <template v-else-if="step.type === 'sampler'">
      <label class="fc-plabel">类型</label>
      <select v-model="step.test_type" class="fc-sel">
        <option v-for="o in TEST_TYPE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <label class="fc-plabel">间隔</label>
      <StepValueInput v-model="step.interval_s" class="fc-in" />
      <span class="unit">s</span>
      <label class="fc-plabel">时长</label>
      <StepValueInput v-model="step.duration_s" class="fc-in" />
      <span class="unit">s</span>
      <label class="fc-plabel">字段</label>
      <textarea v-model="fieldsText" class="fc-fields-ta" rows="2" :placeholder="'每行 键=值, 值支持 {{temp.ch1}} 等点号键名'"></textarea>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import StepValueInput from './StepValueInput.vue'
import TestCaseConfig from './TestCaseConfig.vue'
import { formatBindings, parseBindings } from '../utils/freeComboEditor'

const props = defineProps({
  step: { type: Object, required: true },
  catalog: { type: Object, required: true },
})

// ── 常量 (与后端 fc 契约一致) ──
// 读数源列表: wait_until / wait_stable / judge / recover_wait 共用
const SOURCE_OPTIONS = [
  { value: 'dmm.voltage', label: 'DMM电压' },
  { value: 'load.voltage', label: '负载电压' },
  { value: 'load.current', label: '负载电流' },
  { value: 'load.power', label: '负载功率' },
  { value: 'ac.voltage', label: 'AC电压' },
  { value: 'ac.current', label: 'AC电流' },
  { value: 'ac.power', label: 'AC功率' },
  { value: 'temp.ch1', label: '温度CH1' },
  { value: 'temp.ch2', label: '温度CH2' },
  { value: 'temp.ch3', label: '温度CH3' },
  { value: 'temp.ch4', label: '温度CH4' },
  { value: 'temp.ch5', label: '温度CH5' },
  { value: 'temp.ch6', label: '温度CH6' },
  { value: 'temp.ch7', label: '温度CH7' },
  { value: 'temp.ch8', label: '温度CH8' },
  { value: 'pwr.power', label: '功率计功率' },
]
const OP_OPTIONS = [
  { value: '>=', label: '≥' },
  { value: '<=', label: '≤' },
  { value: '~=', label: '≈' },
]
// record.test_type 取值 (与后端记录类型一致)
const TEST_TYPE_OPTIONS = [
  { value: 'efficiency', label: '效率' },
  { value: 'ripple', label: '纹波' },
  { value: 'dynamic', label: '动态' },
  { value: 'ocp', label: 'OCP过流' },
  { value: 'cpscan', label: 'CP扫描' },
  { value: 'short', label: '短路' },
  { value: 'vds_primary', label: '原边VDS' },
  { value: 'vds_secondary', label: '副边VDS' },
  { value: 'zvs', label: 'ZVS' },
  { value: 'cs', label: 'CS电流' },
  { value: 'aging', label: '老化' },
]

const curActions = computed(() => (props.catalog[props.step.instrument] || {}).actions || {})
const curParams = computed(() => (curActions.value[props.step.action] || {}).params || [])

// Imported binding dictionaries remain unchanged until an explicit valid edit.
const bindDraft = ref('')
const bindError = ref('')
watch(() => props.step.bind, value => {
  bindDraft.value = formatBindings(value)
  bindError.value = ''
}, { immediate: true, deep: true })
function commitBindings() {
  try {
    const value = parseBindings(bindDraft.value)
    if (value) props.step.bind = value
    else delete props.step.bind
    bindError.value = ''
  } catch (error) {
    bindError.value = error.message
  }
}

// sweep.values: 模型内为数值数组, 输入框以逗号分隔文本编辑 (编辑即拆合, 无中间态)
const valuesText = computed({
  get: () => Array.isArray(props.step.values) ? props.step.values.join(',') : String(props.step.values ?? ''),
  set: (v) => {
    props.step.values = String(v || '').split(',')
      .map(s => s.trim()).filter(s => s !== '')
      .map(s => Number(s)).filter(n => !Number.isNaN(n))
  },
})

// ── sweep 多变量形态 (配方库官方配方): vars 逗号分隔文本 ↔ 字符串数组 ──
const varsText = computed({
  get: () => Array.isArray(props.step.vars) ? props.step.vars.join(',') : '',
  set: (v) => {
    // 清空保留空数组: 分支按 vars 字段存在性, 保持多变量编辑形态 (防误切单变量丢矩阵)
    props.step.vars = String(v || '').split(',').map(s => s.trim()).filter(s => s !== '')
  },
})

// values 矩阵: 文本域每行一条 (行内逗号分隔, 与 vars 等长; 元素为数字或空串 '')
const matrixValuesText = computed({
  get: () => Array.isArray(props.step.values)
    ? props.step.values.map(row =>
        Array.isArray(row) ? row.map(x => (x === '' || x == null) ? '' : String(x)).join(',') : String(row),
      ).join('\n')
    : '',
  set: (v) => {
    props.step.values = String(v || '').split('\n')
      .map(line => line.split(',').map(s => {
        const t = s.trim()
        if (t === '') return ''
        const n = Number(t)
        return Number.isNaN(n) ? '' : n
      }))
      .filter(row => row.length > 0 && !(row.length === 1 && row[0] === ''))
  },
})

// ── sweep.break_when: 可选 {var, value}, 变量与值均留空时删除字段 ──
const breakVarText = computed({
  get: () => (props.step.break_when && props.step.break_when.var != null) ? String(props.step.break_when.var) : '',
  set: (v) => {
    const val = String(v || '').trim()
    const cur = props.step.break_when
    const hasValue = cur != null && cur.value != null && cur.value !== ''
    if (val || hasValue) props.step.break_when = { var: val, value: cur != null ? cur.value : '' }
    else delete props.step.break_when
  },
})
const breakValue = computed({
  get: () => {
    const cur = props.step.break_when
    return (cur && cur.value != null && cur.value !== '') ? cur.value : ''
  },
  set: (v) => {
    const val = (v === '' || v == null) ? '' : v
    const cur = props.step.break_when
    const hasVar = cur != null && String(cur.var || '').trim() !== ''
    if (hasVar || val !== '') props.step.break_when = { var: cur != null ? cur.var : '', value: val }
    else delete props.step.break_when
  },
})

// record.fields: 模型内为 dict (后端契约), 文本域按行 键=值 编辑, 值支持 {{变量}}
function dictToText(d) {
  if (d == null) return ''
  if (typeof d !== 'object') return String(d)
  return Object.entries(d).map(([k, v]) => k + '=' + v).join('\n')
}
function textToDict(t) {
  const d = {}
  for (const line of String(t || '').split('\n')) {
    const s = line.trim()
    if (!s) continue
    const eq = s.indexOf('=')
    if (eq <= 0) continue
    d[s.slice(0, eq).trim()] = s.slice(eq + 1).trim()
  }
  return d
}
const fieldsText = computed({
  get: () => dictToText(props.step.fields),
  set: (v) => { props.step.fields = textToDict(v) },
})

function onInstChange() {
  const acts = Object.keys(curActions.value)
  props.step.action = acts[0] || ''
  onActionChange()
}

function onActionChange() {
  const np = {}
  curParams.value.forEach(pf => { np[pf.k] = pf.def })
  props.step.params = np
}
</script>

<style scoped>
.fc-fields { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; flex: 1; }
.fc-sel { height: 28px; border-radius: var(--radius-control); border: 1px solid var(--border, #2a2f45); background: var(--bg-input, #1a1e2e); color: var(--text-primary, #e6e8ef); padding: 0 6px; font-size: 12px; }
.fc-in { width: 68px; height: 28px; border-radius: var(--radius-control); border: 1px solid var(--border, #2a2f45); background: var(--bg-input, #1a1e2e); color: var(--text-primary, #e6e8ef); padding: 0 6px; font-size: 12px; }
.fc-txt { width: 130px; height: 28px; border-radius: var(--radius-control); border: 1px solid var(--border, #2a2f45); background: var(--bg-input, #1a1e2e); color: var(--text-primary, #e6e8ef); padding: 0 6px; font-size: 12px; }
.fc-bind { width: 220px; }
.fc-bind-error { color: var(--danger, #ef4444); font-size: 12px; }
.fc-fields-ta { width: 220px; min-height: 28px; border-radius: var(--radius-control); border: 1px solid var(--border, #2a2f45); background: var(--bg-input, #1a1e2e); color: var(--text-primary, #e6e8ef); padding: 4px 6px; font-size: 12px; font-family: 'Consolas', monospace; resize: vertical; }
.fc-op { width: 52px; height: 28px; border-radius: var(--radius-control); border: 1px solid var(--border, #2a2f45); background: var(--bg-input, #1a1e2e); color: var(--text-primary, #e6e8ef); font-size: 12px; }
.fc-plabel { font-size: 12px; color: var(--text-secondary, #9aa0b4); }
.unit { font-size: 11px; color: var(--text-muted, #8389a0); }
.chk-label { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--text-secondary, #9aa0b4); }
</style>
