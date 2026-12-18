<template>
  <div class="tc-config">
    <div class="form-row">
      <strong>{{ CASE_LABELS[step.case_type] || step.case_type }}</strong>
      <label>步骤标签 <input v-model="step.label" type="text" maxlength="100" class="w-200"></label>
      <span class="hint">失败时停止本次组合测试并执行收尾；用例参数使用静态值</span>
    </div>
    <p v-if="step.case_type === 'vds_primary' || step.case_type === 'vds_secondary'" class="hint">默认探头：CH4，{{ step.case_type === 'vds_primary' ? '500× / 200 V/div' : '10× / 20 V/div' }}。参数随此步骤保存。</p>
    <p v-if="step.case_type === 'zvs'" class="hint">三路档位可分别设置；留空保留自动设置后的各路量程，不推算探头衰减。</p>
    <p v-if="step.config?.use_pd !== true && step.case_type !== 'cpscan'" class="hint">适配器模式：使用被测物当前输出电压；勾选 PD 后按电压列表逐档测试。</p>
    <p v-if="step.case_type === 'cs'" class="hint">仅满载 · 所选通道触发 · 0 V · MAX</p>
    <TestCaseConfigField v-if="step.config && typeof step.config === 'object' && !Array.isArray(step.config)" :model-value="step.config" :hidden-fields="step.case_type === 'cs' ? csFixedFields : []" label="测试参数" @update:model-value="updateConfig" />
    <span v-else class="tc-error" role="alert">测试用例参数不是有效对象，请重新添加此步骤或修正导入文件。</span>
  </div>
</template>

<script setup>
import { watch } from 'vue'
import TestCaseConfigField from './TestCaseConfigField.vue'
import { CASE_LABELS, synchronizeCaseConfig } from '../features/tests/testCases/catalog.js'

const props = defineProps({ step: { type: Object, required: true } })
const csFixedFields = ['config.load_points', 'config.scope.trigger_source', 'config.scope.trigger_level']
function updateConfig(config) { synchronizeCaseConfig(props.step.case_type, config); props.step.config = config }
watch(() => props.step.config?.scope?.ch_map, () => {
  if (props.step.config) synchronizeCaseConfig(props.step.case_type, props.step.config)
}, { deep: true })
</script>

<style scoped>
.tc-config { width: 100%; min-width: 0; }
.tc-config .form-row { flex-wrap: wrap; }
.tc-config .hint { line-height: 1.6; white-space: normal; }
.tc-error { color: var(--danger); font-size: 12px; }
</style>
