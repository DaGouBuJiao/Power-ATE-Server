<template>
  <div v-if="task.state !== 'idle' || store.requestError" class="task-status" role="status" aria-live="polite" :data-state="requestOnly ? 'failed' : task.state">
    <router-link v-if="definition" :to="definition.route">{{ definition.label }}</router-link>
    <span>{{ requestOnly ? '失败' : TASK_LABELS[task.state] }}</span>
    <span v-if="store.stopMessage && store.requestError?.title !== '停止请求失败'">{{ store.stopMessage }}</span>
    <span v-if="requestOnly || task.errors">{{ requestOnly ? 1 : task.errors }} 个异常</span>
    <span v-if="!requestOnly && errorMessages.length" class="task-error-details">{{ errorMessages.join('；') }}</span>
    <span v-if="store.requestError" class="task-error-details">{{ requestOnly ? '' : requestLabel + '：' }}{{ store.requestError.title }}：{{ store.requestError.message }}</span>
    <span v-if="!requestOnly && duration">{{ duration }}</span>
    <span v-if="!requestOnly && progress.total">{{ progress.current }} / {{ progress.total }}</span>
    <div v-if="!requestOnly && (progress.total || waitingForEnergyPlan)" class="task-track" :class="{ 'task-track-energy': isEnergyTest, 'task-track-pending': waitingForEnergyPlan }" role="progressbar" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="waitingForEnergyPlan ? undefined : percent" :aria-label="isEnergyTest ? '七级能效测试进度' : '进度 ' + percent + '%'">
      <div :style="waitingForEnergyPlan ? undefined : { width: percent + '%' }"></div>
    </div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { useTestStore } from '../../../stores/test.js'
import { TESTS } from '../registry.js'
import { TASK_LABELS, taskErrorMessages } from '../taskModel.js'
const store = useTestStore()
const task = computed(() => store.task)
const requestOnly = computed(() => !!store.requestError && task.value.state === 'idle')
const requestLabel = computed(() => TESTS[store.requestError?.type]?.label || '测试')
const definition = computed(() => TESTS[requestOnly.value ? store.requestError.type : task.value.type])
const errorMessages = computed(() => taskErrorMessages(task.value))
const duration = computed(() => store.testDurationStr)
const progress = computed(() => store.progressCounts)
const isEnergyTest = computed(() => task.value.type === 'energy_efficiency')
const waitingForEnergyPlan = computed(() => isEnergyTest.value && store.running && !progress.value.total)
const percent = computed(() => Math.min(100, Math.max(0, Math.round(store.progress))))
</script>
<style scoped>
.task-status { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 8px 16px; border-bottom: 1px solid var(--border-default); background: var(--bg-card); font-size: 12px; color: var(--text-secondary); }
.task-status a { color: var(--accent); font-weight: 600; }
.task-status[data-state="stopping"], .task-status[data-state="failed"] { color: var(--warning); }
.task-error-details { overflow-wrap: anywhere; white-space: pre-wrap; }
.task-track { height: 4px; min-width: 80px; flex: 1; background: var(--bg-page); border-radius: var(--radius-control); overflow: hidden; }
.task-track-energy { background: var(--border-default); }
.task-track > div { height: 100%; background: var(--accent); transition: width .15s; }
.task-track-pending > div { width: 25%; animation: task-track-slide 1.3s ease-in-out infinite alternate; }
@keyframes task-track-slide { to { transform: translateX(300%); } }
@media (prefers-reduced-motion: reduce) { .task-track-pending > div { animation: none; } }
@media (max-width: 600px) { .task-status { gap: 6px 12px; padding: 8px 10px; } .task-track { flex-basis: 100%; } }
</style>
