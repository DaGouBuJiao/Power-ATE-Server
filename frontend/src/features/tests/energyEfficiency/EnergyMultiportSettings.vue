<template>
  <div class="multiport-settings">
    <div class="form-row"><label>整机额定功率 <input v-model.number="product.rated_power_w" type="number" min="0.01" step="0.1" class="w-80"> W</label></div>
    <div class="form-row"><label>法规分类 <select v-model="product.regulatory_category"><option value="pending_confirmation">待确认</option><option value="multiple_voltage">多电压输出</option></select></label></div>
    <h3>端口额定值</h3>
    <div v-for="port in product.ports" :key="port.id" class="port-block">
    <div class="form-row port-row">
      <strong>{{ port.id }}</strong>
      <label>电压 <input v-model.number="port.rated_voltage_v" type="number" min="0.01" step="0.1" class="w-80"> V</label>
      <label>电流 <input v-model.number="port.rated_current_a" type="number" min="0.001" step="0.1" class="w-80"> A</label>
      <label>类型 <select v-model="port.output_type"><option value="adjustable">PD</option><option value="fixed">固定</option></select></label>
      <button type="button" class="btn btn-outline btn-sm" :disabled="product.ports.length <= 2" @click="removePort(port.id)">移除</button>
    </div>
    <details class="profile-details"><summary>{{ port.id }} 铭牌档位与测量位置</summary>
      <p class="hint">请按铭牌完整声明档位；未声明时仅作工程测量，法规判定待确认。</p>
      <div class="form-row"><label>测量位置 <select v-model="port.measurement_point"><option :value="null">待确认</option><option value="port">输出插座</option><option value="cable_end">线缆末端</option></select></label>
        <label>厂家随附线缆 <select v-model="port.output_cable_supplied"><option :value="null">待确认</option><option :value="true">是</option><option :value="false">否</option></select></label></div>
      <div class="profile-table table-wrap" role="region" :aria-label="port.id + ' 铭牌档位'" tabindex="0"><table><thead><tr><th scope="col">电压</th><th scope="col">满载电流</th><th scope="col">功率</th><th scope="col" aria-label="操作"></th></tr></thead><tbody>
        <tr v-for="(profile, index) in (port.output_profiles || [])" :key="index"><td><select v-model.number="profile.voltage" :aria-label="port.id + ' 档位电压'"><option v-for="v in voltages" :key="v" :value="v" :disabled="profile.voltage !== v && port.output_profiles.some(row => row.voltage === v)">{{ v }} V</option></select></td><td><input v-model.number="profile.current" type="number" min="0.001" step="any" class="w-80" :aria-label="port.id + ' 档位电流'"> A</td><td>{{ profile.current > 0 ? (profile.voltage * profile.current).toFixed(2) + ' W' : '—' }}</td><td><button type="button" class="btn btn-outline btn-sm" :aria-label="port.id + ' 移除档位 ' + (index + 1)" @click="port.output_profiles.splice(index, 1)">×</button></td></tr>
      </tbody></table></div>
      <button type="button" class="btn btn-outline btn-sm add-profile" :disabled="(port.output_profiles || []).length >= voltages.length" @click="addProfile(port)">增加档位</button>
    </details></div>
    <button type="button" class="btn btn-outline btn-sm" :disabled="product.ports.length >= 4" @click="addPort">添加端口</button>
    <h3>输出组合与满载分配</h3>
    <div v-for="(combo, index) in product.output_combinations" :key="index" class="combo">
      <div class="form-row"><label>组合名称 <input v-model.trim="combo.id" aria-label="组合名称" class="text-input"></label><button type="button" class="btn btn-outline btn-sm" :disabled="product.output_combinations.length <= 1" @click="product.output_combinations.splice(index, 1)">移除组合</button></div>
      <div v-for="port in product.ports" :key="port.id" class="form-row port-row">
        <label><input type="checkbox" :checked="!!findOutput(combo, port.id)" @change="toggleOutput(combo, port, $event.target.checked)"> {{ port.id }}</label>
        <template v-if="findOutput(combo, port.id)"><label>电压 <input v-model.number="findOutput(combo, port.id).voltage_v" type="number" min="0.01" step="0.1" class="w-80"> V</label><label>电流 <input v-model.number="findOutput(combo, port.id).current_a" type="number" min="0.001" step="0.1" class="w-80"> A</label></template>
      </div>
      <p class="hint">组合满载 {{ power(combo).toFixed(2) }} W；按整机额定功率比例降额后 {{ Math.min(power(combo), Number(product.rated_power_w) || 0).toFixed(2) }} W</p>
    </div>
    <button type="button" class="btn btn-outline btn-sm" @click="addCombination">添加组合</button>
  </div>
</template>
<script setup>
const { product } = defineProps({ product: { type: Object, required: true } })
const voltages = [5, 9, 12, 15, 20, 28, 36, 48]
function addProfile(port) {
  if (!port.output_profiles) port.output_profiles = []
  const voltage = voltages.find(v => !port.output_profiles.some(row => row.voltage === v))
  if (voltage) port.output_profiles.push({ voltage, current: null })
}
const findOutput = (combo, id) => combo.ports.find(row => row.port_id === id)
function toggleOutput(combo, port, enabled) {
  if (enabled) combo.ports.push({ port_id: port.id, voltage_v: port.rated_voltage_v, current_a: port.rated_current_a })
  else combo.ports = combo.ports.filter(row => row.port_id !== port.id)
}
function addPort() {
  const id = [1, 2, 3, 4].map(n => `port${n}`).find(id => !product.ports.some(port => port.id === id))
  if (id) product.ports.push({ id, rated_voltage_v: 20, rated_current_a: 3, output_type: 'adjustable' })
}
function removePort(id) { product.ports = product.ports.filter(port => port.id !== id); product.output_combinations.forEach(combo => { combo.ports = combo.ports.filter(row => row.port_id !== id) }) }
function addCombination() {
  let n = 1; while (product.output_combinations.some(combo => combo.id === `c${n}`)) n++
  product.output_combinations.push({ id: `c${n}`, ports: [] })
}
function power(combo) { return combo.ports.reduce((sum, row) => sum + (Number(row.voltage_v) || 0) * (Number(row.current_a) || 0), 0) }
</script>
<style scoped>
h3 { font-size: 14px; margin: 16px 0 10px; }
.combo { padding: 12px; margin: 10px 0; border: 1px solid var(--border-default); border-radius: var(--radius-control); }
.port-row { align-items: center; }
.text-input { width: 140px; min-height: 38px; padding: 8px 10px; box-sizing: border-box; border: 1px solid var(--border-default); border-radius: var(--radius-control, 12px); background: var(--bg-input); color: var(--text-primary); font: inherit; }
.profile-details { margin: 4px 0 12px; padding: 10px 12px; border: 1px solid var(--border-default); border-radius: var(--radius-control, 12px); }
.profile-details summary { cursor: pointer; font-size: 13px; color: var(--text-primary); }
.profile-table { overflow-x: auto; } table { width: 100%; border-collapse: collapse; font-size: 13px; } th, td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border-default); white-space: nowrap; } th { background: var(--bg-elevated); color: var(--text-secondary); } .add-profile { margin-top: 10px; }
@media (max-width: 640px) { .profile-table th, .profile-table td { padding: 6px 3px; font-size: 12px; } .profile-table input { width: 55px; } .profile-table select { min-width: 60px; padding: 5px; } .profile-table .btn { padding: 4px 7px; min-width: 30px; } }
.hint { color: var(--text-secondary); font-size: 13px; }
</style>
