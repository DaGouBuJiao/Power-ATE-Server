<template>
  <div class="measurement-detail">
    <span v-if="reasons.length" class="measurement-reason">{{ reasons.join('；') }}</span>
    <span v-else-if="quality.level === 'failed'" class="measurement-reason">该记录标记为异常，未提供具体原因</span>
    <span v-else-if="!items.length && !metadata" class="detail-empty">--</span>
    <details v-if="items.length || metadata" class="measurement-metadata">
      <summary>采样 / 尝试详情</summary>
      <dl><template v-for="item in items" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value }}</dd></template></dl>
      <pre v-if="metadata">{{ metadata }}</pre>
    </details>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { measurementQuality, measurementReasons, measurementDetails } from '../features/tests/waveform/model.js'
const props = defineProps({ record: { type: Object, required: true }, ocpPresentation: { type: Boolean, default: false } })
const quality = computed(() => measurementQuality(props.record))
const reasons = computed(() => measurementReasons(props.record).map(text => props.ocpPresentation ? text.split('KM003C可能重启').join('输出电压异常跳变（原因未确认）') : text))
const items = computed(() => measurementDetails(props.record))
const metadata = computed(() => {
  const details = Object.fromEntries(['quality', 'attempt_errors', 'bracket', 'samples', 'coverage', 'missing_channels',
    'load_verified', 'dropout_reason', 'missed_samples', 'recover_ok', 'scan_phase', 'measurement_duration_s', 'cooling']
    .filter(key => props.record[key] != null).map(key => [key, props.record[key]]))
  return Object.keys(details).length ? JSON.stringify(details, null, 2) : ''
})
</script>

<style scoped>
.measurement-detail { min-width: 150px; max-width: 360px; text-align: left; white-space: normal; overflow-wrap: anywhere; font-size: 12px; }
.measurement-reason { display: block; color: var(--danger, #ff6868); line-height: 1.5; }
.measurement-metadata { margin-top: 4px; color: var(--text-secondary); }
summary { cursor: pointer; color: var(--accent-primary, #00cde7); }
dl { display: grid; grid-template-columns: auto 1fr; gap: 3px 8px; margin: 6px 0; }
dd { margin: 0; }
pre { max-height: 240px; overflow: auto; padding: 6px; white-space: pre-wrap; overflow-wrap: anywhere; background: var(--bg-input); border-radius: var(--radius-control); }
.detail-empty { color: var(--text-muted); }
</style>
