<template>
  <div class="meas-item" role="group" :aria-label="label">
    <span class="meas-label">{{ label }}</span>
    <span class="meas-val" :class="colorClass">{{ displayValue }}</span>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  label:  { type: String,  default: '--' },
  value:  { type: [Number, String, null], default: null },
  unit:   { type: String,  default: '' },
  precision: { type: Number, default: null },
  color:  { type: String,  default: '' }
})

const displayValue = computed(() => {
  if (props.value === null || props.value === undefined || props.value === '') return '--'
  let v = props.value
  if (typeof v === 'number' && props.precision !== null) {
    v = v.toFixed(props.precision)
  }
  return props.unit ? `${v} ${props.unit}` : `${v}`
})

const colorClass = computed(() => props.color || '')
</script>

<style scoped>
.meas-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.meas-label {
  font-size: 13px;
  line-height: 20px;
  color: var(--text-secondary);
  letter-spacing: 0;
  overflow-wrap: anywhere;
}
.meas-val {
  font-size: 18px;
  font-weight: 600;
  color: var(--accent);
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  line-height: 1.4;
  white-space: nowrap;
  overflow-wrap: normal;
  word-break: normal;
}
.meas-val.red    { color: var(--danger); }
.meas-val.blue   { color: var(--info); }
.meas-val.green  { color: var(--success); }
.meas-val.orange { color: var(--warning); }
.meas-val.cyan   { color: var(--accent-strong); }
.meas-val.purple { color: var(--info); }
</style>
