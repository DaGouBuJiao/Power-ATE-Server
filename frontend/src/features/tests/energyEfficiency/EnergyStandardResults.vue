<template>
  <section class="card assessment-card" aria-label="能效判定">
    <h2 class="card-title">能效判定</h2>
    <p v-if="debugResult" class="assessment-reason" role="status">本次结果仅供调试。</p>
    <p v-if="error" class="error-text" role="alert">{{ error }}</p>
    <p v-if="!results.length && assessment?.reason" class="assessment-reason" role="status">{{ assessment.reason }}</p>
    <div v-if="results.length" class="standard-results">
      <details v-for="result in results" :key="result.id" class="standard-result">
        <summary :aria-label="result.name + '，' + result.label">
          <span class="standard-name">{{ result.name }}</span>
          <span class="result-badge" :class="'result-' + result.status">{{ result.label }}</span>
          <svg class="result-chevron" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="m6 8 4 4 4-4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" /></svg>
        </summary>
        <div class="standard-detail">
          <p v-if="loading" class="hint" role="status">正在读取判定…</p>
          <template v-else>
            <p v-if="result.reason" class="assessment-reason">{{ result.reason }}</p>
            <article v-for="(group, groupIndex) in result.groups" :key="group.id || groupIndex" class="assessment-group">
              <h3>{{ group.label }}</h3>
              <div class="table-wrap" role="region" :aria-label="result.name + ' · ' + group.label + ' 判定明细'" tabindex="0">
                <table><thead><tr><th scope="col">项目</th><th scope="col">测量值</th><th scope="col">限值</th><th scope="col">结果</th></tr></thead>
                  <tbody><tr v-for="(check, index) in group.checks" :key="check.id || index">
                    <td>{{ check.label }}</td><td>{{ energyFormat(check.value, check.unit === 'W' ? 3 : 2) }} {{ check.unit }}</td><td>{{ energyCheckLimit(check) }}</td>
                    <td><span class="result-badge" :class="'result-' + safeStatus(check.status)">{{ check.displayLabel || energyVerdictLabel(check.status) }}</span></td>
                  </tr></tbody>
                </table>
              </div>
            </article>
            <p v-if="!result.groups.length && !result.reason" class="hint">暂无测试结果</p>
          </template>
        </div>
      </details>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import { energyFormat, energyCheckLimit } from './model.js'
import { energyStandardResults, energyVerdictLabel } from './standardResults.js'
const props = defineProps({ assessment: { type: Object, default: null }, selectedIds: { type: Array, default: () => [] },
  standards: { type: Array, default: () => [] }, records: { type: Array, default: () => [] },
  loading: Boolean, error: { type: String, default: '' } })
const results = computed(() => energyStandardResults(props.assessment, props.selectedIds, props.standards, props.records))
const debugResult = computed(() => ['use_warmup', 'use_stability_observation', 'use_long_integration', 'use_long_no_load_integration']
  .some(key => props.records.some(record => record?.energy_efficiency_meta?.method?.[key] === false)))
const safeStatus = status => ['pass', 'fail', 'incomplete', 'not_applicable', 'reported'].includes(status) ? status : 'incomplete'
</script>

<style scoped>
.standard-results { display: grid; gap: 10px; }
.standard-result { border: 1px solid var(--border-default); border-radius: var(--radius-control, 12px); overflow: hidden; background: var(--bg-elevated); }
summary { display: grid; grid-template-columns: minmax(0, 1fr) auto 18px; align-items: center; gap: 12px; min-height: 58px; padding: 14px 16px; cursor: pointer; list-style: none; }
summary::-webkit-details-marker { display: none; }
summary:focus-visible { outline: 2px solid var(--accent); outline-offset: -3px; border-radius: var(--radius-control, 12px); }
.standard-name { color: var(--text-primary); font-size: 14px; font-weight: 600; line-height: 1.5; overflow-wrap: anywhere; }
.result-chevron { width: 18px; height: 18px; color: var(--text-secondary); transition: transform .18s ease; }
details[open] > summary .result-chevron { transform: rotate(180deg); }
details[open] > summary { border-bottom: 1px solid var(--border-default); }
.standard-detail { padding: 4px 16px 16px; background: var(--bg-card); }
details[open] > .standard-detail { animation: reveal .18s ease-out; }
.assessment-group { margin-top: 14px; min-width: 0; }
h3 { font-size: 14px; color: var(--text-primary); margin: 0 0 10px; }
.table-wrap { overflow: auto; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { padding: 10px 12px; text-align: left; white-space: nowrap; border-bottom: 1px solid var(--border-default); font-variant-numeric: tabular-nums; }
th { color: var(--text-secondary); background: var(--bg-elevated); font-weight: 600; }
td { color: var(--text-primary); }
.hint, .assessment-reason { color: var(--text-secondary); font-size: 13px; line-height: 1.6; }
.error-text { color: var(--danger); font-size: 13px; line-height: 1.6; }
.result-badge { padding: 5px 10px; border-radius: 8px; font-size: 13px; font-weight: 600; white-space: nowrap; background: var(--bg-input); color: var(--text-secondary); }
.result-pass { color: var(--success); background: var(--success-bg); }
.result-fail { color: var(--danger); background: var(--danger-bg); }
.result-incomplete { color: var(--warning); background: var(--warning-bg); }
.result-not_applicable, .result-reported { color: var(--text-secondary); background: var(--bg-input); }
@keyframes reveal { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: translateY(0); } }
@media (max-width: 640px) {
  summary { padding: 12px; gap: 8px; }
  .standard-detail { padding: 2px 12px 12px; }
  .standard-detail table { table-layout: fixed; }
  .standard-detail th, .standard-detail td { padding: 10px 5px; font-size: 12px; white-space: normal; overflow-wrap: anywhere; }
  .standard-detail :is(th,td):nth-child(1) { width: 31%; }
  .standard-detail :is(th,td):nth-child(2) { width: 23%; }
  .standard-detail :is(th,td):nth-child(3) { width: 27%; }
  .standard-detail :is(th,td):nth-child(4) { width: 19%; }
  .standard-detail td .result-badge { padding: 4px 5px; font-size: 12px; }
}
@media (prefers-reduced-motion: reduce) { .result-chevron { transition: none; } details[open] > .standard-detail { animation: none; } }
</style>
