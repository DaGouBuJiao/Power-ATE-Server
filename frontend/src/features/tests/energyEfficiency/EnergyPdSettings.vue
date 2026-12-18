<template>
  <div class="pd-config">
    <h3 class="pd-config-header">协议诱骗器 (KM003C) — 电流设置表</h3>
    <div class="pd-power-row"><label for="energy-pd-power">额定功率</label>
      <select id="energy-pd-power" :value="ratedPower" aria-label="PD 额定功率 (W)" @change="applyPreset($event.target.value)">
        <option :value="0">自定义</option><option v-for="power in ENERGY_PD_POWERS" :key="power" :value="power">{{ power }} W</option>
      </select>
    </div>
    <div class="table-wrap" role="region" aria-label="PD 铭牌档位" tabindex="0">
      <table class="pd-cur-table"><thead><tr><th scope="col">电压</th><th scope="col">满载 (A)</th><th scope="col">功率 (W)</th></tr></thead>
        <tbody><tr v-for="(profile, index) in visibleRows" :key="index" :class="{ 'pd-row-disabled': !profile.enabled }">
          <td><div class="pd-voltage"><input :id="'energy-pd-enable-' + index" type="checkbox" :checked="profile.enabled" :aria-label="'选择 ' + profile.voltage + 'V 电压档'" @change="updateRow(profile, { enabled: $event.target.checked })">
            <select v-if="isCustom" :value="profile.voltage" class="pd-voltage-input" :aria-label="'PD 第 ' + (index + 1) + ' 档电压 (V)'" @change="changeVoltage(profile, $event.target.value)">
              <option v-for="v in ENERGY_PD_VOLTAGES" :key="v" :value="v" :disabled="Number(profile.voltage) !== v && visibleRows.some(row => Number(row.voltage) === v)">{{ v }} V</option>
            </select>
            <label v-else :for="'energy-pd-enable-' + index">{{ profile.voltage }} V</label>
          </div></td>
          <td><input :value="profile.current" type="number" min="0.001" max="30" step="any" class="pd-full-input" :disabled="!profile.enabled" :aria-label="profile.voltage + 'V 满载电流 (A)'" @input="updateRow(profile, { current: $event.target.value })"></td>
          <td><span>{{ profile.enabled ? profilePower(profile) : '—' }}</span><button v-if="isCustom" type="button" class="remove-profile" :aria-label="'移除 PD 第 ' + (index + 1) + ' 档'" @click="remove(profile)">×</button></td>
        </tr></tbody>
      </table>
    </div>
    <button v-if="isCustom" type="button" class="btn btn-sm btn-outline add-profile" :disabled="visibleRows.length >= 8" @click="add">增加组数</button>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { energyPdProfiles, energyPdPower, energyPdPreset, ENERGY_PD_POWERS, ENERGY_PD_VOLTAGES } from './pdProfiles.js'
import { energyFormat } from './model.js'
import { efficiencyNumber } from '../efficiencyPresentation.js'
const props = defineProps({ modelValue: { type: Array, default: () => [] } })
const emit = defineEmits(['update:modelValue'])
const rows = computed(() => energyPdProfiles(props.modelValue))
const customMode = ref(false)
const isCustom = computed(() => customMode.value || energyPdPower(props.modelValue) === 0)
const ratedPower = computed(() => isCustom.value ? 0 : energyPdPower(props.modelValue))
const visibleRows = computed(() => isCustom.value ? rows.value.filter(row => row.enabled || efficiencyNumber(row.current) > 0) : rows.value)
function updateRow(profile, patch) { emit('update:modelValue', rows.value.map(row => row.voltage === profile.voltage ? { ...row, ...patch } : { ...row })) }
function applyPreset(power) {
  customMode.value = Number(power) === 0
  if (Number(power)) emit('update:modelValue', energyPdPreset(Number(power), rows.value))
}
function remove(profile) { updateRow(profile, { enabled: false, current: '', custom: false }) }
function changeVoltage(profile, voltage) {
  const v = Number(voltage)
  if (!ENERGY_PD_VOLTAGES.includes(v) || visibleRows.value.some(row => row !== profile && Number(row.voltage) === v)) return
  emit('update:modelValue', rows.value.map(row => Number(row.voltage) === Number(profile.voltage) ? { ...row, enabled: false, current: '', custom: false }
    : Number(row.voltage) === v ? { ...row, enabled: profile.enabled, current: profile.current, custom: false } : { ...row }))
}
function add() {
  const row = rows.value.find(row => ENERGY_PD_VOLTAGES.includes(Number(row.voltage)) && !visibleRows.value.includes(row))
  if (row) updateRow(row, { enabled: true, current: 3, custom: false })
}
function profilePower(row) {
  const voltage = efficiencyNumber(row.voltage), current = efficiencyNumber(row.current)
  return voltage !== null && current !== null ? energyFormat(voltage * current) : '—'
}
</script>

<style scoped>
.pd-config { margin: 16px 0 12px; padding-top: 16px; border-top: 1px solid var(--border-default); }
.pd-config-header { margin: 0 0 14px; font-size: 14px; line-height: 1.5; font-weight: 600; color: var(--text-primary); }
.pd-power-row { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
.pd-power-row label { color: var(--text-secondary); font-size: 14px; }
.pd-power-row select { min-height: 38px; min-width: 120px; }
.table-wrap { overflow: auto; border: 1px solid var(--border-default); border-radius: var(--radius-control, 12px); }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
.pd-config .pd-cur-table { min-width: 0; table-layout: fixed; }
th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border-default); font-variant-numeric: tabular-nums; }
th { color: var(--text-secondary); background: var(--bg-elevated); font-weight: 600; }
td { color: var(--text-primary); }
tbody tr:last-child td { border-bottom: 0; }
.pd-voltage { display: flex; align-items: center; gap: 8px; font-weight: 600; white-space: nowrap; min-height: 38px; }
.pd-voltage label { cursor: pointer; }
.pd-voltage input[type=checkbox] { width: 17px; height: 17px; margin: 0; accent-color: var(--accent); }
.pd-voltage-input { width: 82px; min-height: 38px; }
.pd-config .pd-full-input { width: 100%; max-width: 108px; min-height: 38px; box-sizing: border-box; }
.pd-row-disabled { color: var(--text-muted); background: var(--bg-input); }
.pd-row-disabled td { color: var(--text-muted); }
.pd-row-disabled .pd-full-input { opacity: .55; }
.remove-profile { margin-left: 8px; color: var(--text-secondary); background: none; border: 0; padding: 6px; min-width: 30px; cursor: pointer; font-size: 20px; }
.add-profile { margin-top: 12px; }
@media (max-width: 640px) { th, td { padding: 9px 8px; } .pd-config .pd-full-input { max-width: 90px; } .pd-voltage { gap: 6px; } }
</style>
