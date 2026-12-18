<template>
  <div ref="dashboardRoot" class="dashboard test-page">
    <div class="page-header">
      <h1>仪表控制面板</h1>
      <RouterLink class="device-entry" to="/settings#instrument-connections">设备连接</RouterLink>
    </div>

    <!-- 刷新控制 -->
    <div class="card refresh-bar" role="group" aria-label="仪表数据刷新" :aria-busy="refreshing">
      <button class="btn btn-gray btn-sm" @click="refreshAll" :disabled="refreshing">{{ refreshing ? '刷新中…' : '刷新数据' }}</button>
      <label class="auto-refresh-label">
        <input v-model="autoRefresh" type="checkbox" @change="toggleAutoRefresh">
        自动刷新
      </label>
      <select v-model="refreshInterval" @change="onIntervalChange" class="refresh-select" aria-label="自动刷新间隔">
        <option :value="500">500ms</option>
        <option :value="1000">1s</option>
        <option :value="2000">2s</option>
        <option :value="5000">5s</option>
      </select>
      <span v-if="refreshFailCount > 0" class="refresh-warn" role="status">
        连续失败 {{ refreshFailCount }} 次
      </span>
      <span v-if="lastRefreshTime" class="last-refresh">
        最后刷新: {{ lastRefreshTime }}
      </span>
    </div>

    <!-- 仪表控制卡片网格 -->
    <div class="inst-grid">

      <!-- AC Source -->
      <section class="card instrument-card">
        <div class="instrument-heading">
          <h2 class="card-title">{{ deviceStore.devices.IT7324.label }}</h2>
          <span :class="['instrument-status', { ready: deviceStore.devices.IT7324.connected }]">{{ deviceStore.devices.IT7324.connected ? '已连接' : '未连接' }}</span>
        </div>
        <div class="meas-display">
          <MeasurementDisplay label="电压" :value="acMeas.v" unit="V" :precision="1" />
          <MeasurementDisplay label="电流" :value="acMeas.i" unit="A" :precision="2" />
          <MeasurementDisplay label="功率" :value="acMeas.p" unit="W" :precision="1" />
        </div>
        <div class="form-row on-off-row" role="group" aria-label="AC 输出控制">
          <button class="btn btn-green btn-sm" aria-label="开启 AC 输出" @click="acOn" :disabled="acOutputOn">ON</button>
          <button class="btn btn-red btn-sm" aria-label="关闭 AC 输出" @click="acOff" :disabled="!acOutputOn">OFF</button>
        </div>
        <div class="form-row field-row">
          <label class="control-field"><span>电压</span><span class="input-unit">
            <input v-model.number="acV" type="number" placeholder="V" class="w-70" @change="acApply">
            <span class="unit">V</span>
          </span></label>
          <label class="control-field"><span>频率</span><span class="input-unit">
            <input v-model.number="acF" type="number" placeholder="Hz" class="w-55" @change="acApply">
            <span class="unit">Hz</span>
          </span></label>
        </div>
      </section>

      <!-- 电子负载 -->
      <section class="card instrument-card">
        <div class="instrument-heading">
          <h2 class="card-title">电子负载 (IT8514B+)</h2>
          <span :class="['instrument-status', { ready: deviceStore.devices['IT8514B+'].connected }]">{{ deviceStore.devices['IT8514B+'].connected ? '已连接' : '未连接' }}</span>
        </div>
        <div class="meas-display">
          <MeasurementDisplay label="电压" :value="loadMeas.v" unit="V" :precision="2" />
          <MeasurementDisplay label="电流" :value="loadMeas.i" unit="A" :precision="3" />
          <MeasurementDisplay label="功率" :value="loadMeas.p" unit="W" :precision="2" />
        </div>
        <div class="form-row on-off-row" role="group" aria-label="电子负载输入控制">
          <button class="btn btn-green btn-sm" aria-label="开启电子负载输入" @click="loadOn" :disabled="loadOutputOn">ON</button>
          <button class="btn btn-red btn-sm" aria-label="关闭电子负载输入" @click="loadOff" :disabled="!loadOutputOn">OFF</button>
        </div>
        <div class="form-row mode-row">
          <span class="form-label">模式</span>
          <div class="mode-group" role="group" aria-label="电子负载模式">
            <button
              v-for="m in ['CC','CV','CR','CW']"
              :key="m"
              :class="['mode-btn-mini', { active: loadMode === m }]"
              :aria-pressed="loadMode === m"
              @click="setLoadMode(m)"
            >{{ m }}</button>
          </div>
        </div>
        <div class="form-row field-row">
          <label class="control-field"><span>设定值</span><span class="input-unit">
            <input v-model.number="loadValue" type="number" step="0.1" class="w-80" @change="loadSet">
            <span class="unit">{{ loadUnit }}</span>
          </span></label>
        </div>
        <!-- 动态负载配置（默认折叠） -->
        <button type="button" class="dyn-toggle" :aria-expanded="dynExpanded" @click="dynExpanded = !dynExpanded">
          <span class="dyn-arrow" aria-hidden="true">{{ dynExpanded ? '▼' : '▶' }}</span>
          动态负载配置
        </button>
        <fieldset v-show="dynExpanded" class="dyn-row">
          <legend class="visually-hidden">动态负载参数</legend>
          <label class="control-field"><span>低电流</span><span class="input-unit">
            <input v-model.number="dynLow" type="number" step="0.1" class="w-80"><span class="unit">A</span>
          </span></label>
          <label class="control-field"><span>高电流</span><span class="input-unit">
            <input v-model.number="dynHigh" type="number" step="0.1" class="w-80"><span class="unit">A</span>
          </span></label>
          <label class="control-field"><span>频率</span><span class="input-unit">
            <input v-model.number="dynFreq" type="number" class="w-80"><span class="unit">Hz</span>
          </span></label>
          <label class="control-field"><span>占空比</span><span class="input-unit">
            <input v-model.number="dynDuty" type="number" class="w-70"><span class="unit">%</span>
          </span></label>
          <div class="dyn-actions">
            <button class="btn btn-cyan btn-sm" @click="loadDynamic">启动动态</button>
            <button class="btn btn-orange btn-sm" @click="loadStopDynamic">停止</button>
          </div>
        </fieldset>
      </section>

      <!-- 万用表 -->
      <section class="card instrument-card dmm-card">
        <div class="instrument-heading">
          <h2 class="card-title">{{ deviceStore.devices.SDM3065X.label }}</h2>
          <span :class="['instrument-status', { ready: deviceStore.devices.SDM3065X.connected }]">{{ deviceStore.devices.SDM3065X.connected ? '已连接' : '未连接' }}</span>
        </div>
        <div class="meas-display dmm-display">
          <MeasurementDisplay label="DC 电压" :value="dmmMeas.voltage" unit="V" :precision="4" />
        </div>
      </section>

      <!-- 功率计 -->
      <section class="card instrument-card">
        <div class="instrument-heading">
          <h2 class="card-title">功率计 (Chroma 66205)</h2>
          <span :class="['instrument-status', { ready: deviceStore.devices.Chroma66205.connected }]">{{ deviceStore.devices.Chroma66205.connected ? '已连接' : '未连接' }}</span>
        </div>
        <div class="meas-display pwr-display">
          <MeasurementDisplay label="Vrms" :value="pwrMeas.v_rms" unit="V" :precision="1" />
          <MeasurementDisplay label="Irms" :value="pwrMeas.i_rms" unit="A" :precision="2" />
          <MeasurementDisplay label="Pin" :value="pwrMeas.pin" unit="W" :precision="1" color="red" />
          <MeasurementDisplay label="频率" :value="pwrMeas.freq" unit="Hz" :precision="1" />
          <MeasurementDisplay label="THD" :value="pwrMeas.thd" unit="%" :precision="1" color="orange" />
          <MeasurementDisplay label="PF" :value="pwrMeas.pf" :precision="3" />
          <MeasurementDisplay label="视在功率" :value="pwrMeas.apparent" unit="VA" :precision="1" color="cyan" />
          <MeasurementDisplay label="无功功率" :value="pwrMeas.reactive" unit="var" :precision="1" color="purple" />
        </div>
      </section>

      <!-- 示波器 (SDS5034X) -->
      <section class="card instrument-card">
        <div class="instrument-heading">
          <h2 class="card-title">示波器 (SDS5034X)</h2>
          <span :class="['instrument-status', { ready: deviceStore.scopeConnected }]">{{ deviceStore.scopeConnected ? '已连接' : '未连接' }}</span>
        </div>
        <div class="form-row">
          <button class="btn btn-blue btn-sm" @click="scopeMeasure" :disabled="!deviceStore.scopeConnected">读取测量值</button>
          <button class="btn btn-cyan btn-sm" @click="scopeScreenshot" :disabled="!deviceStore.scopeConnected">截图下载</button>
        </div>
        <div v-if="scopeMeasLoading" class="scope-hint" role="status">正在读取测量值…</div>
        <div v-else-if="scopeMeasError" class="scope-hint feedback-error" role="alert">{{ scopeMeasError }}</div>
        <div v-else-if="!scopeMeas" class="scope-hint empty-measurement">暂无测量值</div>
        <div v-if="scopeMeas && scopeMeasError" class="last-sample-label">上次读数</div>
        <div class="meas-display scope-display" v-if="scopeMeas">
          <MeasurementDisplay label="Vpp" :value="scopeMeas.vpp_mV" unit="mV" :precision="1" color="orange" />
          <MeasurementDisplay label="Vrms" :value="scopeMeas.vrms_mV" unit="mV" :precision="1" color="cyan" />
          <MeasurementDisplay label="Vavg" :value="scopeMeas.vavg" unit="V" :precision="4" />
          <MeasurementDisplay label="Freq" :value="scopeMeas.freq" unit="Hz" :precision="1" color="blue" />
        </div>
      </section>

      <!-- 温度仪 (SH-X) -->
      <section class="card instrument-card">
        <div class="instrument-heading">
          <h2 class="card-title">温度仪 (SH-X)</h2>
          <span :class="['instrument-status', { ready: deviceStore.devices.SHX.connected }]">{{ deviceStore.devices.SHX.connected ? '已连接' : '未连接' }}</span>
        </div>
        <div v-if="testRunning" class="warn-msg" role="status">测试运行中，温度读取已暂停</div>
        <div class="form-row">
          <button class="btn btn-blue btn-sm" @click="tempRead" :disabled="tempDisabled || tempLoading">{{ tempLoading ? '读取中...' : '读取温度' }}</button>
          <span v-if="tempTime" class="unit">{{ tempTime }}</span>
        </div>
        <div v-if="tempError" class="scope-hint feedback-error" role="alert">{{ tempError }}</div>
        <div v-if="Object.keys(tempMeas).length && tempError" class="last-sample-label">上次读数</div>
        <div class="meas-display temp-display" v-if="Object.keys(tempMeas).length">
          <MeasurementDisplay
            v-for="(t, k) in tempMeas" :key="k"
            :label="'CH' + k.slice(1)" :value="t" unit="°C" :precision="1"
            :color="t != null && t >= 60 ? 'red' : 'cyan'"
          />
        </div>
        <div class="scope-hint empty-measurement" v-else-if="!tempError && !tempLoading">暂无温度读数</div>
      </section>

    </div>

    <div class="card km003c-card">
      <Km003cWorkbench :active="active" />
    </div>

    <!-- 示波器实时画面；已移除的摄像头不再保留占位卡。 -->
    <div class="stream-row">
      <div style="min-width: 0;">
        <ScopeStream />
      </div>
    </div>


  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { useAPI } from '../composables/useAPI';
import { useToast } from '../composables/useToast';
import { useDeviceStore } from '../stores/device';
import MeasurementDisplay from '../components/MeasurementDisplay.vue';
import ScopeStream from '../components/ScopeStream.vue';
import Km003cWorkbench from '../components/Km003cWorkbench.vue';
import '../styles/test-common.css';
import { useDashboard } from '../features/instruments/dashboard/useDashboard.js';
const {
  get,
  post
} = useAPI();
const {
  showToast
} = useToast();
const deviceStore = useDeviceStore();
const props = defineProps({ active: { type: Boolean, default: true }, focusInstrument: { type: String, default: '' } });
const active = computed(() => props.active);
const dashboardRoot = ref(null);
function focusRequestedInstrument() {
  if (props.active && props.focusInstrument === 'km003c') nextTick(() => dashboardRoot.value?.querySelector('[data-instrument="km003c"]')?.scrollIntoView({ block: 'start', behavior: 'smooth' }));
}
onMounted(focusRequestedInstrument);
watch(() => [props.active, props.focusInstrument], focusRequestedInstrument);
// ==================== 测试运行状态 ====================
const {
  acV,
  acF,
  acMeas,
  acOutputOn,
  acApply,
  acOn,
  acOff,
  loadMode,
  loadValue,
  loadMeas,
  loadUnit,
  loadOutputOn,
  dynLow,
  dynHigh,
  dynFreq,
  dynDuty,
  dynExpanded,
  setLoadMode,
  loadSet,
  loadOn,
  loadOff,
  loadDynamic,
  loadStopDynamic,
  scopeMeas,
  scopeMeasLoading,
  scopeMeasError,
  tempMeas,
  tempLoading,
  tempError,
  tempTime,
  tempDisabled,
  tempRead,
  scopeMeasure,
  scopeScreenshot,
  testRunning,
  dmmMeas,
  pwrMeas,
  autoRefresh,
  lastRefreshTime,
  refreshInterval,
  refreshing,
  refreshFailCount,
  refreshAll,
  toggleAutoRefresh,
  onIntervalChange
} = useDashboard({
  get,
  post,
  showToast,
  deviceStore,
  active,
  localStorage,
  location,
  document,
  setTimeout: window.setTimeout.bind(window),
  clearTimeout: window.clearTimeout.bind(window),
  setInterval: window.setInterval.bind(window),
  clearInterval: window.clearInterval.bind(window)
});
</script>

<style scoped>
.dashboard { padding: 16px; max-width: 1200px; margin: 0 auto; }
.dashboard .page-header { align-items: center; justify-content: space-between; flex-wrap: wrap; }
.device-entry { display: inline-flex; align-items: center; min-height: var(--control-height); color: var(--text-secondary); font-size: 13px; padding: 5px 12px; border: 1px solid var(--border-default); border-radius: var(--radius-control); text-decoration: none; background: var(--bg-card); }
.device-entry:hover { border-color: var(--border-primary); color: var(--accent); }
.inst-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: start; gap: 16px; margin-bottom: 16px; }
.inst-grid > .card { margin-bottom: 0; min-width: 0; }
.instrument-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 16px; }
.instrument-heading .card-title { margin: 0; font-size: 14px; line-height: 22px; color: var(--text-primary); overflow-wrap: anywhere; }
.instrument-status { display: inline-flex; align-items: center; flex: 0 0 auto; gap: 6px; font-size: 13px; line-height: 22px; color: var(--text-secondary); white-space: nowrap; }
.instrument-status::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: var(--text-muted); }
.instrument-status.ready { color: var(--success); }
.instrument-status.ready::before { background: var(--success); }
.form-row { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.form-row label, .form-label { font-size: 13px; color: var(--text-secondary); line-height: 20px; }
.on-off-row { margin-top: 14px; }
.on-off-row .btn { min-width: 64px; }
.field-row { margin-top: 14px; gap: 16px; }
.control-field { display: flex; flex-direction: column; align-items: flex-start; min-width: 0; gap: 6px; }
.input-unit { display: inline-flex; align-items: center; gap: 8px; max-width: 100%; }
.mode-row { margin-top: 14px; }
.mode-group { display: flex; flex-wrap: wrap; gap: 4px; background: var(--bg-input); padding: 3px; border: 1px solid var(--border-default); border-radius: var(--radius-control); }
.mode-btn-mini { min-height: var(--control-height); padding: 5px 12px; border: 1px solid transparent; border-radius: var(--radius-control); background: transparent; color: var(--text-secondary); font-family: var(--font-sans); font-size: 13px; line-height: 20px; font-weight: 500; cursor: pointer; transition: background var(--dur-fast), color var(--dur-fast); }
.mode-btn-mini:hover { background: var(--accent-bg); color: var(--text-primary); }
.mode-btn-mini.active { background: var(--button-primary, var(--accent-strong)); color: #fff; }
.dyn-toggle { display: flex; align-items: center; gap: 8px; width: 100%; min-height: var(--control-height); padding: 10px 0 0; margin-top: 16px; border: 0; border-top: 1px solid var(--border-default); border-radius: 0; background: transparent; color: var(--text-secondary); font-family: var(--font-sans); font-size: 13px; line-height: 20px; font-weight: 500; text-align: left; cursor: pointer; }
.dyn-toggle:hover { color: var(--accent); }
.dyn-arrow { font-size: 10px; }
.dyn-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px 16px; min-width: 0; margin: 12px 0 0; padding: 14px; background: var(--bg-elevated); border: 1px solid var(--border-default); border-radius: var(--radius-control); }
.dyn-actions { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 8px; padding-top: 12px; border-top: 1px solid var(--border-default); }
.meas-display { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; padding: 16px; background: var(--bg-elevated); border: 1px solid var(--border-default); border-radius: var(--radius-control); }
.meas-display :deep(.meas-label) { font-size: 13px; line-height: 20px; color: var(--text-secondary); letter-spacing: 0; text-transform: none; }
.meas-display :deep(.meas-val) { font-size: clamp(16px, 1.65vw, 22px); line-height: 1.4; font-weight: 600; }
.dmm-display { grid-template-columns: minmax(0, 1fr); }
.dmm-display :deep(.meas-val) { font-size: 28px; }
.pwr-display { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.scope-display, .temp-display { grid-template-columns: repeat(4, minmax(0, 1fr)); margin-top: 12px; }
.scope-display :deep(.meas-val), .temp-display :deep(.meas-val), .pwr-display :deep(.meas-val) { font-size: 16px; }
.scope-hint { margin-top: 12px; padding: 12px 14px; font-size: 13px; line-height: 1.6; color: var(--text-secondary); background: var(--bg-elevated); border-radius: var(--radius-control); border: 1px solid var(--border-default); overflow-wrap: anywhere; }
.empty-measurement { min-height: 76px; display: flex; justify-content: center; align-items: center; }
.feedback-error { color: var(--danger); background: var(--danger-bg); border-color: var(--danger); }
.last-sample-label { margin-top: 12px; font-size: 13px; color: var(--text-secondary); }
.warn-msg { margin-bottom: 12px; padding: 10px 12px; border: 1px solid var(--border-default); border-radius: var(--radius-control); color: var(--warning); background: var(--warning-bg); font-size: 13px; line-height: 1.6; }
.refresh-bar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-bottom: 20px; }
.auto-refresh-label { display: inline-flex; align-items: center; gap: 6px; color: var(--text-secondary); font-size: 13px; cursor: pointer; }
.auto-refresh-label input { margin: 0; accent-color: var(--accent); }
.refresh-select { background: var(--bg-input); border: 1px solid var(--border-default); color: var(--text-primary); min-height: var(--control-height); padding: 5px 8px; border-radius: var(--radius-control); font-size: 13px; font-family: var(--font-sans); }
.last-refresh { color: var(--text-secondary); font-size: 13px; line-height: 20px; margin-left: auto; font-variant-numeric: tabular-nums; }
.refresh-warn { color: var(--warning); font-size: 13px; line-height: 20px; }
.km003c-card { margin-top: 16px; }
.stream-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 16px; margin-top: 20px; }
.stream-row > div { display: flex; flex-direction: column; min-width: 0; }
.stream-row > div > * { flex: 1; }
.dashboard .btn { min-height: var(--control-height); padding-top: 5px; padding-bottom: 5px; font-size: 13px; line-height: 20px; }
.dashboard .btn-blue, .dashboard .btn-cyan { background: var(--button-primary, var(--accent-strong)); color: #fff; }
.dashboard .btn-green { background: var(--button-success, var(--success-strong)); color: #fff; }
.dashboard .btn-red { background: var(--button-danger, var(--danger-strong)); color: #fff; }
.dashboard .btn-orange { background: var(--bg-card); border: 1px solid var(--border-default); color: var(--text-primary); }
.mode-btn-mini:focus-visible, .dyn-toggle:focus-visible, .device-entry:focus-visible, .refresh-select:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.visually-hidden { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; border: 0; }
@media (max-width: 900px) { .inst-grid { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 540px) {
  .dashboard { padding: 12px; }
  .dashboard .page-header { align-items: baseline; gap: 12px; }
  .instrument-heading { gap: 8px; }
  .instrument-heading .card-title { font-size: 13px; }
  .refresh-bar { gap: 10px; }
  .last-refresh { width: 100%; margin-left: 0; padding-top: 8px; border-top: 1px solid var(--border-default); }
  .pwr-display, .scope-display, .temp-display { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .meas-display { padding: 12px; gap: 12px; }
  .meas-display :deep(.meas-val) { font-size: 16px; }
  .dmm-display :deep(.meas-val) { font-size: 24px; }
  .dyn-row { padding: 12px; gap: 12px; }
}
</style>
