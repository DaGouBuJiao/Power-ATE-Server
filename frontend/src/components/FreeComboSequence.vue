<template>
  <div class="fc-sequence">
    <div v-for="(step, index) in steps" :key="stepKey(step)" class="fc-step" :class="{ child: depth > 0 }" :data-case-type="step.case_type" :data-step-key="stepKey(step)">
      <div class="fc-step-head">
        <span class="fc-idx">{{ prefix + (index + 1) }}</span>
        <span class="fc-badge" :class="'badge-' + step.type">{{ typeLabel(step) }}</span>
        <FreeComboStep v-if="step.type !== 'loop'" :step="step" :catalog="catalog" />
        <template v-else><label class="fc-plabel">重复</label><StepValueInput v-model="step.count" class="fc-txt" /><span class="unit">次</span><span class="fc-plabel">(共 {{ (step.steps || []).length }} 子步)</span></template>
        <span style="flex:1"></span>
        <div class="fc-ctrl">
          <button class="mini" type="button" title="上移" :disabled="index === 0" @click="move(steps, index, -1)">↑</button>
          <button class="mini" type="button" title="下移" :disabled="index === steps.length - 1" @click="move(steps, index, 1)">↓</button>
          <button class="mini" type="button" title="复制" @click="dup(steps, index)">⧉</button>
          <button class="mini danger" type="button" title="删除" @click="remove(steps, index)">✕</button>
        </div>
      </div>
      <div v-if="step.type === 'loop' || step.type === 'sweep'" class="fc-loop-body">
        <FreeComboSequence v-if="Array.isArray(step.steps)" :steps="step.steps" :catalog="catalog" :case-catalog="caseCatalog" :depth="depth + 1" :prefix="prefix + (index + 1) + '.'" show-toolbar />
        <span v-else class="fc-sequence-error" role="alert">循环 / 扫描的子步骤不是有效数组，请修正导入项目。</span>
      </div>
    </div>
    <div v-if="showToolbar" class="fc-child-toolbar">
      <button v-for="(label, kind) in TYPE_LABEL" v-show="kind !== 'test_case'" :key="kind" class="btn btn-sm btn-outline" type="button" :disabled="depth >= 5 && ['loop', 'sweep'].includes(kind)" @click="add(steps, kind)">+ {{ label }}</button>
      <button v-for="entry in caseCatalog" :key="entry.case_type" class="btn btn-sm btn-outline" type="button" @click="steps.push(createTestCase(caseCatalog, entry.case_type))">+ {{ entry.label }}</button>
    </div>
  </div>
</template>

<script setup>
import FreeComboStep from './FreeComboStep.vue'
import StepValueInput from './StepValueInput.vue'
import { TYPE_LABEL } from '../features/tests/freeComboCatalog.js'
import { add, dup, move, remove, stepKey, typeLabel } from '../features/tests/freecombo/model.js'
import { createTestCase } from '../features/tests/testCases/catalog.js'

defineOptions({ name: 'FreeComboSequence' })
defineProps({ steps: { type: Array, required: true }, catalog: { type: Object, required: true }, caseCatalog: { type: Array, default: () => [] }, depth: { type: Number, default: 0 }, prefix: { type: String, default: '' }, showToolbar: { type: Boolean, default: false } })
</script>

<style scoped>
.fc-child-toolbar { flex-wrap: wrap; }
.fc-sequence { min-width: 0; }
.fc-sequence-error { color: var(--danger); font-size: 12px; }
@media (max-width: 600px) { .fc-loop-body { padding-left: 8px; padding-right: 5px; } .fc-ctrl { margin-left: auto; } }
</style>
