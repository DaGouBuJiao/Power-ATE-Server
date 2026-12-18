<template>
  <div class="aging test-page">
    <div class="page-header">
    <h1>老化温度曲线测试</h1>
    </div>

    <fieldset class="parameter-fields" :disabled="running || viewingHistory">

    <!-- AC Source 配置 (与效率测试同构, 修复147) -->
    <div class="card">
      <h2 class="card-title">AC Source — 6组电压/频率配置</h2>
      <div class="vf-groups">
        <div v-for="(g, i) in vfGroups" :key="i" class="form-row vf-row">
          <label class="chk-label vf-label">
            <input type="checkbox" v-model="g.selected" @change="saveConfig"> 第{{ i + 1 }}组
          </label>
          <input v-model.number="g.v" type="number" placeholder="V" min="0" max="300" class="w-70" @change="saveConfig" :aria-label="`第${i + 1}组 AC 输入电压 (V)`">
          <span class="unit">V</span>
          <input v-model.number="g.f" type="number" placeholder="Hz" min="45" max="65" class="w-55" @change="saveConfig" :aria-label="`第${i + 1}组 AC 输入频率 (Hz)`">
          <span class="unit">Hz</span>
        </div>
      </div>
    </div>

    <!-- Electronic Load / Test Mode (与效率测试同构, 修复147) -->
    <div class="card">
      <h2 class="card-title">电子负载 — 测试模式</h2>
      <div class="form-row">
        <div role="group" aria-label="电子负载测试模式" class="mode-group">
          <button type="button" :aria-pressed="!usePD" :class="['mode-btn', { active: !usePD }]" @click="switchMode(false)">适配器模式</button>
          <button type="button" :aria-pressed="usePD" :class="['mode-btn', { active: usePD }]" @click="switchMode(true)">快充模式</button>
        </div>
      </div>

      <!-- 快充协议选择 -->
      <div v-if="usePD" class="form-row" style="margin-top: 6px;">
        <label>快充协议:</label>
        <select aria-label="快充协议" v-model="fastChargeProtocol" class="w-80" @change="saveConfig">
          <option value="pd">PD模式</option>
          <option value="qc">QC模式</option>
          <option value="ufcs">UFCS模式</option>
        </select>
      </div>

      <!-- 适配器模式: 5点/扫描 radio (UI 与效率页一致; 老化按首个电流点运行) -->
      <div v-if="!usePD" class="form-row">
        <label class="radio-label"><input type="radio" v-model="testMode" value="points" @change="saveConfig"> 5点测试</label>
        <label class="radio-label"><input type="radio" v-model="testMode" value="sweep" @change="saveConfig"> 连续扫描</label>
      </div>

      <!-- 5点 mode -->
      <div v-if="!usePD && testMode === 'points'" class="mode-section">
        <div class="form-row">
          <label>满载电流</label>
          <input aria-label="满载电流 (A)" v-model.number="fullLoadCurrent" type="number" step="any" class="w-70" @input="autoCalcPoints">
          <span class="unit">A</span>
        </div>
        <div class="form-row cur-points-row">
          <label style="width:42px;">电流点</label>
          <label v-for="(pt, i) in adapterCurrents" :key="i" class="chk-label cur-point-item">
            <input :aria-label="`选择第${i + 1}个电流点`" type="checkbox" v-model="pt.checked" @change="saveConfig">
            <input :aria-label="`第${i + 1}个电流点 (A)`" v-model.number="pt.value" type="number" step="any" class="w-70" @change="saveConfig">A
          </label>
        </div>
      </div>

      <!-- sweep mode -->
      <div v-if="!usePD && testMode === 'sweep'" class="mode-section">
        <div class="form-row">
          <label>起始</label>
          <input aria-label="扫描起始电流 (A)" v-model.number="sweepStart" type="number" step="any" class="w-70" @change="saveConfig">
          <span class="unit">A</span>
          <label>结束</label>
          <input aria-label="扫描结束电流 (A)" v-model.number="sweepEnd" type="number" step="any" class="w-70" @change="saveConfig">
          <span class="unit">A</span>
          <label>步进</label>
          <input aria-label="扫描电流步进 (A)" v-model.number="sweepStep" type="number" step="any" class="w-70" @change="saveConfig">
          <span class="unit">A</span>
        </div>
      </div>

      <div v-if="usePD && activeCustomGroups" class="pd-config">
        <div class="pd-config-header"><span>自定义电流点</span></div>
        <div v-for="(group, groupIndex) in activeCustomGroups" :key="group.id || groupIndex" class="form-row">
          <label>输出电压</label><input v-model.number="group.v" type="number" step="any" class="w-80" :aria-label="`第${groupIndex + 1}组输出电压 (V)`" @change="saveConfig"><span class="unit">V</span>
          <template v-for="(_, index) in group.currents" :key="index">
            <label>电流点 {{ index + 1 }}</label><input v-model.number="group.currents[index]" type="number" step="any" class="w-70" :aria-label="`第${groupIndex + 1}组电流点${index + 1} (A)`" @change="saveConfig"><span class="unit">A</span>
          </template>
        </div>
        <button type="button" class="btn btn-sm btn-outline" @click="resetCustomGroups">重新设置负载比例</button>
      </div>
      <!-- PD Config (与效率页同构) -->
      <div v-if="usePD && !activeCustomGroups && fastChargeProtocol === 'pd'" class="pd-config">
        <div class="pd-config-header">
          <span>协议诱骗器 (KM003C) — 电流设置表</span>
        </div>
        <div class="form-row" style="margin-bottom: 8px;">
          <label>额定功率:</label>
          <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" @change="pdAutoFillByPower">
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
        <div class="pd-table-wrap">
          <table class="pd-cur-table">
            <thead>
              <tr>
                <th scope="col">电压</th>
                <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
                  <label class="pct-label">
                    <input type="checkbox" v-model="pct.checked" @change="saveConfig">
                    {{ pct.val === 0 ? '0%' : (pct.val * 100) + '%' }}
                  </label>
                </th>
                <th scope="col">满载(A)</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in pdGroupRows" :key="row.id || index" :class="{ 'pd-row-disabled': !row.checked }">
                <td>
                  <PdVoltageGroup :row="row" :rows="pdGroupRows" :custom="pdRatedPower === 0" @check="checkPdGroup(row, $event)" @change="changePdGroup(row, $event)" @remove="removePdGroup(row)" />
                </td>
                <td v-for="(pct, j) in pdPcts" :key="j">
                  <input v-if="pct.val === 0" :aria-label="`${row.v}V 0% 负载电流 (A)`" :value="0" readonly type="number" class="pd-cell-input" :disabled="!row.checked || !pct.checked">
                  <input v-else :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" v-model.number="row.currents[j]" type="number" step="any" class="pd-cell-input" :disabled="!row.checked || !pct.checked" @change="saveConfig">
                </td>
                <td>
                  <input :aria-label="`${row.v}V 满载电流 (A)`" v-model.number="row.fullLoad" type="number" step="any" class="pd-full-input" :disabled="!row.checked" @input="autoFillRow(row)" @change="saveConfig">
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <button v-if="pdRatedPower === 0" type="button" class="btn btn-sm btn-outline" style="margin-top: 12px" :disabled="!canAddPdGroup" @click="appendPdGroup">增加组数</button>
      </div>

      <!-- QC Config (与效率页同构) -->
      <div v-if="usePD && !activeCustomGroups && fastChargeProtocol === 'qc'" class="pd-config">
        <div class="pd-config-header">
          <span>快充协议 (QC 2.0) — 电流设置表</span>
        </div>
        <div class="form-row" style="margin-bottom: 8px;">
          <label>额定功率:</label>
          <select aria-label="额定功率 (W)" v-model.number="pdRatedPower" @change="qcAutoFillByPower">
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
        <div class="pd-table-wrap">
          <table class="pd-cur-table">
            <thead>
              <tr>
                <th scope="col">电压</th>
                <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
                  <label class="pct-label">
                    <input type="checkbox" v-model="pct.checked" @change="saveConfig">
                    {{ pct.val === 0 ? '0%' : (pct.val * 100) + '%' }}
                  </label>
                </th>
                <th scope="col">满载(A)</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in qcRows" :key="i" :class="{ 'pd-row-disabled': !row.checked }">
                <td>
                  <label class="chk-label">
                    <input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="saveConfig"> {{ row.v }}V
                  </label>
                </td>
                <td v-for="(pct, j) in pdPcts" :key="j">
                  <input v-if="pct.val === 0" :aria-label="`${row.v}V 0% 负载电流 (A)`" :value="0" readonly type="number" class="pd-cell-input" :disabled="!row.checked || !pct.checked">
                  <input v-else :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" v-model.number="row.currents[j]" type="number" step="any" class="pd-cell-input" :disabled="!row.checked || !pct.checked" @change="saveConfig">
                </td>
                <td>
                  <input :aria-label="`${row.v}V 满载电流 (A)`" v-model.number="row.fullLoad" type="number" step="any" class="pd-full-input" :disabled="!row.checked" @input="autoFillRow(row)" @change="saveConfig">
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- UFCS Config (与效率页同构) -->
      <div v-if="usePD && !activeCustomGroups && fastChargeProtocol === 'ufcs'" class="pd-config">
        <div class="pd-config-header">
          <span>快充协议 (UFCS) — 电流设置</span>
        </div>
        <div class="form-row" style="margin-bottom: 8px;">
          <label>UFCS电压:</label>
          <input aria-label="UFCS 电压 (mV)" v-model.number="ufcsVoltage" type="number" step="100" min="3000" max="20000" class="w-80" @change="saveConfig">
          <span class="unit">mV</span>
          <label>满载电流:</label>
          <input aria-label="UFCS 满载电流 (A)" v-model.number="ufcsFullLoad" type="number" step="any" min="0.1" class="w-70" @input="ufcsAutoFillCurrents" @change="saveConfig">
          <span class="unit">A</span>
        </div>
        <div class="pd-table-wrap">
          <table class="pd-cur-table">
            <thead>
              <tr>
                <th scope="col">电压(mV)</th>
                <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
                  <label class="pct-label">
                    <input type="checkbox" v-model="pct.checked" @change="saveConfig">
                    {{ pct.val === 0 ? '0%' : (pct.val * 100) + '%' }}
                  </label>
                </th>
                <th scope="col">满载(A)</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>{{ ufcsVoltage }}</td>
                <td v-for="(pct, j) in pdPcts" :key="j">
                  <input v-if="pct.val === 0" aria-label="UFCS 0% 负载电流 (A)" :value="0" readonly type="number" class="pd-cell-input" :disabled="!pct.checked">
                  <input v-else :aria-label="`UFCS ${pct.val * 100}% 负载电流 (A)`" v-model.number="ufcsCurrents[j]" type="number" step="any" class="pd-cell-input" :disabled="!pct.checked" @change="saveConfig">
                </td>
                <td>
                  <input aria-label="UFCS 满载电流 (A)" v-model.number="ufcsFullLoad" type="number" step="any" class="pd-full-input" @input="ufcsAutoFillCurrents" @change="saveConfig">
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- 通道命名配置 -->
    <div class="card">
      <h2 class="card-title">温度测点 — SH-X 8 通道</h2>
      <div class="ch-grid">
        <div v-for="(name, i) in channelNames" :key="i" class="ch-item" :class="{ 'ch-disabled': !channelEnabled[i] }">
          <span class="ch-tag" :style="{ color: CHART_COLORS[i % CHART_COLORS.length] }">CH{{ i + 1 }}</span>
          <label class="chk-label en-label" title="启用/禁用该通道">
            <input type="checkbox" v-model="channelEnabled[i]" :disabled="running" @change="saveConfig"> 启用
          </label>
          <input :aria-label="`CH${i + 1} 测点名称`"
            v-model="channelNames[i]"
            type="text"
            class="ch-input"
            :placeholder="'CH' + (i + 1)"
            maxlength="16"
            :disabled="running || !channelEnabled[i]"
            @change="saveConfig">
        </div>
      </div>
    </div>

    <!-- 测试参数 -->
    <div class="card">
      <h2 class="card-title">测试参数</h2>
      <div class="form-row">
        <label>每点测试时长</label>
        <input
          v-model.number="durationHoursInput"
          type="number"
          step="0.5"
          min="0.1"
          max="24"
          class="w-70"
          aria-label="每点测试时长 (小时)"
          :disabled="running"
          @change="saveConfig">
        <span class="unit">小时</span>
      </div>
      <!-- 点间冷却: 开关 + 简单/严格两档 (控件与适配器/快充切换同款 mode-btn) -->
      <div class="form-row cool-row">
        <label class="chk-label">
          <input type="checkbox" v-model="coolEnabled" :disabled="running" @change="saveConfig"> 开启点间冷却
        </label>
        <template v-if="coolEnabled">
          <div role="group" aria-label="点间冷却方式" class="mode-group">
            <button :aria-pressed="coolMode === 'simple'" type="button" :class="['mode-btn', { active: coolMode === 'simple' }]" :disabled="running" @click="setCoolMode('simple')">简单冷却</button>
            <button :aria-pressed="coolMode === 'strict'" type="button" :class="['mode-btn', { active: coolMode === 'strict' }]" :disabled="running" @click="setCoolMode('strict')">严格冷却</button>
          </div>
        </template>
      </div>
      <p v-if="plan.error" class="plan-warning" role="status">{{ plan.error }}</p>
      <details class="test-instructions">
        <summary>测试说明</summary>
        <p>AC 为 0V 时保持关闭；未选择 AC 工况时仅采集温度，并关闭快充模式。</p>
        <p v-if="coolEnabled">点间冷却：{{ coolModeHint }}。</p>
      </details>
    </div>

    </fieldset>
    <!-- 测试控制 -->
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="running || viewingHistory" @click="startTest">▶ 开始老化测试</button>
        <button class="btn btn-red btn-stop" :disabled="!canStop" @click="stopTest">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting" @click="exportXlsx">导出XLSX</button>
        <button class="btn btn-green btn-sm" :disabled="!records.length" @click="exportCsv">导出CSV</button>
        <button class="btn btn-gray btn-sm" :disabled="running || viewingHistory || !records.length" @click="clearAll">清空</button>
      </div>
      <div class="controls-right">
        <span class="conn-badge" :class="connOk ? 'ok' : 'off'">
          {{ connOk ? '● SH-X 已连接' : '○ SH-X 未连接' }}
        </span>
        <span v-if="testDuration" class="test-timer">⏱ {{ testDuration }}</span>
        <TestBackups
          type="aging"
          label="老化温度曲线测试"
          :running="running"
          @load="loadBackupRecords"
          @clear="restoreBackupRecords"
        />
      </div>
    </div>

    <!-- 状态栏 -->
    <div v-if="statusMsg" class="status-bar" role="status" aria-live="polite">{{ statusMsg }}</div>
    <div v-if="running && progress.total" class="status-bar">工况进度 {{ progress.current }} / {{ progress.total }}；停止后等待仪器清理完成。</div>
    <div v-if="running && (progress.phase || progress.stage || progress.quality || progress.cooling)" class="status-bar"><MeasurementDetails :record="progress" /></div>
    <div class="stats-panel quality-panel">
      <div class="stat-item"><div class="stat-label">采样记录</div><div class="stat-value cnt">{{ summary.total }}</div></div>
      <div class="stat-item"><div class="stat-label">温度数据覆盖率</div><div class="stat-value">{{ formatMeasurement(summary.coverage, 1, '%') }}</div></div>
      <div class="stat-item"><div class="stat-label">异常 / 待复核</div><div class="stat-value">{{ summary.failed }} / {{ summary.warning }}</div></div>
      <div class="stat-item"><div class="stat-label">累计漏采</div><div class="stat-value">{{ summary.missedSamples }}</div></div>
    </div>

    <!-- 实时温度曲线 -->
    <div class="card">
      <h2 class="card-title">
        实时温度曲线
        <label class="aging-smooth-toggle" title="仅平滑曲线显示和导出图片，测试记录及 XLSX 保留原始数据">
          平滑
          <select v-model="smoothMode" aria-label="温度曲线显示平滑">
            <option v-for="mode in AGING_SMOOTH_MODES" :key="mode.value" :value="mode.value">{{ mode.label }}</option>
          </select>
        </label>
        <button class="btn btn-green btn-sm title-btn view-chart-export" :disabled="!records.length" @click="exportTempChartImage">导出图片</button>
        <select aria-label="筛选曲线工况" v-if="segOptions.length" v-model="viewFilter" class="aging-seg-filter" @change="updateChart">
          <option value="all">全部查看</option>
          <option v-for="o in segOptions" :key="o.key" :value="o.key">{{ o.label }}</option>
        </select>
      </h2>
      <div class="chart-container">
        <canvas role="img" aria-label="温度曲线，详细数值见测试记录" ref="chartCanvas"></canvas>
        <div v-if="records.length === 0" class="chart-empty">
          <div aria-hidden="true" class="chart-empty-icon">🌡️</div>
          <div>暂无数据，请先开始测试</div>
        </div>
      </div>
    </div>

    <!-- 当前温度面板 (仅启用通道) -->
    <div class="stats-panel temp-panel">
      <div v-for="idx in activeChannelIndexes" :key="idx" class="stat-item">
        <div class="stat-label" :style="{ color: CHART_COLORS[idx % CHART_COLORS.length] }">{{ channelNames[idx] }}</div>
        <div class="stat-value">{{ fmtTemp(latestTemps[idx]) }}</div>
        <div class="stat-label">范围 {{ fmtTemp(summary.channels.find(channel => channel.index === idx)?.min) }} ~ {{ fmtTemp(summary.channels.find(channel => channel.index === idx)?.max) }}</div>
      </div>
    </div>

    <!-- 输出电压/电流曲线 (位于实时温度曲线下方、采样记录上方) -->
    <div class="card">
      <h2 class="card-title">
        输出电压 / 电流曲线
        <span class="vi-now">实时: {{ fmtVolt(latestV) }} / {{ fmtAmp(latestI) }}</span>
      </h2>
      <div class="chart-container">
        <canvas role="img" aria-label="输出电压与电流曲线，详细数值见测试记录" ref="viChartCanvas"></canvas>
        <div v-if="records.length === 0" class="chart-empty">
          <div aria-hidden="true" class="chart-empty-icon">⚡</div>
          <div>暂无数据，请先开始测试</div>
        </div>
      </div>
    </div>

    <!-- 采样记录 -->
    <div class="card">
      <h2 class="card-title">采样记录 <span class="record-count">共 {{ filteredRecords.length }} 条</span></h2>
      <!-- 修复150: 段筛选 (与曲线同选项, 视图态) -->
      <div class="search-bar">
        <input v-model="search" type="search" placeholder="搜索编号、时间或失败原因" aria-label="搜索老化采样记录">
        <select aria-label="筛选采样记录工况" v-model="recordFilter" class="aging-seg-filter" @change="currentPage = 1">
          <option value="all">全部查看</option>
          <option v-for="o in segOptions" :key="o.key" :value="o.key">{{ o.label }}</option>
        </select>
        <select v-model="qualityFilter" aria-label="筛选老化记录质量"><option value="all">全部质量</option><option value="failed">异常</option><option value="warning">待复核</option><option value="ok">有效</option><option value="unknown">未标记</option></select>
      </div>
      <div aria-label="老化采样记录" role="region" tabindex="0" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">序号</th>
              <th scope="col">时间</th>
              <th scope="col">点</th>
              <th scope="col">阶段</th>
              <th scope="col">已运行</th>
              <th scope="col">输出电压(V)</th>
              <th scope="col">输出电流(A)</th>
              <th scope="col" v-for="idx in activeChannelIndexes" :key="'h' + idx">{{ channelNames[idx] }}</th>
              <th scope="col">质量</th><th scope="col">失败原因 / 采样详情</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="{ record: r, ordinal, sourceIndex } in pagedRows" :key="`${sourceIndex}-${r.n}`">
              <td>{{ ordinal }}</td>
              <td>{{ r.ts }}</td>
              <td>{{ '点' + (r.point || 1) }}</td>
              <td><span class="stage-badge" :class="r.stage === 'cool' ? 'cool' : 'test'">{{ r.stage === 'cool' ? '冷却' : '测试' }}</span></td>
              <td>{{ fmtElapsed(r.elapsed) }}</td>
              <td>{{ fmtVolt(r.vout) }}</td>
              <td>{{ fmtAmp(r.iout) }}</td>
              <td v-for="idx in activeChannelIndexes" :key="'c' + idx + '-' + r.n">{{ fmtTemp(Array.isArray(r.temps) ? r.temps[idx] : null) }}</td>
              <td><span class="quality-badge" :class="measurementQuality(r).level">{{ measurementQuality(r).label }}</span></td>
              <td><MeasurementDetails :record="r" /></td>
            </tr>
          </tbody>
          <tbody v-if="pagedRecords.length === 0">
            <tr><td :colspan="9 + activeChannelIndexes.length" class="empty-row">
              <div aria-hidden="true" class="empty-icon">📋</div>
              <div>{{ records.length ? '没有符合筛选条件的记录' : '暂无采样数据' }}</div>
            </td></tr>
          </tbody>
        </table>
      </div>
      <div v-if="filteredRecords.length > pageSize" class="pagination">
        <button class="btn btn-gray btn-sm" :disabled="currentPage <= 1" @click="currentPage--">上一页</button>
        <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
        <button class="btn btn-gray btn-sm" :disabled="currentPage >= totalPages" @click="currentPage++">下一页</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import PdVoltageGroup from '../components/PdVoltageGroup.vue'
import { usePdVoltageGroups } from '../composables/usePdVoltageGroups.js' 
import TestBackups from '../components/TestBackups.vue'
import MeasurementDetails from '../components/MeasurementDetails.vue'
import { useAgingWorkflow } from '../features/tests/aging/workflow.js'
import '../styles/test-common.css'
defineOptions({ name: 'Aging' })
const {
  vfGroups, adapterCurrents, usePD, pdRatedPower, testMode, fullLoadCurrent, sweepStart, sweepEnd, sweepStep,
  pdRows, qcRows, pdPcts, fastChargeProtocol, ufcsVoltage, ufcsFullLoad, ufcsCurrents, activeCustomGroups, resetCustomGroups,
  channelNames, channelEnabled, activeChannelIndexes, durationHoursInput, coolEnabled, coolMode, coolModeHint, CHART_COLORS,
  saveConfig, setCoolMode, switchMode, autoCalcPoints, autoFillRow,
  pdAutoFillByPower, qcAutoFillByPower, ufcsAutoFillCurrents, onPdRowCheckChange,
  running, statusMsg, testDuration, canStop, progress, records, startTest, stopTest, clearAll, loadBackupRecords, restoreBackupRecords,
  latestTemps, latestV, latestI, connOk, chartCanvas, viChartCanvas, viewFilter, smoothMode, AGING_SMOOTH_MODES, recordFilter, qualityFilter, search, summary, plan,
  segOptions, filteredRecords, pagedRecords, pagedRows, currentPage, pageSize, totalPages, updateChart, fmtTemp, fmtVolt, fmtAmp, fmtElapsed,
  measurementQuality, formatMeasurement, viewingHistory, exportCsv, exportTempChartImage, exporting, exportXlsx,
} = useAgingWorkflow()

const { pdGroupRows, canAddPdGroup, changePdGroup, removePdGroup, appendPdGroup, checkPdGroup } = usePdVoltageGroups({ rows: pdRows, power: pdRatedPower, pcts: pdPcts, fullKey: 'fullLoad', changed: onPdRowCheckChange })
</script>

<style scoped>
.aging {
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}
.parameter-fields { border: 0; padding: 0; margin: 0; min-width: 0; }
.parameter-fields:disabled { opacity: .75; }
.test-instructions { margin-top: 12px; color: var(--text-secondary); font-size: 13px; line-height: 1.6; }
.test-instructions summary { cursor: pointer; }
.test-instructions p { margin: 8px 0 0; }
.plan-warning { color: var(--warning, #f5b844); font-size: 13px; }
.aging-smooth-toggle { display: inline-flex; align-items: center; gap: 5px; margin-left: 10px; color: var(--text-secondary); font-size: 13px; font-weight: 400; }
.aging-smooth-toggle select { height: var(--control-height); min-height: 32px; padding: 0 28px 0 10px; border-radius: var(--radius-control); }
.quality-badge { display: inline-block; padding: 3px 7px; border-radius: var(--radius-full); font-size: 12px; white-space: nowrap; color: var(--text-muted); background: var(--bg-input); }
.quality-badge.ok { color: var(--success); }.quality-badge.failed { color: var(--danger, #ff6868); }.quality-badge.warning { color: var(--warning, #f5b844); }
.ch-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}
.ch-item {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.ch-tag {
  font-size: 12px;
  font-weight: 600;
  font-family: 'Consolas', monospace;
  min-width: 34px;
}
.ch-input {
  flex: 1;
  min-width: 0;
  padding: 4px 8px;
  background: var(--bg-input);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-control);
  color: var(--text-primary);
  height: var(--control-height);
  font-family: var(--font-mono);
  font-size: 13px;
}
.ch-input:disabled { opacity: 0.6; }
.ch-item.ch-disabled { opacity: 0.55; }
.en-label {
  font-size: 11px;
  color: var(--text-secondary, #8b90a0);
  white-space: nowrap;
  gap: 3px;
}
.chart-container {
  position: relative;
  height: 420px;
  width: 100%;
}
.vi-now {
  margin-left: auto;
  font-size: 12px;
  font-family: 'Consolas', monospace;
  color: var(--text-secondary, #8b90a0);
  font-weight: normal;
}
.conn-badge {
  font-size: 12px;
  font-family: 'Consolas', monospace;
  margin-left: auto;
}
.conn-badge.ok { color: var(--success); }
.conn-badge.off { color: var(--text-muted); }
.title-btn { margin-left: 0; }
.aging-seg-filter {
  font-size: 12px;
  margin-left: 0;
  padding: 3px 8px;
  background: var(--bg-input);
  color: var(--text-primary);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-control);
}
.search-bar {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.stage-badge {
  display: inline-block;
  font-size: 11px;
  line-height: 1;
  padding: 3px 8px;
  border-radius: var(--radius-full);
  font-weight: 600;
}
.stage-badge.test { background: var(--accent-bg); color: var(--accent-hover); }
.stage-badge.cool { background: rgba(52, 152, 219, 0.15); color: #3498DB; }
.temp-panel {
  grid-template-columns: repeat(4, 1fr);
}
.temp-panel .stat-value {
  font-family: 'Consolas', monospace;
}
@media (max-width: 768px) {
  .aging { padding: 10px; }
  .ch-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .temp-panel { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 480px) {
  .ch-grid { grid-template-columns: minmax(0, 1fr); }
  .ch-item { min-width: 0; }
  .ch-input { flex: 1 1 0; width: 0; min-width: 0; max-width: 100%; }
}
</style>
