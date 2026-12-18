<template>
  <div class="waveform-test test-page">
    <div class="page-header">
      <h1>{{ cfg.title }}</h1>
    </div>

    <fieldset class="parameter-fields" :disabled="running || viewingHistory">

    <!-- AC 电压/频率组 -->
    <div v-if="cfg.hasAcGroups && !isSingleVFTest" class="card">
      <h2 class="card-title">AC Source — 6组电压/频率配置</h2>
      <div class="vf-groups">
        <div v-for="(g, i) in vfGroups" :key="i" class="form-row vf-row">
          <label class="chk-label vf-label">
            <input type="checkbox" v-model="g.enabled" @change="saveConfig"> 第{{ i + 1 }}组
          </label>
          <input v-model.number="g.v" type="number" placeholder="V" min="0" max="300" class="w-70" :aria-label="`第${i + 1}组 AC 电压 (V)`" @change="saveConfig">
          <span class="unit">V</span>
          <input v-model.number="g.f" type="number" placeholder="Hz" min="45" max="65" class="w-55" :aria-label="`第${i + 1}组 AC 频率 (Hz)`" @change="saveConfig">
          <span class="unit">Hz</span>
        </div>
      </div>
    </div>

    <!-- 单组AC (短路/VDS测试) -->
    <div v-else-if="isSingleVFTest" class="card">
      <h2 class="card-title">AC Source — 固定测试组</h2>
      <div class="fixed-ac-list">
        <span class="badge-info">264V / 50Hz</span>
      </div>
    </div>

    <!-- 固定AC组 (ZVS/CS) -->
    <div v-else-if="cfg.fixedAcGroups" class="card">
      <h2 class="card-title">AC Source — 固定测试组</h2>
      <div class="fixed-ac-list">
        <span v-for="(g, i) in cfg.fixedAcGroups" :key="i" class="badge-info">
          {{ g[0] }}V / {{ g[1] }}Hz{{ g[2] ? ' (' + g[2] + ')' : '' }}
        </span>
      </div>
    </div>

    <!-- OCP 测试模式 (适配器/快充) -->
    <div v-if="cfg.configKey === 'ocp'" class="card">
      <h2 class="card-title">测试模式</h2>
      <div class="form-row">
        <div role="group" aria-label="电子负载测试模式" class="mode-group">
          <button type="button" :aria-pressed="testMode === 'adapter'" :class="['mode-btn', testMode === 'adapter' && 'active']" @click="testMode = 'adapter'; saveConfig()">适配器模式</button>
          <button type="button" :aria-pressed="testMode === 'pd'" :class="['mode-btn', testMode === 'pd' && 'active']" @click="testMode = 'pd'; saveConfig()">快充模式</button>
        </div>
      </div>
      <div v-if="testMode === 'pd'" class="form-row" style="margin-top: 6px;">
        <label>快充协议:</label>
        <select aria-label="快充协议" v-model="fastChargeProtocol" class="w-80" @change="saveConfig">
          <option value="pd">PD模式</option>
          <option value="qc">QC模式</option>
          <option value="ufcs">UFCS模式</option>
        </select>
      </div>
    </div>

    <!-- OCP 适配器模式: 额定电流 -->
    <div v-if="cfg.configKey === 'ocp' && testMode === 'adapter'" class="card">
      <h2 class="card-title">适配器模式 - 额定电流</h2>
      <div class="form-row">
        <label>额定电流</label>
        <input aria-label="额定电流 (A)" v-model.number="ratedCurrent" type="number" step="0.1" min="0.1" class="w-70" @change="saveConfig">
        <span class="unit">A</span>
      </div>
    </div>

    <!-- OCP 快充模式 (PD): 每档额定电流表 -->
    <div v-if="cfg.configKey === 'ocp' && testMode === 'pd' && fastChargeProtocol === 'pd'" class="card">
      <h2 class="card-title">PD 额定电流表 (KM003C)</h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>额定功率:</label>
        <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" class="w-80" @change="autoFillOcpPower">
          <option :value="0">自定义</option>
          <option :value="18">18W</option>
          <option :value="20">20W</option>
          <option :value="30">30W</option>
          <option :value="33">33W</option>
          <option :value="45">45W</option>
          <option :value="60">60W</option>
          <option :value="65">65W</option>
          <option :value="100">100W</option>
          <option :value="140">140W</option>
          <option :value="180">180W</option>
          <option :value="240">240W</option>
        </select>
      </div>
      <div class="form-row" v-for="(row, i) in ocpPdRows" :key="i" :class="{ 'pd-row-disabled': !row.checked }">
        <label class="chk-label" style="width:84px;">
          <input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="saveConfig"> {{ row.v }}V
        </label>
        <label>额定电流</label>
        <input :aria-label="`${row.v}V 额定电流 (A)`" v-model.number="row.rated" type="number" step="0.1" min="0.1" class="w-70" @change="saveConfig">
        <span class="unit">A</span>
        <span class="hint">起始 {{ row.rated }}A</span>
      </div>
    </div>

    <!-- OCP 快充模式 (QC 2.0): 每档额定电流表 -->
    <div v-if="cfg.configKey === 'ocp' && testMode === 'pd' && fastChargeProtocol === 'qc'" class="card">
      <h2 class="card-title">QC 2.0 额定电流表 (KM003C)</h2>
      <div class="form-row" style="margin-bottom:6px;">
        <label>额定功率:</label>
        <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" class="w-80" @change="autoFillOcpQcPower">
          <option :value="0">自定义</option>
          <option :value="18">18W</option>
          <option :value="20">20W</option>
          <option :value="30">30W</option>
          <option :value="33">33W</option>
          <option :value="45">45W</option>
          <option :value="60">60W</option>
          <option :value="65">65W</option>
          <option :value="100">100W</option>
          <option :value="140">140W</option>
          <option :value="180">180W</option>
          <option :value="240">240W</option>
        </select>
      </div>
      <div class="form-row" v-for="(row, i) in ocpQcRows" :key="i" :class="{ 'pd-row-disabled': !row.checked }">
        <label class="chk-label" style="width:84px;">
          <input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="saveConfig"> {{ row.v }}V
        </label>
        <label>额定电流</label>
        <input :aria-label="`${row.v}V 额定电流 (A)`" v-model.number="row.rated" type="number" step="0.1" min="0.1" class="w-70" @change="saveConfig">
        <span class="unit">A</span>
        <span class="hint">起始 {{ row.rated }}A</span>
      </div>
    </div>

    <!-- OCP 快充模式 (UFCS): 电压 + 额定电流 -->
    <div v-if="cfg.configKey === 'ocp' && testMode === 'pd' && fastChargeProtocol === 'ufcs'" class="card">
      <h2 class="card-title">UFCS 电压 / 额定电流 (KM003C)</h2>
      <div class="form-row">
        <label>UFCS电压</label>
        <input aria-label="UFCS 电压 (mV)" v-model.number="ufcsVoltage" type="number" step="100" min="3000" max="20000" class="w-80" @change="saveConfig">
        <span class="unit">mV</span>
        <label>额定电流</label>
        <input aria-label="UFCS 额定电流 (A)" v-model.number="ufcsRated" type="number" step="0.1" min="0.1" class="w-70" @change="saveConfig">
        <span class="unit">A</span>
      </div>
    </div>

    <!-- 负载点配置 -->
    <div v-if="cfg.hasLoadPoints" class="card">
      <h2 class="card-title">负载点配置</h2>
      <div class="form-row">
        <label>额定电流</label>
        <input aria-label="额定电流 (A)" v-model.number="ratedCurrent" type="number" step="0.5" min="0.1" class="w-70" @change="saveConfig">
        <span class="unit">A</span>
        <span v-if="testType === 'cs'">仅满载</span>
        <template v-else>
          <label class="chk-label">
            <input type="checkbox" v-model="loadPointEmpty" @change="saveConfig"> 空载
          </label>
          <label class="chk-label">
            <input type="checkbox" v-model="loadPointFull" @change="saveConfig"> 满载
          </label>
        </template>
      </div>
    </div>

    <!-- PD模式 (非OCP: 短路/Vds/ZVS/CS 仍用复选框式协议诱骗) -->
    <div v-if="cfg.configKey !== 'ocp'" class="card">
      <h2 class="card-title">协议诱骗模式</h2>
      <div class="form-row">
        <label class="chk-label">
          <input type="checkbox" v-model="usePd" @change="saveConfig"> 启用协议诱骗
        </label>
      </div>
      <div v-if="usePd" class="form-row">
        <label>PD电压</label>
        <label v-for="pdv in pdVoltages" :key="pdv.v" class="chk-label">
          <input type="checkbox" v-model="pdv.checked" @change="saveConfig"> {{ pdv.v }}V
        </label>
      </div>
    </div>

    <!-- 示波器参数 (原边/副边Vds 固定 CH4: 原边 500x差分/200Vdiv, 副边 10x/20Vdiv, 前端不可设置, 由后端自动处理) -->
    <div v-if="cfg.hasScope && testType !== 'vds-primary' && testType !== 'vds-secondary'" class="card">
      <h2 class="card-title">示波器参数</h2>
      <div class="form-row">
        <label>通道</label>
        <select aria-label="示波器通道" v-model.number="scopeChannel" class="w-80" :disabled="testType === 'vds-primary'" @change="saveConfig">
          <option :value="1">CH1</option>
          <option :value="2">CH2</option>
          <option :value="3">CH3</option>
          <option :value="4">CH4</option>
        </select>
        <label>耦合</label>
        <select aria-label="示波器耦合方式" v-model="scopeCoupling" class="w-80" @change="saveConfig">
          <option value="AC">AC</option>
          <option value="DC">DC</option>
        </select>
        <label>带宽</label>
        <select aria-label="示波器带宽" v-model="scopeBandwidth" class="w-80" @change="saveConfig">
          <option value="20M">20M</option>
          <option value="FULL">FULL</option>
        </select>
      </div>
      <div class="form-row">
        <label>档位(V/div)</label>
        <input aria-label="示波器垂直档位 (V/div)" v-model.number="scopeScale" type="number" step="0.001" min="0.001" class="w-70" @change="saveConfig">
        <label v-if="isVdsTest">衰减</label>
        <select aria-label="探头衰减倍数" v-if="isVdsTest" v-model.number="scopeAttn" class="w-80" @change="saveConfig">
          <option :value="100">100x</option>
          <option :value="10">10x</option>
          <option :value="1">1x</option>
        </select>
        <label>时基(s/div)</label>
        <select aria-label="示波器时基 (s/div)" v-model.number="scopeTimebase" class="w-80" @change="saveConfig">
          <option :value="0.0005">0.5ms</option>
          <option :value="0.001">1ms</option>
          <option :value="0.002">2ms</option>
          <option :value="0.005">5ms</option>
          <option :value="0.01">10ms</option>
          <option :value="0.02">20ms</option>
        </select>
        <label>触发</label>
        <select aria-label="示波器触发模式" v-model="scopeTrigger" class="w-80" @change="saveConfig">
          <option value="AUTO">AUTO</option>
          <option value="NORM">NORM</option>
          <option value="SINGLE">SINGLE</option>
        </select>
        <span v-if="testType === 'cs'">CH{{ scopeChannel }} · 0 V · MAX</span>
      </div>
    </div>

    <!-- 短路测试双通道示波器参数 -->
    <div v-if="cfg.hasShortScope" class="card">
      <h2 class="card-title">双通道示波器参数</h2>
      <div class="form-row">
        <label>VOUT通道</label>
        <select aria-label="Vout 测量通道" v-model.number="shortScopeCh1" class="w-80" @change="saveConfig">
          <option :value="1">CH1</option>
          <option :value="2">CH2</option>
          <option :value="3">CH3</option>
          <option :value="4">CH4</option>
        </select>
        <label>档位(V/div)</label>
        <input aria-label="Vout 垂直档位 (V/div)" v-model.number="shortScopeCh1Scale" type="number" step="0.1" min="0.001" class="w-70" @change="saveConfig">
        <label>耦合</label>
        <select aria-label="Vout 通道耦合方式" v-model="shortScopeCh1Coupling" class="w-80" @change="saveConfig">
          <option value="DC">DC</option>
          <option value="AC">AC</option>
        </select>
        <label>带宽</label>
        <select aria-label="Vout 通道带宽" v-model="shortScopeCh1Bandwidth" class="w-80" @change="saveConfig">
          <option value="20M">20M</option>
          <option value="FULL">FULL</option>
        </select>
      </div>
      <div class="form-row">
        <label>Vds通道</label>
        <select aria-label="Vds 测量通道" v-model.number="shortScopeCh2" class="w-80" @change="saveConfig">
          <option :value="1">CH1</option>
          <option :value="2">CH2</option>
          <option :value="3">CH3</option>
          <option :value="4">CH4</option>
        </select>
        <label>档位(V/div)</label>
        <input aria-label="Vds 垂直档位 (V/div)" v-model.number="shortScopeCh2Scale" type="number" step="0.1" min="0.001" class="w-70" @change="saveConfig">
        <label>耦合</label>
        <select aria-label="Vds 通道耦合方式" v-model="shortScopeCh2Coupling" class="w-80" @change="saveConfig">
          <option value="DC">DC</option>
          <option value="AC">AC</option>
        </select>
        <label>带宽</label>
        <select aria-label="Vds 通道带宽" v-model="shortScopeCh2Bandwidth" class="w-80" @change="saveConfig">
          <option value="20M">20M</option>
          <option value="FULL">FULL</option>
        </select>
      </div>
      <div class="form-row">
        <label>时基(s/div)</label>
        <select aria-label="短路测试时基 (s/div)" v-model.number="shortScopeTimebase" class="w-80" @change="saveConfig">
          <option :value="0.0001">100us</option>
          <option :value="0.001">1ms</option>
          <option :value="0.01">10ms</option>
          <option :value="0.1">100ms</option>
          <option :value="0.4">400ms</option>
        </select>
        <label>触发源</label>
        <select aria-label="短路测试触发源" v-model.number="shortScopeTriggerSource" class="w-80" @change="saveConfig">
          <option :value="1">CH1</option>
          <option :value="2">CH2</option>
          <option :value="3">CH3</option>
          <option :value="4">CH4</option>
        </select>
        <label>触发边沿</label>
        <select aria-label="短路测试触发边沿" v-model="shortScopeTriggerEdge" class="w-80" @change="saveConfig">
          <option value="FALL">下降沿</option>
          <option value="RISE">上升沿</option>
        </select>
        <label>触发阈值(V)</label>
        <input aria-label="短路测试触发电平 (V)" v-model.number="shortScopeTriggerLevel" type="number" step="0.1" class="w-70" @change="saveConfig">
      </div>
    </div>

    <!-- 通用参数 -->
    <div v-if="cfg.configKey !== 'ocp'" class="card">
      <h2 class="card-title">通用参数</h2>
      <div class="form-row">
        <label>稳定时间</label>
        <input aria-label="稳定时间 (s)" v-model.number="settleTime" type="number" step="0.5" min="0.5" max="30" class="w-70" @change="saveConfig">
        <span class="unit">s</span>
        <label v-if="cfg.hasScreenshot" class="chk-label">
          <input type="checkbox" v-model="screenshotEnabled" @change="saveConfig"> 保存截图
        </label>
      </div>
    </div>

    </fieldset>
    <!-- 测试控制 -->
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="running || viewingHistory" @click="startTest">▶ 开始{{ cfg.title }}</button>
        <button class="btn btn-red btn-stop" :disabled="!canStop" @click="stopTest">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting" @click="exportXlsx">导出XLSX</button>
        <button v-if="cfg.configKey !== 'ocp'" class="btn btn-green btn-sm" :disabled="!records.length" @click="exportCsv">导出CSV</button>
        <button v-if="cfg.configKey !== 'ocp'" class="btn btn-gray btn-sm" :disabled="running || viewingHistory || !records.length" @click="clearAll">清空</button>
      </div>
      <div class="controls-right">
        <span v-if="testDuration" class="test-timer">⏱ {{ testDuration }}</span>
        <TestBackups :type="backupType" :label="cfg.title" :running="running" @load="loadBackupRecords" @clear="restoreBackupRecords" />
      </div>
    </div>

    <!-- 示波器实时画面 -->
    <ScopeStream v-if="cfg.hasScreenshot || cfg.hasScope" />

    <!-- 状态栏 -->
    <div v-if="statusMsg" class="status-bar" role="status" aria-live="polite">{{ cfg.configKey === 'ocp' ? String(statusMsg).split('KM003C可能重启').join('输出电压异常跳变（原因未确认）') : statusMsg }}</div>
    <div v-if="running && progress.total" class="status-bar">工况进度 {{ progress.current }} / {{ progress.total }}；停止后等待仪器清理完成。</div>
    <div v-if="running && (progress.phase || progress.scan_phase || progress.quality)" class="status-bar"><MeasurementDetails :record="progress" :ocp-presentation="cfg.configKey === 'ocp'" /></div>

    <!-- 统计 -->
    <div class="stats-panel">
      <div class="stat-item">
        <div class="stat-label">点数</div>
        <div class="stat-value cnt">{{ records.length }}</div>
      </div>
      <div v-if="cfg.configKey === 'ocp'" class="stat-item"><div class="stat-label">已独立确认</div><div class="stat-value">{{ summary.confirmed }}</div></div>
      <div class="stat-item"><div class="stat-label">异常 / 待复核</div><div class="stat-value">{{ summary.failed }} / {{ summary.warning }}</div></div>
      <div class="stat-item"><div class="stat-label">累计测量耗时</div><div class="stat-value">{{ formatMeasurement(summary.duration, 1, 's') }}</div></div>
    </div>

    <!-- 数据表格 -->
    <div class="card">
      <h2 class="card-title">测试记录 <span class="record-count">共 {{ filteredRecords.length }} / {{ records.length }} 条</span></h2>
      <div class="record-filters">
        <input v-model="recordSearch" type="search" placeholder="搜索档位、时间或失败原因" aria-label="搜索测试记录">
        <select v-model="qualityFilter" aria-label="筛选记录质量"><option value="all">全部质量</option><option value="failed">异常</option><option value="warning">待复核</option><option value="ok">有效</option><option value="unknown">未标记</option></select>
      </div>
      <div :aria-label="cfg.title + '测试记录'" role="region" tabindex="0" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col" v-for="col in cfg.columns" :key="col.key">{{ col.label }}</th>
              <th scope="col">质量</th><th scope="col">失败原因 / 测量详情</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="({ record: r, ordinal, sourceIndex }) in pagedRows" :key="`${sourceIndex}-${r.n}`">
              <td v-for="col in cfg.columns" :key="col.key">
                <template v-if="col.key === 'n'">{{ ordinal }}</template>
                <template v-else-if="col.type === 'screenshot'">
                  <button v-if="!['empty', 'disabled'].includes(screenshotRecordState(r).status)" class="thumb-cell screenshot-button" type="button" :aria-label="`查看截图 ${ordinal}`" @click="openScreenshot(r)">
                    <ScreenshotImage :src="screenshotRecordState(r).source" :status="screenshotRecordState(r).status" :error="screenshotRecordState(r).error" />
                  </button>
                  <span v-else class="no-screenshot">{{ screenshotStatusLabel(screenshotRecordState(r).status) }}</span>
                </template>
                <template v-else-if="col.type === 'badge'">
                  <span :class="r[col.key] === true ? 'badge-ok' : 'badge-warn'">
                    {{ r[col.key] === true ? col.trueText : r[col.key] === false ? col.falseText : '--' }}
                  </span>
                </template>
                <template v-else>
                  {{ col.format ? col.format(r) : (r[col.key] != null ? r[col.key] : '--') }}
                </template>
              </td>
              <td><span class="quality-badge" :class="measurementQuality(r).level">{{ measurementQuality(r).label }}</span></td>
              <td><MeasurementDetails :record="r" :ocp-presentation="cfg.configKey === 'ocp'" /></td>
            </tr>
          </tbody>
          <tbody v-if="pagedRecords.length === 0">
            <tr><td :colspan="cfg.columns.length + 2" class="empty-row">
              <div aria-hidden="true" class="empty-icon">📋</div>
              <div>{{ records.length ? '没有符合筛选条件的记录' : '暂无' + cfg.title + '数据' }}</div>
            </td></tr>
          </tbody>
        </table>
      </div>
      <!-- 分页 -->
      <div v-if="filteredRecords.length > pageSize" class="pagination">
        <button class="btn btn-gray btn-sm" :disabled="currentPage <= 1" @click="currentPage--">上一页</button>
        <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
        <button class="btn btn-gray btn-sm" :disabled="currentPage >= totalPages" @click="currentPage++">下一页</button>
      </div>
    </div>

    <!-- 截图放大弹窗 -->
    <div v-if="screenshotModal.show" class="screenshot-modal" @click="closeScreenshot" @keydown.esc.stop.prevent="closeScreenshot">
      <div ref="screenshotDialog" class="modal-content" role="dialog" aria-modal="true" :aria-label="cfg.title + '截图'" tabindex="-1" @click.stop>
        <div class="modal-header">
          <span>截图 · 记录 ID #{{ screenshotModal.record?.n }} — {{ screenshotModal.record?.ac_v }}V / {{ screenshotModal.record?.ac_f }}Hz</span>
          <button class="modal-close" type="button" aria-label="关闭截图" @click="closeScreenshot">✕</button>
        </div>
        <div class="modal-body">
          <div class="screenshot-path">路径: {{ screenshotModal.record?.screenshot }}</div>
          <div class="screenshot-preview">
            <ScreenshotImage :src="screenshotUrl" :status="screenshotRecordState(screenshotModal.record || {}).status" :error="screenshotRecordState(screenshotModal.record || {}).error" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import ScreenshotImage from '../components/ScreenshotImage.vue'
import { useDialogFocus } from '../composables/useDialogFocus.js'
import { createWaveformScreenshot } from '../features/tests/waveform/screenshot.js'

import { buildWaveformRequest, OCP_SETTING_FIELDS, ocpProtocolThreshold } from '../features/tests/waveform/request.js'
import { waveformSummary, measurementQuality, measurementReasons, formatMeasurement } from '../features/tests/waveform/model.js'
import { createWaveformExport } from '../features/tests/waveform/export.js'
import { screenshotRecordState, screenshotStatusLabel } from '../features/screenshots/recordState.js'
import { createScreenshotRecordSync } from '../features/screenshots/recordSync.js'
import MeasurementDetails from '../components/MeasurementDetails.vue'

import { createWaveformTestForm } from '../features/tests/waveform/form.js'

import { createParameterStorage } from '../features/tests/parameterStorage.js'

import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { WAVEFORM_DEFINITIONS } from '../features/tests/waveformDefinitions.js'
import { getTestDefinition } from '../features/tests/registry.js'
import { useTestRecords } from '../features/tests/useTestRecords.js'
import { useTestExport } from '../features/tests/useTestExport.js'
import { orderedRecordRows } from '../features/tests/recordOrder.js'

import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'

import { PD_POWER_PROFILES } from '../utils/testConstants'
import { restoreProtocolRatedPowers } from '../utils/protocolPower.js'
import { useTestStore } from '../stores/test.js'
import { useToast } from '../composables/useToast'
import { useConfirm } from '../composables/useConfirm'

import { useUISync } from '../composables/useUISync'


import ScopeStream from '../components/ScopeStream.vue'
import TestBackups from '../components/TestBackups.vue'
import '../styles/test-common.css'

defineOptions({ name: 'WaveformTest' })

const testStore = useTestStore()
const route = useRoute()
const { showToast } = useToast()
const { confirm } = useConfirm()
let pageDisposed = false, liveRevision = 0, screenshotSource = 0
const viewingHistory = ref(false)

// ==================== 工具函数 ====================

// ==================== 测试类型配置 ====================
const TEST_CONFIG = WAVEFORM_DEFINITIONS

// ==================== 当前测试类型 ====================
// App caches one instance per named route. Keep that instance's configuration
// and delayed saves bound to its own type while another route is active.
const testType = ref(route.meta.testType || '')
const cfg = computed(() => ({ ...getTestDefinition(testType.value), ...(TEST_CONFIG[testType.value] || TEST_CONFIG.ocp) }))
// ==================== 修复158: 历史备份 (归档键对齐后端 _ARCHIVE_MAP type_label) ====================
const backupType = computed(() => getTestDefinition(testType.value).backupType)
const isSingleVFTest = computed(() => ['short', 'vds-primary', 'vds-secondary'].includes(testType.value))
const isVdsTest = computed(() => ['vds-primary', 'vds-secondary'].includes(testType.value))

// 请求体参数 → 表单回填 (共享同步/备份回放/备份恢复共用; 备份路径由调用方抑制发布)
// 页面共用 (OCP/短路/Vds/ZVS/CS), 同步内容携带 test_type 区分来源


// 多客户端参数同步 (共享前端架构): 其他用户改动本页表单后实时跟随回填


// 收集当前表单为共享参数 (与启动测试请求体同构, 实时同步给所有用户)


// 表单变更实时发布 (debounce 400ms, 输入中间态不逐键广播)
// 注: watch 需在表单变量声明之后 (见参数定义区末尾)
let wfSyncTimer = null

// ==================== 参数 ====================
const vfGroups = ref([
  { enabled: true, v: 90, f: 60 },
  { enabled: true, v: 115, f: 60 },
  { enabled: true, v: 230, f: 50 },
  { enabled: true, v: 264, f: 50 },
  { enabled: false, v: 100, f: 60 },
  { enabled: false, v: 175, f: 50 },
])
// OCP 测试模式 (适配器/快充) 与每档额定电流表
const testMode = ref('adapter')
const protocolRatedPowers = ref({ pd: 140, qc: 140 })
const pdRatedPower = computed({ get: () => protocolRatedPowers.value[fastChargeProtocol.value === 'qc' ? 'qc' : 'pd'],
  set: value => { protocolRatedPowers.value = { ...protocolRatedPowers.value, [fastChargeProtocol.value === 'qc' ? 'qc' : 'pd']: value } } })
const OCP_PD_VOLTS = [5, 9, 12, 15, 20, 28, 36, 48]
const ocpPdRows = ref(OCP_PD_VOLTS.map(v => ({ v, checked: PD_POWER_PROFILES[140][v] != null, rated: PD_POWER_PROFILES[140][v] ?? 0 })))
// OCP 快充协议 (pd/qc/ufcs)
const fastChargeProtocol = ref('pd')
const OCP_QC_VOLTS = [5, 9, 12, 20]
const ocpQcRows = ref(OCP_QC_VOLTS.map(v => ({ v, checked: true, rated: (v <= 15 ? 3.0 : 5.0) })))
const ufcsVoltage = ref(9000)  // mV
const ufcsRated = ref(3.0)
const ratedCurrent = ref(3.8)  // 现场充电器额定满载电流 (带载5A会触发保护)
const loadPointEmpty = ref(true)
const loadPointFull = ref(true)
const usePd = ref(false)
const pdVoltage = ref(20)
const pdVoltages = ref([
  { v: 5, checked: true },
  { v: 9, checked: true },
  { v: 12, checked: true },
  { v: 15, checked: true },
  { v: 20, checked: true },
  { v: 28, checked: false },
  { v: 36, checked: false },
  { v: 48, checked: false },
])
const scopeChannel = ref(1)
const scopeCoupling = ref('DC')
const scopeBandwidth = ref(testType.value === 'cs' ? '20M' : 'FULL')
const scopeScale = ref(20.0)
// 探头衰减比: 原边500x差分(固定CH4)/副边10x; 等效档位即显示端档位, 直接下发
const scopeAttn = ref(500)
const scopeTimebase = ref(0.01)
const scopeTrigger = ref('AUTO')
const settleTime = ref(2)
// 短路测试双通道示波器
const shortScopeCh1 = ref(1)
const shortScopeCh1Scale = ref(8)
const shortScopeCh1Coupling = ref('DC')
const shortScopeCh1Bandwidth = ref('20M')
const shortScopeCh2 = ref(2)
const shortScopeCh2Scale = ref(8)
const shortScopeCh2Coupling = ref('DC')
const shortScopeCh2Bandwidth = ref('20M')
const shortScopeTimebase = ref(0.4)
const shortScopeTriggerSource = ref(1)
const shortScopeTriggerEdge = ref('FALL')
const shortScopeTriggerLevel = ref(0)
const screenshotEnabled = ref(true)
const ocpSettings = ref(Object.fromEntries(OCP_SETTING_FIELDS.map(field => [field.key, field.default])))
const thresholdAuto = ref(true)
watch([testMode, fastChargeProtocol], () => {
  if (thresholdAuto.value && !_skipBackupPublish && !running.value) ocpSettings.value.ocp_threshold_pct = ocpProtocolThreshold(testMode.value, fastChargeProtocol.value)
}, { flush: 'sync' })

// 表单变更实时发布 (debounce 400ms, 输入中间态不逐键广播)
const form = createWaveformTestForm({ vfGroups, testMode, fastChargeProtocol, usePd, ratedCurrent, ocpPdRows, ocpQcRows, ufcsVoltage, ufcsRated, pdVoltages, loadPointEmpty, loadPointFull, screenshotEnabled, scopeChannel, shortScopeCh1, shortScopeCh1Scale, shortScopeCh1Coupling, shortScopeCh1Bandwidth, shortScopeCh2, shortScopeCh2Scale, shortScopeCh2Coupling, shortScopeCh2Bandwidth, shortScopeTimebase, shortScopeTriggerSource, shortScopeTriggerEdge, shortScopeTriggerLevel, testType, cfg, isSingleVFTest,
  ocpSettings, thresholdAuto, pdRatedPower, protocolRatedPowers, scopeCoupling, scopeBandwidth, scopeScale, scopeAttn, scopeTimebase, scopeTrigger, settleTime })
const { publishParams: publishWaveformParams } = useUISync(cfg.value.type, params => {
  if (!pageDisposed && !viewingHistory.value && !running.value) _applyWaveformParamsLocal(params)
}, { legacyTypes: ['waveform'] })

// 备份回放/恢复回填置 _skipBackupPublish 抑制本次发布 (查看动作不应广播给其他
// 客户端或覆盖共享 UI 状态, 否则会污染正在运行测试的归档参数兜底)
let _skipBackupPublish = false
watch([
  vfGroups, testMode, pdRatedPower, protocolRatedPowers, ocpPdRows, fastChargeProtocol, ocpQcRows,
  ufcsVoltage, ufcsRated, ratedCurrent, usePd, pdVoltage, pdVoltages,
  loadPointEmpty, loadPointFull,
  ocpSettings, screenshotEnabled, scopeChannel, scopeCoupling, scopeBandwidth, scopeScale, scopeAttn, scopeTimebase,
  shortScopeCh1, shortScopeCh1Scale, shortScopeCh1Coupling, shortScopeCh1Bandwidth, shortScopeCh2, shortScopeCh2Scale,
  shortScopeCh2Coupling, shortScopeCh2Bandwidth, shortScopeTimebase, shortScopeTriggerSource, shortScopeTriggerEdge, shortScopeTriggerLevel,
], () => {
  if (pageDisposed) return
  if (_skipBackupPublish) return
  if (viewingHistory.value || running.value) return
  if (wfSyncTimer) clearTimeout(wfSyncTimer)
  wfSyncTimer = setTimeout(() => { wfSyncTimer = null; if (!pageDisposed && !viewingHistory.value && !running.value) publishWaveformParams(collectBackupFormState()) }, 400)
}, { deep: true, flush: 'sync' })

// ==================== 测试状态 ====================
const session = useSingleTestSession(testType.value, { onRecord: addRecord, reload: loadRecords })
const { running, statusMsg, testDuration, canStop, progress } = session

const records = ref([])
const liveRecords = ref([])
const recordState = useTestRecords(testType.value, { records: liveRecords, isActive: () => !pageDisposed, onLoad: rows => {
  liveRecords.value = rows.slice(); if (!viewingHistory.value) records.value = rows.slice()
} })

// 刷新后恢复计时器 (running 状态从后端同步后触发)


// ==================== 表格分页 ====================
const currentPage = ref(1)
const pageSize = ref(10)
const recordSearch = ref(''), qualityFilter = ref('all')
const displayRows = computed(() => orderedRecordRows(records.value, { kind: testType.value }))
const filteredRows = computed(() => {
  const query = recordSearch.value.trim().toLowerCase()
  if (!query && qualityFilter.value === 'all') return displayRows.value
  return displayRows.value.filter(({ record: row, ordinal }) => (qualityFilter.value === 'all' || measurementQuality(row).level === qualityFilter.value)
    && (!query || [ordinal, row.ac_v, row.ac_f, row.pd_v, row.timestamp, ...measurementReasons(row)].join(' ').toLowerCase().includes(query)))
})
const filteredRecords = computed(() => filteredRows.value.map(row => row.record))
const summary = computed(() => waveformSummary(records.value))
const totalPages = computed(() => Math.max(1, Math.ceil(filteredRecords.value.length / pageSize.value)))
const pagedRows = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredRows.value.slice(start, start + pageSize.value)
})
const pagedRecords = computed(() => pagedRows.value.map(row => row.record))
watch([recordSearch, qualityFilter], () => { currentPage.value = 1 })
watch(totalPages, value => { currentPage.value = Math.min(currentPage.value, value) })

// ==================== 截图弹窗 ====================


// ==================== SSE ====================
// 页面级 SSE 已迁移至全局 useSSE 单例 (修复62): 每文档仅 1 个 SSE 连接,
// 消除缓存页面连接累积与多标签页同源 6 连接池占满导致的整站停滞;
// 全局连接由 App.vue 持有, 页面仅订阅事件。

// ==================== 数据处理 ====================
const { openScreenshot, closeScreenshot, screenshotModal, screenshotUrl } = createWaveformScreenshot()
const screenshotDialog = ref(null)
useDialogFocus(() => screenshotModal.value.show, screenshotDialog, { onEscape: closeScreenshot })
const screenshotRecordSync = createScreenshotRecordSync({ screenshotModal, readRecords: () => records.value,
  readTaskId: () => testStore.task.id, readScope: () => screenshotSource, isActive: () => !pageDisposed })

function addRecord(d) {
  if (pageDisposed || !d || d.n == null) return
  const result = recordState.receive(d)
  if (!result.changed) return
  liveRevision++
  if (!viewingHistory.value) records.value = liveRecords.value.slice()
}

// ==================== 测试控制 ====================


// OCP 快充模式: 按额定功率自动填充各档额定电流(可手动编辑)
function autoFillOcpPower() {
  const profile = PD_POWER_PROFILES[pdRatedPower.value]
  if (!profile) { saveConfig(); return }  // 自定义: 不改动
  ocpPdRows.value.forEach(row => {
    if (profile[row.v] != null) {
      row.checked = true
      row.rated = profile[row.v]
    } else {
      row.checked = false
    }
  })
  saveConfig()
}

// OCP QC模式: 按额定功率自动填充各档额定电流(可手动编辑); QC 仅 5/9/12/20V
function autoFillOcpQcPower() {
  const profile = PD_POWER_PROFILES[pdRatedPower.value]
  if (!profile) { saveConfig(); return }  // 自定义: 不改动
  ocpQcRows.value.forEach(row => {
    if (profile[row.v] != null) {
      row.checked = true
      row.rated = profile[row.v]
    } else {
      row.checked = false
    }
  })
  saveConfig()
}

async function startTest() {
  if (pageDisposed || running.value || viewingHistory.value) return
  const t = cfg.value

  // Required-instrument reconnection belongs to the shared server start path;
  // stale client device lamps must not reject a valid request before it arrives.

  // PD电压校验
  const pdVList = collectPDVoltages()
  if (usePd.value && !pdVList.length) {
    showToast('请至少勾选一个PD电压', 'error')

    session.rejectStart('请至少勾选一个PD电压')
    return
  }

  const request = buildWaveformRequest(t, testType.value, { ocpSettings: ocpSettings.value, testMode: testMode.value, fastChargeProtocol: fastChargeProtocol.value, ufcsVoltage: ufcsVoltage.value, ufcsRated: ufcsRated.value, ocpQcRows: ocpQcRows.value, ocpPdRows: ocpPdRows.value, ratedCurrent: ratedCurrent.value, usePd: usePd.value, screenshotEnabled: screenshotEnabled.value, scopeChannel: scopeChannel.value, scopeScale: scopeScale.value, scopeAttn: scopeAttn.value, scopeCoupling: scopeCoupling.value, scopeBandwidth: scopeBandwidth.value, scopeTimebase: scopeTimebase.value, scopeTrigger: scopeTrigger.value, shortScopeCh1: shortScopeCh1.value, shortScopeCh1Scale: shortScopeCh1Scale.value, shortScopeCh1Coupling: shortScopeCh1Coupling.value, shortScopeCh1Bandwidth: shortScopeCh1Bandwidth.value, shortScopeCh2: shortScopeCh2.value, shortScopeCh2Scale: shortScopeCh2Scale.value, shortScopeCh2Coupling: shortScopeCh2Coupling.value, shortScopeCh2Bandwidth: shortScopeCh2Bandwidth.value, shortScopeTimebase: shortScopeTimebase.value, shortScopeTriggerSource: shortScopeTriggerSource.value, shortScopeTriggerEdge: shortScopeTriggerEdge.value, shortScopeTriggerLevel: shortScopeTriggerLevel.value }, pdVList, collectVFGroups(), collectLoadPoints(), getFirstEnabledAC())
  if (request.error) {
    session.rejectStart(request.error)
    if (request.toast) showToast(request.error, 'error')
    return
  }
  const config = { ...request.config, form_state: collectBackupFormState().form_state }
  const previous = records.value.slice(), version = liveRevision
  if (wfSyncTimer) { clearTimeout(wfSyncTimer); wfSyncTimer = null }

  session.begin()

  recordState.resetLocal(); records.value = []
  currentPage.value = 1

  try {
    const r = await session.postStart(config)
    if (pageDisposed) return
    if (!r.ok) {
      session.failStart(r.error || '服务器拒绝启动，未提供具体原因')
      
      statusMsg.value = '启动失败: ' + (r.error || '未知错误')
      if (liveRevision === version) { liveRecords.value = previous; records.value = previous.slice() }
      return
    }
    session.announceStart(r, t.title + '已启动 (' + (r.total || 0) + ' 点)')
  } catch (e) {
    if (pageDisposed) return
    session.failStart(e)
    
    statusMsg.value = '启动失败: ' + e.message
    if (liveRevision === version) { liveRecords.value = previous; records.value = previous.slice() }
  }
}

async function stopTest() {
  if (pageDisposed || !canStop.value) return
  await session.stop()
}

async function clearAll() {
  if (pageDisposed || running.value || viewingHistory.value) return
  if (records.value.length > 0 && !(await confirm('确定要清空所有' + cfg.value.title + '记录吗？'))) return
  if (pageDisposed || running.value || viewingHistory.value) return
  if (!(await recordState.clear())) { if (!pageDisposed) statusMsg.value = recordState.error.value; return }
  if (pageDisposed) return
  records.value = []; currentPage.value = 1
  statusMsg.value = recordState.warning.value || '已清空'
}

// ==================== 导出 ====================
// 当前记录使用平台 XLSX；历史备份使用正在查看的完整记录。
const { exporting, exportXlsx: exportCurrentXlsx } = useTestExport(testType.value, (...args) => { if (!pageDisposed) showToast(...args) })
const localExport = createWaveformExport({ records, columns: computed(() => cfg.value.columns), label: computed(() => cfg.value.title), showToast, isActive: () => !pageDisposed })
const { exportCsv } = localExport
async function exportXlsx() {
  if (pageDisposed || exporting.value) return false
  if (!viewingHistory.value) return exportCurrentXlsx()
  exporting.value = true
  try { return await localExport.exportBackupXlsx(backupTime) } finally { if (!pageDisposed) exporting.value = false }
}

// ==================== 加载已有记录 ====================
async function loadRecords() { if (pageDisposed) return; await recordState.load(); if (!pageDisposed && recordState.error.value) statusMsg.value = recordState.error.value }

// ==================== 修复158: 历史备份回放 ====================
// 备份携带参数快照，查看时只回填本页，不发布或保存历史参数。
// 原表单快照存 _backupFormBuf, "恢复当前数据"时一并还原。
let _backupBuf = null
let _backupFormBuf = null
let backupTime = null

// 备份回填与恢复共用；只有显式恢复当前参数时才持久化。
function _applyWaveformParamsLocal(params, persist = true) {
  if (wfSyncTimer) clearTimeout(wfSyncTimer)
  _skipBackupPublish = true
  try { applyWaveformParams(params); if (persist) saveConfig(); return true }
  catch (error) { showToast('参数恢复失败: ' + error.message, 'error'); return false }
  finally { _skipBackupPublish = false }
}
// 备份表单快照: 共享发布参数 + 波形类专有字段 (scope/load_points/screenshot),
// 与备份归档参数同构, 可经 applyWaveformParams 原样还原


function loadBackupRecords(recs, params = {}, _file, timestamp) {
  if (pageDisposed || running.value || !Array.isArray(recs)) return
  const previous = _backupFormBuf || collectBackupFormState()
  if (params && typeof params === 'object' && Object.keys(params).length) {
    if (!_applyWaveformParamsLocal(params, false)) return
  }
  _backupFormBuf = previous
  if (!_backupBuf) _backupBuf = liveRecords.value.slice()
  backupTime = timestamp
  screenshotSource++
  viewingHistory.value = true; records.value = recs.slice(); currentPage.value = 1
  statusMsg.value = '正在查看历史备份；恢复当前数据后可启动测试'
}

function restoreBackupRecords() {
  if (pageDisposed || !viewingHistory.value) return
  screenshotSource++
  viewingHistory.value = false
  backupTime = null
  if (_backupFormBuf) {
    _applyWaveformParamsLocal(_backupFormBuf)
    _backupFormBuf = null
  }
  if (!_backupBuf) return
  records.value = liveRecords.value.slice()
  _backupBuf = null
  currentPage.value = 1
  statusMsg.value = '已恢复当前记录和完整参数'
}

// ==================== 配置持久化 ====================

const parameterStorage = createParameterStorage('config_waveform', { namespace: cfg.value.configKey })
function saveConfig() {
    if (pageDisposed || viewingHistory.value) return
    const c = {
      form_state: collectBackupFormState().form_state,
      ocp_settings: { ...ocpSettings.value },
      vf_groups: vfGroups.value.map(g => ({ enabled: g.enabled, v: g.v, f: g.f })),
      test_mode: testMode.value,
      pd_rated_power: pdRatedPower.value,
      protocol_rated_powers: { ...protocolRatedPowers.value },
      ocp_pd_rows: ocpPdRows.value.map(r => ({ v: r.v, checked: r.checked, rated: r.rated })),
      fast_charge_protocol: fastChargeProtocol.value,
      ocp_qc_rows: ocpQcRows.value.map(r => ({ v: r.v, checked: r.checked, rated: r.rated })),
      ufcs_voltage: ufcsVoltage.value,
      ufcs_rated: ufcsRated.value,
      rated_current: ratedCurrent.value,
      load_point_empty: loadPointEmpty.value,
      load_point_full: loadPointFull.value,
      use_pd: usePd.value,
      pd_voltage: pdVoltage.value,
      pd_voltages: pdVoltages.value.map(p => ({ v: p.v, checked: p.checked })),
      scope_channel: scopeChannel.value,
      scope_coupling: scopeCoupling.value,
      scope_bandwidth: scopeBandwidth.value,
      scope_scale: scopeScale.value,
      scope_attn: scopeAttn.value,
      scope_timebase: scopeTimebase.value,
      scope_trigger: scopeTrigger.value,
      short_scope_ch1: shortScopeCh1.value,
      short_scope_ch1_scale: shortScopeCh1Scale.value,
      short_scope_ch1_coupling: shortScopeCh1Coupling.value,
      short_scope_ch1_bandwidth: shortScopeCh1Bandwidth.value,
      short_scope_ch2: shortScopeCh2.value,
      short_scope_ch2_scale: shortScopeCh2Scale.value,
      short_scope_ch2_coupling: shortScopeCh2Coupling.value,
      short_scope_ch2_bandwidth: shortScopeCh2Bandwidth.value,
      short_scope_timebase: shortScopeTimebase.value,
      short_scope_trigger_source: shortScopeTriggerSource.value,
      short_scope_trigger_edge: shortScopeTriggerEdge.value,
      short_scope_trigger_level: shortScopeTriggerLevel.value,
      settle_time: settleTime.value,
      screenshot: screenshotEnabled.value,
    }
    // 存到 localStorage，按 configKey 隔离（统一存在 config_waveform 下）
    parameterStorage.save(c)
  
}

async function loadConfig() {
  try {
    // Vds 档位/衰减默认: 原边200V/div+500x差分(固定CH4), 副边20V/div+10x
    // 无任何保存配置时应用默认 (loadConfig 的提前 return 不能短路默认值设置)
    const applyVdsDefaults = () => {
      if (testType.value === 'vds-primary') { scopeChannel.value = 4; scopeScale.value = 200; scopeAttn.value = 500 }
      else if (testType.value === 'vds-secondary') { scopeScale.value = 20; scopeAttn.value = 10 }
    }
    const raw = localStorage.getItem('config_waveform')
    if (!raw) { applyVdsDefaults(); return }
    const cfgData = JSON.parse(raw)
    const c = cfgData[cfg.value.configKey]
    if (!c) { applyVdsDefaults(); return }
    if (c.form_state) { applyWaveformParams(c); applyVdsDefaults(); return }
    if (c.ocp_settings && typeof c.ocp_settings === 'object') {
      Object.assign(ocpSettings.value, c.ocp_settings)
      if (Object.hasOwn(c.ocp_settings, 'ocp_threshold_pct')) thresholdAuto.value = false
    }
    if (c.vf_groups && c.vf_groups.length) {
      c.vf_groups.forEach((g, i) => {
        if (i < vfGroups.value.length) {
          vfGroups.value[i] = {
            enabled: g.enabled ?? vfGroups.value[i].enabled,
            v: g.v ?? vfGroups.value[i].v,
            f: g.f ?? vfGroups.value[i].f
          }
        }
      })
    }
    if (c.test_mode) testMode.value = c.test_mode
    if (c.ocp_pd_rows && c.ocp_pd_rows.length) {
      c.ocp_pd_rows.forEach(saved => {
        const row = ocpPdRows.value.find(r => r.v === saved.v)
        if (row) {
          if (saved.checked != null) row.checked = saved.checked
          if (saved.rated != null) row.rated = saved.rated
        }
      })
    }
    if (c.fast_charge_protocol) fastChargeProtocol.value = c.fast_charge_protocol
    if (c.ocp_qc_rows && c.ocp_qc_rows.length) {
      c.ocp_qc_rows.forEach(saved => {
        const row = ocpQcRows.value.find(r => r.v === saved.v)
        if (row) {
          if (saved.checked != null) row.checked = saved.checked
          if (saved.rated != null) row.rated = saved.rated
        }
      })
    }
    protocolRatedPowers.value = restoreProtocolRatedPowers({ protocol: fastChargeProtocol.value,
      legacyPower: c.pd_rated_power, powers: c.protocol_rated_powers,
      tables: { pd: ocpPdRows.value, qc: ocpQcRows.value }, current: protocolRatedPowers.value })
    if (c.ufcs_voltage != null) ufcsVoltage.value = c.ufcs_voltage
    if (c.ufcs_rated != null) ufcsRated.value = c.ufcs_rated
    if (c.rated_current != null) ratedCurrent.value = c.rated_current
    if (c.load_point_empty != null) loadPointEmpty.value = c.load_point_empty
    if (c.load_point_full != null) loadPointFull.value = c.load_point_full
    if (c.use_pd != null) usePd.value = c.use_pd
    if (c.pd_voltage != null) pdVoltage.value = c.pd_voltage
    if (c.pd_voltages && c.pd_voltages.length) {
      c.pd_voltages.forEach(p => {
        const pdv = pdVoltages.value.find(p2 => p2.v === p.v)
        if (pdv) pdv.checked = p.checked
      })
    }
    if (c.scope_channel != null) scopeChannel.value = c.scope_channel
    if (c.short_scope_ch1 != null) shortScopeCh1.value = c.short_scope_ch1
    if (c.short_scope_ch1_scale != null) shortScopeCh1Scale.value = c.short_scope_ch1_scale
    if (c.short_scope_ch1_coupling) shortScopeCh1Coupling.value = c.short_scope_ch1_coupling
    if (c.short_scope_ch1_bandwidth) shortScopeCh1Bandwidth.value = c.short_scope_ch1_bandwidth
    if (c.short_scope_ch2 != null) shortScopeCh2.value = c.short_scope_ch2
    if (c.short_scope_ch2_scale != null) shortScopeCh2Scale.value = c.short_scope_ch2_scale
    if (c.short_scope_ch2_coupling) shortScopeCh2Coupling.value = c.short_scope_ch2_coupling
    if (c.short_scope_ch2_bandwidth) shortScopeCh2Bandwidth.value = c.short_scope_ch2_bandwidth
    if (c.short_scope_timebase != null) shortScopeTimebase.value = c.short_scope_timebase
    if (c.short_scope_trigger_source != null) shortScopeTriggerSource.value = c.short_scope_trigger_source
    if (c.short_scope_trigger_edge) shortScopeTriggerEdge.value = c.short_scope_trigger_edge
    if (c.short_scope_trigger_level != null) shortScopeTriggerLevel.value = c.short_scope_trigger_level
    if (c.scope_coupling) scopeCoupling.value = c.scope_coupling
    if (c.scope_bandwidth) scopeBandwidth.value = c.scope_bandwidth
    if (c.scope_scale != null) scopeScale.value = c.scope_scale
    if (c.scope_attn != null) scopeAttn.value = c.scope_attn
    if (c.scope_timebase != null) scopeTimebase.value = c.scope_timebase
    if (c.scope_trigger) scopeTrigger.value = c.scope_trigger
    if (c.settle_time != null) settleTime.value = c.settle_time
    if (c.screenshot != null) screenshotEnabled.value = c.screenshot
    // Vds 档位/衰减兜底: 旧版配置无 attn 字段(等效档位语义已变), 视为残留, 档位/衰减均重置为默认
    if (testType.value === 'vds-primary') {
      scopeChannel.value = 4  // 固定CH4测原边Vds (现场500x差分探头)
      if (c.scope_attn == null) { scopeScale.value = 200; scopeAttn.value = 500 }
      else if (c.scope_scale == null) scopeScale.value = 200
    } else if (testType.value === 'vds-secondary') {
      if (c.scope_attn == null) { scopeScale.value = 20; scopeAttn.value = 10 }
      else if (c.scope_scale == null) scopeScale.value = 20
    }
  } catch (e) { if (!pageDisposed) showToast('测试参数加载失败: ' + e.message, 'error') }
}

// ==================== 生命周期 ====================
onMounted(async () => {
  _skipBackupPublish = true
  try { await loadConfig() } finally {
    if (!pageDisposed) {
      if (thresholdAuto.value) ocpSettings.value.ocp_threshold_pct = ocpProtocolThreshold(testMode.value, fastChargeProtocol.value)
      _skipBackupPublish = false
    }
  }
  if (pageDisposed) return
  await loadRecords()
  
})

onUnmounted(() => {
  // 退订全局 SSE 监听 (全局连接由 App.vue 持有, 此处仅清理本页订阅)

  if (_backupFormBuf) parameterStorage.save(_backupFormBuf)
  pageDisposed = true
  if (wfSyncTimer) clearTimeout(wfSyncTimer)
  recordState.dispose()
  screenshotRecordSync.dispose()
  closeScreenshot()
  parameterStorage.flush()
})

function applyWaveformParams(params) { return form.applyWaveformParams(params) }

function collectVFGroups() { return form.collectVFGroups() }

function collectLoadPoints() { return form.collectLoadPoints() }

function getFirstEnabledAC() { return form.getFirstEnabledAC() }

function collectPDVoltages() { return form.collectPDVoltages() }

function collectBackupFormState() { return form.collectBackupFormState() }
</script>

<style scoped>
.parameter-fields { border: 0; padding: 0; margin: 0; min-width: 0; }
.parameter-fields:disabled { opacity: .75; }
.record-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 12px; }
.record-filters input { min-width: 0; max-width: 100%; }
.quality-badge { display: inline-block; padding: 3px 7px; border-radius: var(--radius-full); font-size: 12px; white-space: nowrap; color: var(--text-muted); background: var(--bg-input); }
.quality-badge.ok { color: var(--success); }.quality-badge.failed { color: var(--danger, #ff6868); }.quality-badge.warning { color: var(--warning, #f5b844); }
.screenshot-button { padding: 0; overflow: hidden; color: inherit; background: var(--bg-input); }
.waveform-test {
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}
.fixed-ac-list { display: flex; gap: 8px; flex-wrap: wrap; }
.badge-info {
  display: inline-block;
  padding: 4px 12px;
  background: var(--accent-bg);
  color: var(--accent-hover);
  border-radius: var(--radius-full);
  font-size: 13px;
  font-family: 'Consolas', monospace;
}
.badge-ok { color: var(--success); font-weight: 600; }
.badge-warn { color: var(--warning); font-weight: 600; }

@media (max-width: 768px) {
  .stats-panel { grid-template-columns: repeat(2, 1fr); }
}
</style>
