<template>
  <section :id="panelId" data-instrument="km003c" class="pd-test-mode" aria-label="KM003C 协议控制" :aria-busy="requestPending || manualBusy">
    <div class="connection-line">
      <div class="connection-title"><span :class="['connection-dot', { on: connected }]" aria-hidden="true"></span><strong>PowerZ (KM003C)</strong><span class="connection-state">{{ connected ? '已连接' : '未连接' }}</span></div>
      <button type="button" v-if="!connected" class="btn btn-blue btn-sm" :disabled="running || requestPending" @click="connectPd">{{ requestPending ? '连接中…' : '连接 KM003C' }}</button>
      <button type="button" v-else class="btn btn-red btn-sm" :disabled="controlsDisabled" @click="disconnectPd">断开</button>
    </div>
    <div v-if="requestError" class="operation-error" role="alert">{{ requestError }}</div>
    <div v-if="operationError" class="operation-error" role="alert">{{ operationError }}</div>
    <div v-if="manualOperation" class="operation-line" role="status">
      <span>{{ operationStateText }}</span>
      <button type="button" v-if="manualBusy" class="btn btn-red btn-sm" :disabled="running || !canCancel" @click="cancelOperation">{{ cancelPending || manualOperation.state === 'stopping' ? '停止中…' : '停止当前操作' }}</button>
    </div>
    <!-- 修复163: 测试运行中整页锁定提示 (入口导航已屏蔽, 直达 URL 时兜底) -->
    <div v-if="running" class="pd-locked-warn">
      ⚠️ 测试运行中，协议诱骗已禁用（测试结束后恢复本页功能）
    </div>
    <!-- 测试运行中, 主内容区整体替换为静态说明, 避免页面空白 -->
    <div v-if="running" class="pd-locked-panel">
      <div class="pd-locked-title">🛠 协议诱骗器 (KM003C) 控制已锁定</div>
      <p>为避免干扰正在进行的测试，本页在测试期间不进行任何协议检测、PDO 读取或状态轮询。</p>
      <p>测试结束后自动恢复控制。</p>
    </div>
    <fieldset v-else class="protocol-content" aria-label="快充协议参数" :disabled="controlsDisabled">
    <!-- 顶部工具栏 -->
    <div class="toolbar">
      <div class="toolbar-left">
        <span class="title">协议检测 &amp; 电压诱骗</span>
        <span v-if="emBadge && protocol === 'pd'" class="em-badge" :class="emBadgeClass">{{ emBadge }}</span>
      </div>
      <div class="toolbar-right">
        <button type="button" class="btn btn-gray btn-sm" @click="refreshStatus">刷新状态</button>
        <button type="button" v-if="protocol === 'pd'" class="btn btn-red btn-sm" @click="resetPD">PD 重置</button>
        <button type="button" v-if="!capabilities || capabilityReasons.avs_request" class="btn btn-gray btn-sm" @click="readCapabilities">重新读取能力</button>
      </div>
    </div>

    <!-- 协议切换 -->
    <div class="protocol-tabs" role="group" aria-label="选择快充协议">
      <button type="button"
        v-for="p in protocolOptions"
        :key="p.key"
        :class="['proto-tab', { active: protocol === p.key }]"
        :aria-pressed="protocol === p.key"
        :disabled="protocolSwitching"
        @click="switchProtocol(p.key)"
      >{{ p.label }}</button>
      <span v-if="protocolSwitching" class="proto-switching">切换中...</span>
      <button type="button" class="btn btn-purple btn-sm detect-btn" :disabled="detecting || protocolSwitching"
              @click="detectProtocols">
        {{ detecting ? '检测中…' : '自动检测协议' }}
      </button>
      <div v-if="detectResult" class="detect-result">
        <div class="detect-result-title">检测结果:</div>
        <div class="detect-protocols">
          <span v-for="proto in ['PD', 'QC', 'UFCS', 'FCP', 'SCP', 'AFC']" :key="proto"
                :class="['detect-proto-badge', detectResult.protocols.includes(proto) ? 'supported' : 'unsupported']">
            {{ proto }}
          </span>
        </div>
      </div>
    </div>

    <!-- 主体：左右分栏 -->
    <div class="main-layout">
      <!-- 左侧面板 -->
      <div class="left-panel">
        <!-- ===== PD 模式 ===== -->
        <template v-if="protocol === 'pd'">
        <!-- PD 协议协商 -->
        <div class="section-card">
          <div class="section-title">PD 协议协商</div>
          <div class="section-body">
            <div class="btn-row">
              <button type="button" class="btn btn-blue btn-sm" :disabled="negotiating" @click="negotiate(2)">
                {{ negotiating ? '协商中...' : '检测协议 (EPR)' }}
              </button>
              <button type="button" class="btn btn-blue btn-sm" :disabled="negotiating" @click="negotiate(1)">
                检测协议 (SPR)
              </button>
              <button type="button" class="btn btn-gray btn-sm" @click="readPDO">刷新 PDO</button>
            </div>
            <div v-if="negotiateStatus" class="negotiate-status" :style="{ color: negotiateStatusColor }">
              {{ negotiateStatus }}
            </div>
          </div>
        </div>

        <!-- PDO 列表 -->
        <div class="section-card">
          <div class="section-title">
            充电器 PDO 列表
            <span v-if="maxPowerText" class="max-power-text">{{ maxPowerText }}</span>
          </div>
          <div class="section-body">
            <div v-if="pdos.length === 0" class="pdo-empty">(无 PDO, 请先协商)</div>
            <div v-else class="pdo-list">
              <div v-for="p in pdos" :key="p.pos" class="pdo-item">
                <span class="pdo-pos">#{{ p.pos }}</span>
                <span class="pdo-type" :class="pdoTypeClass(p.type)">{{ p.type }}</span>
                <span class="pdo-range">
                  <template v-if="p.type === 'PPS' || p.type === 'AVS'">
                    {{ Number(p.vmin ?? 0).toFixed(1) }}-{{ Number(p.vmax ?? 0).toFixed(1) }}V
                  </template>
                  <template v-else>
                    {{ Number(p.vmin ?? 0).toFixed(1) }}V
                  </template>
                  / {{ Number(p.imax ?? 0).toFixed(2) }}A
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- 固定电压诱骗 -->
        <div class="section-card">
          <div class="section-title">固定电压诱骗 (Fixed / EPR)</div>
          <div class="section-body">
            <div v-if="fixedPDOS.length === 0" class="pdo-empty">(无 Fixed/EPR PDO)</div>
            <div v-else class="pdo-btn-grid">
              <button type="button"
                v-for="p in fixedPDOS"
                :key="p.pos"
                class="pdo-volt-btn"
                :title="`PDO #${p.pos} [${p.type}] ${Number(p.vmin ?? 0).toFixed(1)}V / ${Number(p.imax ?? 0).toFixed(2)}A`"
                @click="applyFixed(p)"
              >
                {{ Number(p.vmin ?? 0).toFixed(0) }}V / {{ Number(p.imax ?? 0).toFixed(1) }}A
              </button>
            </div>
          </div>
        </div>

        <!-- PPS 电压诱骗 -->
        <div class="section-card">
          <div class="section-title">PPS 电压诱骗 (滑条)</div>
          <div class="section-body">
            <div class="form-line">
              <label :for="panelId + '-selectedPPSPos'" class="form-label">PPS 档位:</label>
              <select
                :id="panelId + '-selectedPPSPos'"
                v-model="selectedPPSPos"
                class="pps-select"
                :disabled="ppsPDOS.length === 0"
                @change="onPPSSelect"
              >
                <option value="" :disabled="true">(无 PPS PDO)</option>
                <option v-for="p in ppsPDOS" :key="p.pos" :value="p.pos">
                  #{{ p.pos }} PPS {{ Number(p.vmin ?? 0).toFixed(1) }}-{{ Number(p.vmax ?? 0).toFixed(1) }}V / {{ Number(p.imax ?? 0).toFixed(2) }}A
                </option>
              </select>
            </div>
            <div class="form-line">
              <label :for="panelId + '-sliderMV'" class="form-label">电压:</label>
              <input
                :id="panelId + '-sliderMV'"
                ref="voltSlider"
                v-model.number="sliderMV"
                type="range"
                class="volt-slider"
                :aria-valuetext="`${(sliderMV / 1000).toFixed(3)} 伏`"
                :min="sliderMin"
                :max="sliderMax"
                step="20"
                :disabled="ppsPDOS.length === 0"
                @input="onSliderInput"
              />
              <span class="volt-label">{{ (sliderMV / 1000).toFixed(3) }}V</span>
            </div>
            <div class="form-line">
              <label :for="panelId + '-curMA'" class="form-label">最大电流:</label>
              <input
                :id="panelId + '-curMA'"
                v-model.number="curMA"
                type="number"
                class="cur-input"
                min="100"
                max="5000"
                step="100"
              />
              <span class="cur-unit">mA</span>
              <span class="slider-hint">滑动停止 0.5s 自动诱骗</span>
              <button type="button" class="btn btn-green btn-sm" :disabled="!selectedPPSPos" @click="applyVoltage(false)">请求 PPS 电压</button>
            </div>
          </div>
        </div>
        <div class="section-card">
          <div class="section-title">AVS 电压诱骗</div>
          <div class="section-body">
            <p v-if="capabilities?.avs_request !== true" class="hint-text">{{ capabilityReasons.avs_request || '正在读取 KM003C 能力，暂不可请求 AVS' }}</p>
            <template v-else>
              <div v-if="avsPDOS.length === 0" class="pdo-empty">无 AVS PDO，请先检测 EPR 协议。</div>
              <div class="form-line">
                <label :for="panelId + '-selectedAVSPos'" class="form-label">AVS 档位:</label>
                <select :id="panelId + '-selectedAVSPos'" v-model="selectedAVSPos" class="pps-select" :disabled="avsPDOS.length === 0" @change="onAVSSelect">
                  <option value="" disabled>请选择 AVS PDO</option>
                  <option v-for="p in avsPDOS" :key="p.pos" :value="p.pos">#{{ p.pos }} AVS {{ Number(p.vmin).toFixed(1) }}–{{ Number(p.vmax).toFixed(1) }}V / {{ Number(p.imax).toFixed(2) }}A</option>
                </select>
              </div>
              <div class="form-line">
                <label :for="panelId + '-avsMV'" class="form-label">电压:</label><input :id="panelId + '-avsMV'" v-model.number="avsMV" type="number" :min="avsMin" :max="avsMax" step="100" class="cur-input avs-input" :disabled="!selectedAVSPos"><span class="cur-unit">mV</span>
              </div>
              <div class="form-line">
                <label :for="panelId + '-avsMA'" class="form-label">电流:</label><input :id="panelId + '-avsMA'" v-model.number="avsMA" type="number" min="1" :max="avsMaxMA" class="cur-input avs-input" :disabled="!selectedAVSPos"><span class="cur-unit">mA</span>
                <button type="button" class="btn btn-green btn-sm" :disabled="!selectedAVSPos" @click="applyAVS">请求 AVS 电压</button>
              </div>
            </template>
          </div>
        </div>
        </template>

        <!-- ===== QC 模式 ===== -->
        <template v-if="protocol === 'qc'">
          <!-- QC 2.0 固定电压 -->
          <div class="section-card">
            <div class="section-title">QC 2.0 固定电压</div>
            <div class="section-body">
              <div class="qc-volt-group">
                <button type="button"
                  v-for="v in [5, 9, 12, 20]"
                  :key="v"
                  :class="['qc-volt-btn', { active: qcSelectedVoltage === v }]"
                  :aria-pressed="qcSelectedVoltage === v"
                  :disabled="qcBusy"
                  @click="qcRequest(v)"
                >{{ v }}V</button>
              </div>
            </div>
          </div>

          <!-- QC 3.0 电压控制 -->
          <div class="section-card">
            <div class="section-title">QC 3.0 电压控制</div>
            <div class="section-body">
              <div class="form-line">
                <label :for="panelId + '-qc3Voltage'" class="form-label">目标电压:</label>
                <input :id="panelId + '-qc3Voltage'" v-model.number="qc3Voltage" type="number" min="3600" max="20000" step="200" class="cur-input" style="width:100px" :disabled="qcBusy">
                <span class="cur-unit">mV</span>
                <button type="button" class="btn btn-blue btn-sm" :disabled="qcBusy" @click="qc3Set">设置电压</button>
              </div>
              <div class="form-line">
                <label :for="panelId + '-qc3Step'" class="form-label">步进:</label>
                <input :id="panelId + '-qc3Step'" v-model.number="qc3Step" type="number" min="1" max="100" step="1" class="cur-input" style="width:60px" :disabled="qcBusy">
                <button type="button" class="btn btn-green btn-sm" :disabled="qcBusy" @click="qc3Inc(qc3Step)">递增</button>
                <button type="button" class="btn btn-orange btn-sm" :disabled="qcBusy" @click="qc3Dec(qc3Step)">递减</button>
              </div>
              <div class="form-line">
                <span class="form-label">快捷:</span>
                <button type="button" class="btn btn-gray btn-sm" :disabled="qcBusy" @click="qc3Inc(1)">+200mV</button>
                <button type="button" class="btn btn-gray btn-sm" :disabled="qcBusy" @click="qc3Dec(1)">-200mV</button>
                <button type="button" class="btn btn-gray btn-sm" :disabled="qcBusy" @click="qc3Inc(5)">+1000mV</button>
                <button type="button" class="btn btn-gray btn-sm" :disabled="qcBusy" @click="qc3Dec(5)">-1000mV</button>
              </div>
            </div>
          </div>
        </template>

        <!-- ===== UFCS 模式 ===== -->
        <template v-if="protocol === 'ufcs'">
          <!-- UFCS PDO 列表 -->
          <div class="section-card">
            <div class="section-title">
              UFCS PDO 列表
              <span v-if="ufcsTotalPower" class="max-power-text">(总功率 {{ ufcsTotalPower }}W)</span>
            </div>
            <div class="section-body">
              <div class="btn-row" style="margin-bottom:10px">
                <button type="button" class="btn btn-blue btn-sm" :disabled="ufcsBusy" @click="ufcsGetPdo">{{ ufcsBusy ? '读取中...' : '读取 PDO' }}</button>
              </div>
              <div v-if="ufcsPdoList.length === 0" class="pdo-empty">(无 PDO, 请先读取)</div>
              <div v-else class="ufcs-pdo-list">
                <button type="button"
                  v-for="pdo in ufcsPdoList"
                  :key="pdo.pos"
                  class="ufcs-pdo-card"
                  :class="{ active: ufcsPos === pdo.pos }"
                  :aria-pressed="ufcsPos === pdo.pos"
                  @click="selectUfcsPdo(pdo)"
                >
                  <span class="ufcs-pdo-pos">#{{ pdo.pos }}</span>
                  <span class="ufcs-pdo-volt">{{ Number(pdo.voltage_min ?? 0).toFixed(1) }}-{{ Number(pdo.voltage_max ?? 0).toFixed(1) }}V</span>
                  <span class="ufcs-pdo-cur">{{ Number(pdo.current ?? 0).toFixed(1) }}A</span>
                  <span class="ufcs-pdo-pow">({{ Number(pdo.power ?? 0).toFixed(1) }}W)</span>
                </button>
              </div>
            </div>
          </div>

          <!-- UFCS 电压请求 -->
          <div class="section-card">
            <div class="section-title">UFCS 电压请求</div>
            <div class="section-body">
              <div class="form-line">
                <label :for="panelId + '-ufcsPos'" class="form-label">PDO 位置:</label>
                <input :id="panelId + '-ufcsPos'" v-model.number="ufcsPos" type="number" min="1" class="cur-input" style="width:60px" :disabled="ufcsBusy">
              </div>
              <div class="form-line">
                <label :for="panelId + '-ufcsVolt'" class="form-label">电压:</label>
                <input :id="panelId + '-ufcsVolt'" v-model.number="ufcsVolt" type="number" class="cur-input" style="width:100px" :disabled="ufcsBusy">
                <span class="cur-unit">mV</span>
              </div>
              <div class="form-line">
                <label :for="panelId + '-ufcsCur'" class="form-label">电流:</label>
                <input :id="panelId + '-ufcsCur'" v-model.number="ufcsCur" type="number" class="cur-input" style="width:100px" :disabled="ufcsBusy">
                <span class="cur-unit">mA</span>
              </div>
              <div class="form-line">
                <button type="button" class="btn btn-green btn-sm" :disabled="ufcsBusy" @click="ufcsRequest">{{ ufcsBusy ? '请求中...' : '请求电压' }}</button>
              </div>
            </div>
          </div>
        </template>

        <!-- ===== FCP 模式 ===== -->
        <template v-if="protocol === 'fcp'">
          <div class="section-card">
            <div class="section-title">FCP 固定电压</div>
            <div class="section-body">
              <div class="qc-volt-group">
                <button type="button" v-for="v in [5, 9, 12]" :key="v"
                  :class="['qc-volt-btn', { active: fcpSelectedVoltage === v }]"
                  :aria-pressed="fcpSelectedVoltage === v"
                  :disabled="fcpBusy"
                  @click="fcpAfcRequest('fcp', v)">{{ v }}V</button>
              </div>
              <p class="hint-text">FCP 支持 5V/9V/12V 固定电压输出</p>
            </div>
          </div>
        </template>

        <!-- ===== SCP 模式 ===== -->
        <template v-if="protocol === 'scp'">
          <div class="section-card">
            <div class="section-title">SCP 电压请求</div>
            <div class="section-body">
              <div class="form-line">
                <label :for="panelId + '-scpVolt'" class="form-label">电压:</label>
                <input :id="panelId + '-scpVolt'" v-model.number="scpVolt" type="number" min="1" max="20000"
                       class="cur-input" placeholder="mV" :disabled="scpBusy">
                <span class="cur-unit">mV</span>
              </div>
              <div class="form-line">
                <label :for="panelId + '-scpCur'" class="form-label">电流:</label>
                <input :id="panelId + '-scpCur'" v-model.number="scpCur" type="number" min="1" max="10000"
                       class="cur-input" placeholder="mA" :disabled="scpBusy">
                <span class="cur-unit">mA</span>
              </div>
              <div class="form-line">
                <button type="button" class="btn btn-green btn-sm" :disabled="scpBusy" @click="scpRequest">
                  {{ scpBusy ? '请求中...' : '请求电压' }}
                </button>
              </div>
              <p class="hint-text">SCP 支持自定义电压(1-20000mV)和电流(1-10000mA)</p>
            </div>
          </div>
        </template>

        <!-- ===== AFC 模式 ===== -->
        <template v-if="protocol === 'afc'">
          <div class="section-card">
            <div class="section-title">AFC 固定电压</div>
            <div class="section-body">
              <div class="qc-volt-group">
                <button type="button" v-for="v in [5, 9, 12]" :key="v"
                  :class="['qc-volt-btn', { active: afcSelectedVoltage === v }]"
                  :aria-pressed="afcSelectedVoltage === v"
                  :disabled="afcBusy"
                  @click="fcpAfcRequest('afc', v)">{{ v }}V</button>
              </div>
              <p class="hint-text">AFC 支持 5V/9V/12V 固定电压输出</p>
            </div>
          </div>
        </template>
      </div>

      <!-- 右侧面板 -->
      <div class="right-panel">
        <!-- 当前输出状态 -->
        <div class="section-card">
          <div class="section-title">当前输出状态</div>
          <div class="section-body">
            <div class="output-display">
              <div class="output-item">
                <span class="output-label">电压</span>
                <span class="output-value volt">{{ outVoltText }}</span>
              </div>
              <div class="output-item">
                <span class="output-label">电流</span>
                <span class="output-value cur">{{ outCurText }}</span>
              </div>
              <div class="output-item">
                <span class="output-label">功率</span>
                <span class="output-value pwr">{{ outPwrText }}</span>
              </div>
            </div>
            <p v-if="contractCurText" class="hint-text">PD 合约电流 {{ contractCurText }}</p>
          </div>
        </div>

        <!-- 操作日志 -->
        <div class="section-card log-card">
          <div class="section-title">操作日志</div>
          <div class="section-body">
            <div ref="logEl" class="log-panel" role="region" aria-label="KM003C 操作日志" tabindex="0">
              <div v-for="(entry, i) in logEntries" :key="i" class="log-entry">
                <span class="log-time">[{{ entry.time }}]</span>
                <span class="log-msg">{{ entry.msg }}</span>
              </div>
              <div v-if="logEntries.length === 0" class="log-empty">(暂无日志)</div>
            </div>
          </div>
        </div>
      </div>
    </div>
    </fieldset>
  </section>
</template>

<script setup>
import { computed, useId } from 'vue';
import '../styles/test-common.css';
import { useKm003cWorkbench } from '../features/instruments/pd/useKm003cWorkbench.js';
const props = defineProps({ active: { type: Boolean, default: true } });
const active = computed(() => props.active);
const panelId = 'instrument-km003c-' + useId();
// ==================== 状态 ====================

// 多客户端参数同步 (共享前端架构): 其他用户改动本页表单后实时跟随回填

const {
  running, connected, controlsDisabled, requestPending, requestError, connectPd, disconnectPd,
  manualOperation, manualBusy, canCancel, cancelPending, operationError, cancelOperation, capabilities, capabilityReasons,
  readCapabilities,
  avsPDOS, selectedAVSPos, avsMV, avsMA, avsMin, avsMax, avsMaxMA, onAVSSelect, applyAVS,
  pdos,
  negotiating,
  negotiateStatus,
  negotiateStatusColor,
  selectedPPSPos,
  sliderMV,
  sliderMin,
  sliderMax,
  curMA,
  voltSlider,
  negotiate,
  readPDO,
  onPPSSelect,
  onSliderInput,
  applyVoltage,
  applyFixed,
  resetPD,
  logEl,
  logEntries,
  emBadge,
  emBadgeClass,
  maxPowerText,
  fixedPDOS,
  ppsPDOS,
  outVoltText,
  outCurText,
  outPwrText,
  contractCurText,
  pdoTypeClass,
  refreshStatus,
  protocol,
  protocolSwitching,
  protocolOptions,
  qcSelectedVoltage,
  qc3Voltage,
  qc3Step,
  qcBusy,
  ufcsPdoList,
  ufcsTotalPower,
  ufcsPos,
  ufcsVolt,
  ufcsCur,
  ufcsBusy,
  fcpSelectedVoltage,
  fcpBusy,
  afcSelectedVoltage,
  afcBusy,
  scpVolt,
  scpCur,
  scpBusy,
  detecting,
  detectResult,
  switchProtocol,
  qcRequest,
  qc3Set,
  qc3Inc,
  qc3Dec,
  ufcsGetPdo,
  selectUfcsPdo,
  ufcsRequest,
  fcpAfcRequest,
  scpRequest,
  detectProtocols
} = useKm003cWorkbench(active);
const operationStateText = computed(() => ({ idle: '仪表空闲', running: '仪表操作进行中', stopping: '正在停止，等待仪表退出并确认复位', completed: '仪表操作已完成', cancelled: '仪表操作已取消', failed: '仪表操作失败' })[manualOperation.value?.state] || '正在确认仪表操作状态');
</script>

<style scoped>
.pd-test-mode { min-width: 0; scroll-margin-top: 20px; }
.protocol-content { border: 0; margin: 0; padding: 0; min-width: 0; }
.connection-line, .connection-title { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.connection-line { justify-content: space-between; margin-bottom: 16px; }
.connection-title strong { font-size: 14px; line-height: 22px; font-weight: 600; }
.connection-state { color: var(--text-secondary); font-size: 13px; line-height: 20px; }
.connection-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-muted); }
.connection-dot.on { background: var(--success); }
.operation-error { color: var(--danger); border: 1px solid var(--danger); background: var(--danger-bg); padding: 10px 12px; border-radius: var(--radius-control); margin-bottom: 12px; font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; }
.operation-line { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; margin: 12px 0; color: var(--text-secondary); font-size: 13px; line-height: 20px; }
.pd-locked-warn { background: var(--warning-bg); border: 1px solid var(--border-default); color: var(--warning); border-radius: var(--radius-control); padding: 10px 14px; margin-bottom: 12px; font-size: 13px; line-height: 1.6; }
.pd-locked-panel { border: 1px solid var(--border-default); border-radius: var(--radius-card); padding: 24px; text-align: center; background: var(--bg-card); }
.pd-locked-title { font-size: 16px; line-height: 24px; font-weight: 600; margin-bottom: 12px; }
.pd-locked-panel p { color: var(--text-secondary); font-size: 13px; line-height: 1.6; margin: 6px 0; }
.toolbar { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 16px; padding: 12px; background: var(--bg-elevated); border-radius: var(--radius-control); border: 1px solid var(--border-default); }
.toolbar-left, .toolbar-right { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; min-width: 0; }
.title { font-size: 14px; line-height: 22px; font-weight: 600; color: var(--text-primary); }
.em-badge { font-size: 13px; line-height: 20px; padding: 2px 8px; border-radius: var(--radius-control); border: 1px solid; }
.badge-epr { color: var(--success); border-color: var(--success); }
.badge-spr { color: var(--info); border-color: var(--info); }
.main-layout { display: grid; grid-template-columns: minmax(0, 1fr) minmax(220px, 300px); gap: 16px; }
.left-panel, .right-panel { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.section-card { min-width: 0; background: var(--bg-card); border-radius: var(--radius-card); border: 1px solid var(--border-default); overflow: hidden; }
.section-title { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px; font-size: 13px; line-height: 20px; font-weight: 600; color: var(--text-primary); padding: 14px 16px 0; }
.max-power-text { color: var(--text-secondary); font-size: 13px; font-weight: 400; }
.section-body { padding: 12px 16px 16px; }
.btn-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.negotiate-status { font-size: 13px; line-height: 1.6; margin-top: 10px; overflow-wrap: anywhere; }
.pd-test-mode .btn { min-height: var(--control-height); padding: 5px 12px; border: 1px solid transparent; border-radius: var(--radius-control); font-size: 13px; line-height: 20px; font-weight: 500; max-width: 100%; white-space: normal; }
.pd-test-mode .btn-blue, .pd-test-mode .btn-cyan { background: var(--button-primary); color: #fff; }
.pd-test-mode .btn-blue:hover:not(:disabled), .pd-test-mode .btn-cyan:hover:not(:disabled) { background: var(--button-primary-hover); }
.pd-test-mode .btn-red { background: var(--button-danger); color: #fff; }
.pd-test-mode .btn-red:hover:not(:disabled) { background: var(--button-danger-hover); }
.pd-test-mode .btn-green { background: var(--button-success); color: #fff; }
.pd-test-mode .btn-green:hover:not(:disabled) { background: var(--button-success-hover); }
.pd-test-mode .btn-gray, .pd-test-mode .btn-orange { background: var(--bg-elevated); color: var(--text-secondary); border-color: var(--border-default); }
.pd-test-mode .btn-gray:hover:not(:disabled), .pd-test-mode .btn-orange:hover:not(:disabled) { background: var(--accent-bg); color: var(--text-primary); border-color: var(--border-primary); }
.pd-test-mode .btn-purple { background: var(--button-primary); color: #fff; }
.pd-test-mode .btn-purple:hover:not(:disabled) { background: var(--button-primary-hover); }
.pdo-empty { font-size: 13px; line-height: 1.6; color: var(--text-secondary); padding: 8px 0; }
.pdo-list { display: flex; flex-direction: column; gap: 4px; }
.pdo-item { font-size: 13px; font-family: var(--font-mono); color: var(--text-secondary); display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 5px 0; }
.pdo-pos { color: var(--accent); font-weight: 600; min-width: 30px; }
.pdo-type { font-size: 12px; line-height: 20px; padding: 1px 6px; border-radius: var(--radius-control); font-weight: 500; }
.type-fixed, .type-avs { background: var(--info-bg); color: var(--info); }
.type-epr { background: var(--success-bg); color: var(--success); }
.type-pps { background: var(--warning-bg); color: var(--warning); }
.pdo-range { color: var(--text-primary); overflow-wrap: anywhere; }
.pdo-btn-grid, .qc-volt-group { display: flex; flex-wrap: wrap; gap: 8px; }
.pdo-volt-btn, .qc-volt-btn { box-sizing: border-box; min-height: var(--control-height); max-width: 100%; background: var(--bg-elevated); color: var(--info); border: 1px solid var(--border-default); padding: 5px 12px; font-size: 13px; line-height: 20px; border-radius: var(--radius-control); cursor: pointer; font-family: var(--font-mono); transition: background var(--dur-fast), border-color var(--dur-fast); }
.pdo-volt-btn:hover:not(:disabled), .qc-volt-btn:hover:not(:disabled) { background: var(--accent-bg); border-color: var(--border-primary); }
.qc-volt-btn.active { background: var(--button-primary); color: #fff; border-color: var(--button-primary); }
.form-line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 12px; min-width: 0; }
.form-line:last-child { margin-bottom: 0; }
.form-label { font-size: 13px; line-height: 20px; color: var(--text-secondary); min-width: 65px; }
.pps-select, .cur-input { box-sizing: border-box; min-height: var(--control-height); height: var(--control-height); min-width: 0; max-width: 100%; font-size: 13px; line-height: 20px; padding: 5px 8px; background: var(--bg-input); color: var(--text-primary); border: 1px solid var(--border-default); border-radius: var(--radius-control); outline: none; }
.pps-select { flex: 1; font-family: var(--font-sans); }
.cur-input { width: 80px; font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
.avs-input { width: 100px; }
.volt-slider { flex: 1; min-width: 100px; accent-color: var(--accent); cursor: pointer; }
.volt-label { font-size: 14px; line-height: 22px; color: var(--accent); font-weight: 600; min-width: 80px; text-align: right; font-family: var(--font-mono); }
.cur-unit, .slider-hint { font-size: 13px; line-height: 20px; color: var(--text-secondary); }
.output-display { display: flex; flex-direction: column; gap: 16px; }
.output-item { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 6px 12px; min-width: 0; }
.output-label { font-size: 13px; line-height: 20px; color: var(--text-secondary); }
.output-value { font-size: 22px; line-height: 30px; font-weight: 600; font-family: var(--font-mono); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.output-value.volt { color: var(--danger); }
.output-value.cur { color: var(--success); }
.output-value.pwr { color: var(--accent); }
.log-card { flex: 1; }
.log-panel { font-size: 13px; font-family: var(--font-mono); max-height: 350px; min-height: 120px; overflow-y: auto; background: var(--bg-input); padding: 12px; border-radius: var(--radius-control); border: 1px solid var(--border-default); }
.log-entry { line-height: 1.7; overflow-wrap: anywhere; }
.log-time { color: var(--text-muted); }
.log-msg, .log-empty { color: var(--text-secondary); }
.protocol-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin-bottom: 16px; padding: 4px; background: var(--bg-elevated); border-radius: var(--radius-control); border: 1px solid var(--border-default); }
.proto-tab { flex: 0 0 auto; min-height: var(--control-height); padding: 5px 10px; font-size: 13px; line-height: 20px; font-weight: 500; border: 1px solid transparent; border-radius: var(--radius-control); font-family: var(--font-sans); cursor: pointer; background: transparent; color: var(--text-secondary); transition: background var(--dur-fast), color var(--dur-fast); }
.proto-tab:hover:not(:disabled) { color: var(--text-primary); background: var(--accent-bg); }
.proto-tab.active { background: var(--button-primary); color: #fff; }
.proto-switching { font-size: 13px; line-height: 20px; color: var(--warning); padding: 0 8px; }
.ufcs-pdo-list { display: flex; flex-direction: column; gap: 8px; }
.ufcs-pdo-card { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; width: 100%; min-height: var(--control-height); padding: 8px 12px; border-radius: var(--radius-control); cursor: pointer; font-size: 13px; line-height: 20px; font-family: var(--font-mono); color: var(--text-secondary); text-align: left; background: var(--bg-input); border: 1px solid var(--border-default); transition: background var(--dur-fast), border-color var(--dur-fast); }
.ufcs-pdo-card:hover:not(:disabled) { background: var(--accent-bg); color: var(--text-primary); border-color: var(--border-primary); }
.ufcs-pdo-card.active { background: var(--accent-bg); color: var(--text-primary); border-color: var(--accent); }
.ufcs-pdo-pos { font-weight: 600; color: var(--accent); min-width: 30px; }
.ufcs-pdo-volt { color: var(--info); }
.ufcs-pdo-cur { color: var(--success); }
.ufcs-pdo-pow { color: var(--text-secondary); font-size: 13px; }
.detect-btn { flex-shrink: 0; margin-left: auto; }
.detect-result { margin-top: 8px; padding: 12px; background: var(--bg-input); border-radius: var(--radius-control); width: 100%; }
.detect-result-title { font-size: 13px; line-height: 20px; margin-bottom: 8px; color: var(--text-secondary); }
.detect-protocols { display: flex; flex-wrap: wrap; gap: 8px; }
.detect-proto-badge { padding: 2px 8px; border-radius: var(--radius-control); font-size: 13px; line-height: 20px; font-weight: 500; border: 1px solid var(--border-default); }
.detect-proto-badge.supported { background: var(--success-bg); color: var(--success); border-color: var(--success); }
.detect-proto-badge.unsupported { background: var(--bg-elevated); color: var(--text-secondary); }
.hint-text { font-size: 13px; line-height: 1.6; color: var(--text-secondary); margin: 10px 0 0; }
.proto-tab:disabled, .qc-volt-btn:disabled, .pdo-volt-btn:disabled, .pps-select:disabled, .cur-input:disabled, .volt-slider:disabled, .ufcs-pdo-card:disabled { opacity: .45; cursor: not-allowed; }
.pd-test-mode button:focus-visible, .pps-select:focus-visible, .cur-input:focus-visible, .volt-slider:focus-visible, .log-panel:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
@media (max-width: 900px) { .main-layout { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 480px) {
  .toolbar { padding: 12px; gap: 10px; }
  .toolbar-right { width: 100%; }
  .connection-line { align-items: flex-start; }
  .connection-title { gap: 8px; }
  .section-title { padding: 12px 12px 0; }
  .section-body { padding: 12px; }
  .detect-btn { margin-left: 0; }
  .pps-select { flex-basis: 100%; }
  .output-value { font-size: 20px; }
}
</style>
