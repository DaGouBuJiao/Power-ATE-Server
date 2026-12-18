<template>
  <div class="pd-group-control">
    <label class="pd-group-check"><input type="checkbox" :checked="row.checked" :aria-label="`选择 ${row.v}V 电压档`" @change="$emit('check', $event.target.checked)"><span v-if="!custom">{{ row.v }}V</span></label>
    <template v-if="custom">
      <select :value="row.v" :aria-label="`${row.v}V 电压组`" @change="$emit('change', Number($event.target.value))">
        <option v-for="v in PD_GROUP_VOLTAGES" :key="v" :value="v">{{ v }} V</option>
      </select>
      <button type="button" class="pd-group-remove" :aria-label="`删除 ${row.v}V 电压组`" @click="$emit('remove')">×</button>
    </template>
  </div>
</template>
<script setup>
import { PD_GROUP_VOLTAGES } from '../utils/pdVoltageGroups.js'
defineProps({ row: { type: Object, required: true }, rows: { type: Array, required: true }, custom: Boolean })
defineEmits(['check', 'change', 'remove'])
</script>
<style scoped>
.pd-group-control { display: flex; align-items: center; gap: 6px; white-space: nowrap; }
.pd-group-check { display: flex; align-items: center; gap: 6px; cursor: pointer; }
.pd-group-control select { min-width: 78px; min-height: 36px; width: auto; }
.pd-group-remove { border: 0; background: transparent; color: var(--text-secondary); font-size: 22px; min-width: 32px; min-height: 36px; cursor: pointer; border-radius: 8px; }
.pd-group-remove:hover { background: var(--bg-elevated); color: var(--text-primary); }
</style>
