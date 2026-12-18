<template>
  <fieldset v-if="isObject" class="tc-object">
    <legend>{{ label }}</legend>
    <TestCaseConfigField v-for="key in objectKeys" :key="key" :model-value="modelValue[key]" :field-key="key" :label="fieldLabel(key)" :path="path + '.' + key" :hidden-fields="hiddenFields" @update:model-value="setObject(key, $event)" />
  </fieldset>
  <div v-else-if="Array.isArray(modelValue)" class="tc-array">
    <div class="tc-array-title">{{ label }}</div>
    <div v-for="(item, index) in modelValue" :key="index" class="tc-array-row">
      <span class="tc-row-number">{{ index + 1 }}</span>
      <template v-if="Array.isArray(item)">
        <TestCaseConfigField v-for="(part, column) in item" :key="column" :model-value="part" :field-key="''" :label="arrayColumnLabel(fieldKey, column, item)" :text-only="(fieldKey === 'load_points' && column === 0) || (fieldKey === 'ac_groups' && column === 2)" :path="path + '.' + index + '.' + column" @update:model-value="setCell(index, column, $event)" />
      </template>
      <TestCaseConfigField v-else :model-value="item" :field-key="''" :label="label" :path="path + '.' + index" @update:model-value="setItem(index, $event)" />
      <button v-if="editableArray" type="button" class="mini danger" title="移除工况" @click="removeItem(index)">✕</button>
    </div>
    <button v-if="editableArray" type="button" class="btn btn-sm btn-outline" @click="addItem">+ 添加{{ label.split('（')[0] }}</button>
  </div>
  <label v-else class="tc-field">
    <span>{{ label }}</span>
    <input v-if="typeof modelValue === 'boolean'" :checked="modelValue" type="checkbox" @change="$emit('update:modelValue', $event.target.checked)">
    <select v-else-if="choices" :value="modelValue" @change="$emit('update:modelValue', $event.target.value)"><option v-for="choice in choices" :key="choice" :value="choice">{{ choice }}</option></select>
    <input v-else-if="textOnly" type="text" :value="modelValue" @input="$emit('update:modelValue', $event.target.value)">
    <StepValueInput v-else :model-value="modelValue == null ? '' : modelValue" @update:model-value="$emit('update:modelValue', $event)" />
  </label>
</template>

<script setup>
import { computed } from 'vue'
import StepValueInput from './StepValueInput.vue'
import { arrayColumnLabel, arrayItemDefault, fieldChoices, fieldLabel } from '../features/tests/testCases/catalog.js'

defineOptions({ name: 'TestCaseConfigField' })
const props = defineProps({ modelValue: { default: null }, fieldKey: { type: String, default: '' }, label: { type: String, default: '' }, path: { type: String, default: 'config' }, textOnly: { type: Boolean, default: false }, hiddenFields: { type: Array, default: () => [] } })
const emit = defineEmits(['update:modelValue'])
const isObject = computed(() => props.modelValue !== null && typeof props.modelValue === 'object' && !Array.isArray(props.modelValue))
const objectKeys = computed(() => Object.keys(props.modelValue || {}).filter(key =>
  !props.hiddenFields.includes(props.path + '.' + key) &&
  !(key === 'total' && props.path === 'config') &&
  !(key === 'scope_channel' && props.modelValue.scope?.ch_map) &&
  !(key === 'channels' && props.path.endsWith('.scope') && props.modelValue.ch_map)))
const choices = computed(() => fieldChoices(props.fieldKey))
const editableArray = computed(() => ['vf_groups', 'ac_groups', 'load_points', 'pd_v_list'].includes(props.fieldKey))
function setObject(key, value) { emit('update:modelValue', { ...props.modelValue, [key]: value }) }
function setItem(index, value) { const next = props.modelValue.slice(); next[index] = value; emit('update:modelValue', next) }
function setCell(index, column, value) { const item = props.modelValue[index].slice(); item[column] = value; setItem(index, item) }
function removeItem(index) { emit('update:modelValue', props.modelValue.filter((_, i) => i !== index)) }
function addItem() { emit('update:modelValue', [...props.modelValue, arrayItemDefault(props.fieldKey, props.modelValue)]) }
</script>

<style scoped>
.tc-object { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 12px; width: 100%; min-width: 0; padding: 12px; border: 1px solid var(--border); border-radius: var(--radius-control); }
.tc-object legend, .tc-array-title { color: var(--text-secondary); font-size: 12px; }
.tc-field { display: inline-flex; align-items: center; flex-wrap: wrap; gap: 6px; color: var(--text-secondary); font-size: 12px; }
.tc-field input:not([type=checkbox]), .tc-field select { max-width: 140px; min-width: 80px; padding: 5px 7px; color: var(--text-primary); background: var(--bg-input); border: 1px solid var(--border); border-radius: var(--radius-control); }
.tc-array { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; width: 100%; min-width: 0; }
.tc-array-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; width: 100%; }
.tc-row-number { font-size: 11px; color: var(--text-muted); }
@media (max-width: 600px) { .tc-object { padding: 8px; } .tc-field { width: 100%; justify-content: space-between; } .tc-field input:not([type=checkbox]), .tc-field select { width: 130px; } }
</style>
