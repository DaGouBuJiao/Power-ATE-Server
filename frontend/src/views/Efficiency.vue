<template>
  <div class="efficiency test-page">
    <h1>效率测试</h1>

    <!-- 参数配置区 -->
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

    <!-- Electronic Load / Test Mode -->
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
        <select aria-label="快充协议" v-model="fastChargeProtocol" class="w-80" @change="onProtocolChange">
          <option value="pd">PD模式</option>
          <option value="qc">QC模式</option>
          <option value="ufcs">UFCS模式</option>
        </select>
      </div>
      
      <!-- 适配器模式: 5点/扫描 radio -->
      <div v-if="!usePD" class="form-row">
        <label class="radio-label"><input type="radio" v-model="testMode" value="points" @change="saveConfig"> {{ adapterPositivePoints.length === 5 ? '5点测试' : '自定义点测试' }}</label>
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
          <label class="chk-label"><input type="checkbox" v-model="adapterNoLoad" @change="saveConfig">0 A 空载（仅测输入功耗）</label>
          <label v-for="(pt, i) in adapterPositivePoints" :key="i" class="chk-label cur-point-item">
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

      <!-- PD Config -->
      <div v-if="usePD && fastChargeProtocol === 'pd'" class="pd-config">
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
          <table class="pd-cur-table pd-shared-table">
            <thead>
              <tr>
                <th scope="col">电压</th>
                <th scope="col" v-for="(pct, j) in pdPcts" :key="j">
                  <label class="pct-label">
                    <input type="checkbox" v-model="pct.checked" @change="onPctCheckChange(j)">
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
                <template v-for="(pct, j) in pdPcts" :key="j">
                  <td v-if="pct.val !== 0 || index === 0"
                    :rowspan="pct.val === 0 ? pdGroupRows.length : undefined"
                    :class="{ 'pd-shared-no-load': pct.val === 0, 'pd-shared-no-load-disabled': pct.val === 0 && (!pct.checked || !hasSelectedPdGroup) }"
                    :aria-label="pct.val === 0 ? '共享空载：关闭 CC，每个交流输入工况仅测一次' : undefined"
                    :aria-disabled="pct.val === 0 ? !pct.checked || !hasSelectedPdGroup : undefined">
                    <div v-if="pct.val === 0" class="pd-shared-no-load-content">
                      <span>共享空载</span>
                      <span class="pd-shared-no-load-mode">CC 关闭</span>
                    </div>
                    <input v-else :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" v-model.number="row.currents[j]" type="number" step="any" class="pd-cell-input" :disabled="!row.checked || !pct.checked" @input="onCurCellChange(row, j)" @change="onCurCellChange(row, j)">
                  </td>
                </template>
                <td>
                  <input :aria-label="`${row.v}V 满载电流 (A)`" v-model.number="row.fullLoad" type="number" step="any" class="pd-full-input" :disabled="!row.checked" @input="autoFillRow(row)" @change="saveConfig">
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <button v-if="pdRatedPower === 0" type="button" class="btn btn-sm btn-outline" style="margin-top: 12px" :disabled="!canAddPdGroup" @click="appendPdGroup">增加组数</button>
      </div>

      <!-- QC Config -->
      <div v-if="usePD && fastChargeProtocol === 'qc'" class="pd-config">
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
                    <input type="checkbox" v-model="pct.checked" @change="onPctCheckChange(j)">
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
                    <input :aria-label="`选择 ${row.v}V 电压档`" type="checkbox" v-model="row.checked" @change="onPdRowCheckChange(row)"> {{ row.v }}V
                  </label>
                </td>
                <td v-for="(pct, j) in pdPcts" :key="j">
                  <input v-if="pct.val === 0" :aria-label="`${row.v}V 0% 负载电流 (A)`" value="0" readonly type="number" class="pd-cell-input" :disabled="!row.checked || !pct.checked">
                  <input v-else :aria-label="`${row.v}V ${pct.val * 100}% 负载电流 (A)`" v-model.number="row.currents[j]" type="number" step="any" class="pd-cell-input" :disabled="!row.checked || !pct.checked" @input="onCurCellChange(row, j)" @change="onCurCellChange(row, j)">
                </td>
                <td>
                  <input :aria-label="`${row.v}V 满载电流 (A)`" v-model.number="row.fullLoad" type="number" step="any" class="pd-full-input" :disabled="!row.checked" @input="autoFillRow(row)" @change="saveConfig">
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- UFCS Config -->
      <div v-if="usePD && fastChargeProtocol === 'ufcs'" class="pd-config">
        <div class="pd-config-header">
          <span>快充协议 (UFCS) — 电流设置</span>
        </div>
        <div class="form-row" style="margin-bottom: 8px;">
          <label>UFCS电压:</label>
          <input aria-label="UFCS 电压 (mV)" v-model.number="ufcsVoltage" type="number" step="100" min="3000" max="20000" class="w-80" @change="onUfcsVoltageChange">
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
                    <input type="checkbox" v-model="pct.checked" @change="onPctCheckChange(j)">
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
                  <input v-if="pct.val === 0" aria-label="UFCS 0% 负载电流 (A)" value="0" readonly type="number" class="pd-cell-input" :disabled="!pct.checked">
                  <input v-else :aria-label="`UFCS ${pct.val * 100}% 负载电流 (A)`" v-model.number="ufcsCurrents[j]" type="number" step="any" class="pd-cell-input" :disabled="!pct.checked" @change="onUfcsCellChange(j)">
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

    <!-- Additional Options -->
    <div class="card">
      <button class="card-title section-toggle" type="button" :aria-expanded="additionalOptionsExpanded" aria-controls="efficiency-additional-options" @click="additionalOptionsExpanded = !additionalOptionsExpanded">
        <span aria-hidden="true">{{ additionalOptionsExpanded ? '▼' : '▶' }}</span>
        <span>附加测量选项</span>
      </button>
      <div id="efficiency-additional-options" v-show="additionalOptionsExpanded" style="margin-top: 8px;">
      <div class="form-row">
        <label class="chk-label"><input type="checkbox" v-model="useWarmup" @change="saveConfig"> 满载老化后开始测试</label>
        <span v-if="useWarmup" class="inline-fields">
          <label>最小老化</label>
          <input aria-label="最小老化时间 (s)" v-model.number="minAgingTime" type="number" min="600" step="10" class="w-70" @change="saveConfig">
          <span class="unit">s</span>
        </span>
      </div>
      <div v-if="useWarmup && usePD" class="form-row">
        <label>老化电压({{ fastChargeProtocol.toUpperCase() }})</label>
        <input aria-label="老化电压 (V)" v-model.number="pdVoltage" type="number" min="5" max="48" step="1" class="w-70" @change="onAgingVoltageChange">
        <span class="unit">V</span>
        <label>老化电流</label>
        <input aria-label="老化电流 (A)" v-model.number="pdCurrent" type="number" min="0.1" step="0.1" class="w-70" @change="onAgingCurrentChange">
        <span class="unit">A</span>
      </div>
      <div v-if="useWarmup && !usePD" class="form-row">
        <label>老化电流</label>
        <input :value="fullLoadCurrent" type="number" class="w-70" readonly aria-label="适配器老化电流 (A)">
        <span class="unit">A</span>
      </div>
      <div class="form-row">
        <label class="chk-label"><input type="checkbox" v-model="useInteg" @change="saveConfig"> 自动轻载积分（推荐）</label>
        <span v-if="useInteg" class="inline-fields">
          <label>最大积分窗口</label>
          <input aria-label="最大积分窗口 (s)" v-model.number="integWait" type="number" min="1" max="120" class="w-70" @change="saveConfig">
          <span class="unit">s</span>
        </span>
      </div>
      <details class="test-instructions">
        <summary>测试说明</summary>
        <p>中、重载先测，轻载和输入波动的积分点最后测。</p>
        <p>自动积分先比较短窗口，不一致再延长。</p>
        <p>满载预热最多等待 1800s。</p>
      </details>
      </div>
    </div>

    <!-- 测试控制 -->
    <div class="card controls-card">
      <div class="controls-left">
        <button class="btn btn-green btn-start" :disabled="!canStartTest" @click="startTest">▶ 开始效率测试</button>
        <button class="btn btn-red btn-stop" :disabled="!canStopTest" @click="stopTest">停止测试</button>
        <button class="btn btn-green btn-sm btn-export-xlsx" :disabled="exporting" @click="exportXLSX">导出XLSX</button>
      </div>
      <div class="controls-right">
        <span v-if="testDuration" class="test-timer">⏱ {{ testDuration }}</span>
        <TestBackups
          type="efficiency"
          label="效率测试"
          :running="running"
          @load="loadBackupRecords"
          @clear="restoreBackupRecords"
        />
      </div>
    </div>

    <!-- 进度条 -->
    <div v-if="running || progress.total > 0" class="card progress-card">
      <div class="progress-info">
        <span>{{ progress.current }} / {{ progress.total }}</span>
        <span class="pct">{{ progressPct }}%</span>
      </div>
      <div class="progress-bar" role="progressbar" aria-label="效率测试进度" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="progressPct">
        <div class="progress-fill" :style="{ width: progressPct + '%' }"></div>
      </div>
    </div>

    <!-- 状态栏 -->
    <div v-if="statusMsg" class="status-bar" role="status" aria-live="polite">{{ statusMsg }}</div>

    <!-- 实时测量数据 -->
    <div class="card">
      <h2 class="card-title">实时测量数据 <span v-if="latestNoLoad" class="no-load-label">{{ latestNoLoad.label }}</span></h2>
      <div class="meas-grid">
        <div class="meas-item"><div class="meas-label">Pin (W)</div><div class="meas-value" :class="{pin: latestMeas?.pin != null}">{{ fmt(latestMeas?.pin, 3) }}</div></div>
        <div class="meas-item"><div class="meas-label">{{ latestNoLoad && !latestNoLoad.adapter ? 'KM003C 实测 (V)' : 'Vout (V)' }}</div><div class="meas-value" :class="{vout: recordVoltage(latestMeas) != null}">{{ fmt(recordVoltage(latestMeas), 3) }}</div></div>
        <div class="meas-item"><div class="meas-label">Iout (A)</div><div class="meas-value" :class="{iout: !latestNoLoad && latestMeas?.iout != null}">{{ fmt(latestNoLoad ? null : latestMeas?.iout, 3) }}</div></div>
        <div class="meas-item"><div class="meas-label">Pout (W)</div><div class="meas-value" :class="{pout: !latestNoLoad && latestMeas?.pout != null}">{{ fmt(latestNoLoad ? null : latestMeas?.pout, 3) }}</div></div>
        <div class="meas-item"><div class="meas-label">Eff (%)</div><div class="meas-value" :class="{eff: !latestNoLoad && latestMeas?.eff != null}">{{ latestNoLoad ? '' : fmt(latestMeas?.eff, 2) }}</div></div>
        <div v-if="hasTHD" class="meas-item"><div class="meas-label">THD (%)</div><div class="meas-value thd-val">{{ fmt(latestMeas?.thd, 2) }}</div></div>
        <div v-if="hasTHD" class="meas-item"><div class="meas-label">PF</div><div class="meas-value pf-val">{{ fmt(latestMeas?.pf, 3) }}</div></div>
      </div>
    </div>

    <!-- 效率图表 -->
    <div class="card">
      <h2 class="card-title">
        效率曲线 <span v-if="records.length" class="chart-point-count">({{ chartPointCount }}点)</span>
        <select aria-label="筛选效率曲线电压" v-if="pdVoltOptions.length > 1" v-model="pdVoltFilter" class="pd-volt-filter" @change="updateChart">
          <option value="">PD电压: 全部</option>
          <option v-for="v in pdVoltOptions" :key="v" :value="v">{{ v }}V</option>
        </select>
        <button type="button" class="btn btn-gray btn-sm export-link view-chart-export" @click="exportChartPNG">导出图片</button>
      </h2>
      <div class="chart-container">
        <canvas role="img" aria-label="效率曲线，详细数值见测试记录" ref="chartCanvas"></canvas>
        <div v-if="chartPointCount === 0" class="chart-empty">
          <div aria-hidden="true" class="chart-empty-icon">📊</div>
          <div>{{ records.length ? '暂无可绘制数据，需有效设定电流和效率' : '暂无数据，请先运行测试' }}</div>
        </div>
      </div>
    </div>

    <!-- 测试记录表格 -->
    <div class="card">
      <h2 class="card-title">
        测试记录 <span class="record-count">共 {{ records.length }} 条</span>
        <span class="scroll-buttons">
          <button class="btn btn-gray btn-sm scroll-btn" @click="scrollTableTop" title="跳到顶部" aria-label="跳到记录顶部">↑</button>
          <button class="btn btn-gray btn-sm scroll-btn" @click="scrollTableBottom" title="跳到底部" aria-label="跳到记录底部">↓</button>
        </span>
      </h2>

      <!-- 筛选 -->
      <div class="search-bar">
        <select aria-label="筛选输入电压组" v-model="filterVF" class="filter-select">
          <option value="">全部电压组</option>
          <option v-for="v in vfFilterOptions" :key="v" :value="v">{{ v }}</option>
        </select>
      </div>

      <!-- 表格 -->
      <div aria-label="测试记录" role="region" tabindex="0" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col" class="th-check"><input type="checkbox" :checked="allSelected" @change="toggleSelectAll" aria-label="选择当前页全部记录"></th>
              <th scope="col" :aria-sort="sortKey == null ? 'ascending' : 'none'"><button type="button" class="table-sort" aria-label="按输入电压、输出电压、输出电流升序排列" title="恢复默认条件排序" @click="sortBy('n')">序号<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey == null}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'ac_v' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('ac_v')">AC (V)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='ac_v'&&sortDir===1, desc: sortKey==='ac_v'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'ac_f' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('ac_f')">f (Hz)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='ac_f'&&sortDir===1, desc: sortKey==='ac_f'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'pd_v' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('pd_v')">Vset (V)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='pd_v'&&sortDir===1, desc: sortKey==='pd_v'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'cur' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('cur')">Iset (A)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='cur'&&sortDir===1, desc: sortKey==='cur'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'pin' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('pin')">Pin (W)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='pin'&&sortDir===1, desc: sortKey==='pin'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'vout' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('vout')">Vout (V)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='vout'&&sortDir===1, desc: sortKey==='vout'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'iout' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('iout')">Iout (A)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='iout'&&sortDir===1, desc: sortKey==='iout'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'pout' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('pout')">Pout (W)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='pout'&&sortDir===1, desc: sortKey==='pout'&&sortDir===-1}"></span></button></th>
              <th scope="col" :aria-sort="sortKey === 'eff' ? (sortDir === 1 ? 'ascending' : 'descending') : 'none'"><button type="button" class="table-sort" @click="sortBy('eff')">Eff (%)<span aria-hidden="true" class="sort-arrow" :class="{asc: sortKey==='eff'&&sortDir===1, desc: sortKey==='eff'&&sortDir===-1}"></span></button></th>
              <th scope="col" v-if="hasTHD">THD</th>
              <th scope="col" v-if="hasTHD">PF</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="{ record: r, ordinal, sourceIndex } in pagedRows" :key="`${sourceIndex}-${r.n}`" :data-n="r.n" :data-ordinal="ordinal"
                :class="{ 'measurement-failed': rowQuality(r).level === 'failed', 'measurement-warning': rowQuality(r).level === 'warning', selected: selectedIds.has(r.n) }"
                :title="rowTooltip(r, buildRowTip(r))"
                @dblclick="copyRow(r, ordinal)"
                @contextmenu.prevent="onRowContextmenu($event, r, ordinal)">
              <td class="td-check"><input type="checkbox" :checked="selectedIds.has(r.n)" @change="toggleSelect(r.n)" :aria-label="`选择第${ordinal}条记录`"></td>
              <td>{{ ordinal }}</td>
              <td>{{ r.ac_v }}</td>
              <td>{{ r.ac_f }}</td>
              <td><span v-if="noLoadView(r)" class="no-load-setting"><span class="no-load-label">{{ noLoadView(r).label }}</span><span v-if="noLoadView(r).targetVoltage != null">{{ noLoadView(r).targetVoltage }} V</span></span><template v-else>{{ r.pd_v != null ? r.pd_v + 'V' : '--' }}</template></td>
              <td>{{ noLoadView(r) ? '0.00' : fmt(r.cur, 2) }}</td>
              <td>{{ fmt(r.pin, 3) }}</td>
              <td :title="noLoadView(r) && !noLoadView(r).adapter ? 'KM003C 实际回读电压' : ''">{{ fmt(recordVoltage(r), 3) }}</td>
              <td>{{ fmt(noLoadView(r) ? null : r.iout, 3) }}</td>
              <td>{{ fmt(noLoadView(r) ? null : r.pout, 3) }}</td>
              <td class="eff-cell">
                <span v-if="rowQuality(r).level !== 'none'" class="measurement-badge" :class="rowQuality(r).level"
                      :title="rowQuality(r).label + '：' + rowQuality(r).reason" role="img"
                      :aria-label="rowQuality(r).label + '：' + rowQuality(r).reason" tabindex="0">{{ rowQuality(r).level === 'failed' ? '×' : '!' }}</span>
                {{ noLoadView(r) ? '' : r.protected ? '⚠保护' : fmt(r.eff, 2) }}
              </td>
              <td v-if="hasTHD">{{ fmt(r.thd, 2) }}</td>
              <td v-if="hasTHD">{{ fmt(r.pf, 3) }}</td>
            </tr>
          </tbody>
          <tbody v-if="pagedRecords.length === 0">
            <tr><td :colspan="visibleColCount" class="empty-row">
              <div aria-hidden="true" class="empty-icon">📋</div>
              <div>{{ records.length ? '没有符合筛选条件的记录' : '暂无测试记录' }}</div>
            </td></tr>
          </tbody>
        </table>
      </div>

      <!-- 分页 -->
      <div v-if="filteredRecords.length > pageSize" class="pagination">
        <button class="btn btn-gray btn-sm" :disabled="currentPage <= 1" @click="currentPage--">上一页</button>
        <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
        <button class="btn btn-gray btn-sm" :disabled="currentPage >= totalPages" @click="currentPage++">下一页</button>
        <select aria-label="每页记录条数" v-model.number="pageSize" class="page-size-select">
          <option :value="10">10条/页</option>
        </select>
      </div>

      <!-- 批量删除 -->
      <div v-if="selectedIds.size > 0" class="batch-bar">
        <span>已选 {{ selectedIds.size }} 条</span>
        <button class="btn btn-red btn-sm" @click="batchDelete">批量删除选中</button>
        <button class="btn btn-gray btn-sm" @click="selectedIds.clear()">取消</button>
      </div>

      <!-- 统计摘要 -->
      <div class="stats-panel">
        <div class="stat-item"><div class="stat-label">点数</div><div class="stat-value cnt">{{ stats.cnt }}</div></div>
        <div class="stat-item"><div class="stat-label">最低效率</div><div class="stat-value min">{{ stats.cnt ? stats.min.toFixed(2) + '%' : '--' }}</div></div>
        <div class="stat-item"><div class="stat-label">最高效率</div><div class="stat-value max">{{ stats.cnt ? stats.max.toFixed(2) + '%' : '--' }}</div></div>
        <div class="stat-item"><div class="stat-label">平均效率</div><div class="stat-value avg">{{ stats.cnt ? (stats.sum / stats.cnt).toFixed(2) + '%' : '--' }}</div></div>
      </div>

      <!-- 电压分组统计 -->
      <div v-if="groupStats.length" class="group-stats">
        <div class="group-stats-title">电压组分组统计</div>
        <div class="group-stats-grid">
          <div v-for="g in groupStats" :key="g.label" class="group-card">
            <div class="group-card-title">{{ g.label }} ({{ g.count }}点)</div>
            <div class="group-card-stats">
              <span>最低: <span class="g-val min">{{ g.effMin != null ? g.effMin.toFixed(2) : '--' }}%</span></span>
              <span>最高: <span class="g-val max">{{ g.effMax != null ? g.effMax.toFixed(2) : '--' }}%</span></span>
              <span>均值: <span class="g-val avg">{{ g.effAvg != null ? g.effAvg.toFixed(2) : '--' }}%</span></span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 右键上下文菜单 -->
    <div v-if="ctxMenu.visible" class="ctx-menu" :style="{ top: ctxMenu.y + 'px', left: ctxMenu.x + 'px' }" @click.stop>
      <div class="ctx-menu-item" @click="ctxEditCell">&#9998; 编辑此单元格</div>
      <div class="ctx-menu-item" @click="ctxCopyRow">&#9112; 复制此行数据</div>
      <div class="ctx-menu-item" @click="ctxDuplicateRow">&#9112; 插入副本</div>
      <div class="ctx-menu-sep"></div>
      <div class="ctx-menu-item ctx-danger" @click="ctxDeleteRow">&#10006; 删除此行</div>
    </div>

    <!-- 删除撤销 Toast -->
    <div v-if="undoToast.visible" class="undo-toast">
      <span>{{ undoToast.text }}</span>
      <button class="undo-btn" @click="undoDelete">撤销</button>
      <button class="undo-close" @click="dismissUndo">&times;</button>
    </div>
  </div>
</template>

<script setup>
import PdVoltageGroup from '../components/PdVoltageGroup.vue'
import { usePdVoltageGroups } from '../composables/usePdVoltageGroups.js' 
import { ref, computed, onMounted, onUnmounted, onActivated, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { useAPI } from '../composables/useAPI.js'
import { useTestStore } from '../stores/test.js'
import { useDeviceStore } from '../stores/device.js'
import { useToast } from '../composables/useToast.js'
import { useUISync } from '../composables/useUISync.js'
import { useConfirm } from '../composables/useConfirm.js'
import { useSSE } from '../composables/useSSE.js'
import { useShortcuts } from '../composables/useShortcuts.js'
import { copyTableToClipboard, copyTextToClipboard } from '../utils/exporter.js'
import { useSingleTestSession } from '../features/tests/useSingleTestSession.js'
import { useTestRecords } from '../features/tests/useTestRecords.js'
import { useTestExport } from '../features/tests/useTestExport.js'
import { createGroupStatistics } from '../features/tests/groupStatistics.js'
import { formatEfficiencyNumber } from '../features/tests/efficiencyPresentation.js'
import { efficiencyNoLoadView as noLoadView } from '../utils/efficiencyNoLoad.js'
import { createEfficiencyState, EFFICIENCY_PCTS as PD_PCTS } from '../features/tests/efficiency/state.js'
import { createEfficiencyForm } from '../features/tests/efficiency/form.js'
import { createEfficiencyConfiguration } from '../features/tests/efficiency/configuration.js'
import { createEfficiencyProtocols } from '../features/tests/efficiency/protocols.js'
import { createEfficiencyExecution } from '../features/tests/efficiency/execution.js'
import { createEfficiencyResults } from '../features/tests/efficiency/results.js'
import { createEfficiencyTable } from '../features/tests/efficiency/table.js'
import { createEfficiencyChart } from '../features/tests/efficiency/chart.js'
import { createEfficiencyRecordActions } from '../features/tests/efficiency/recordActions.js'
import { efficiencyStats, efficiencyOutlierBounds, efficiencyVfFilterOptions, efficiencyPdVoltOptions } from '../features/tests/efficiency/statistics.js'
import { buildLabel, buildRowTip } from '../features/tests/efficiency/model.js'
import TestBackups from '../components/TestBackups.vue'
import '../styles/test-common.css'

defineOptions({ name: 'Efficiency' })
const { get, post } = useAPI()
const testStore = useTestStore(), deviceStore = useDeviceStore()
const { showToast } = useToast(), { confirm } = useConfirm()
const route = useRoute()
const { on: onShortcut } = useShortcuts({ isActive: () => route.name === 'efficiency' })
const state = createEfficiencyState()
const { vfGroups, adapterCurrents, usePD, pdVoltage, pdCurrent, pdRatedPower, useWarmup, minAgingTime, useInteg, integWait, testMode, fullLoadCurrent, sweepStart, sweepEnd, sweepStep, pdPcts, pdRows, qcRows, fastChargeProtocol, ufcsVoltage, ufcsFullLoad, ufcsCurrents } = state
const additionalOptionsExpanded = ref(false)
const form = createEfficiencyForm({ ...state, PD_PCTS })
const configuration = createEfficiencyConfiguration({ state, form, publish: params => publishEfficiencyParams(params) })
const { publishParams: publishEfficiencyParams } = useUISync('efficiency', params => configuration.applyShared(params))
const saveConfig = configuration.save
const { switchMode, initializeAging, onProtocolChange, onUfcsVoltageChange, autoCalcPoints, autoFillRow, onCurCellChange, onPctCheckChange, qcAutoFillByPower, ufcsAutoFillCurrents, onUfcsCellChange, pdAutoFillByPower, onPdRowCheckChange, onAgingVoltageChange, onAgingCurrentChange } = createEfficiencyProtocols({ state, saveConfig, showToast, hasSaved: configuration.hasSaved })

const records = ref([]), latestMeas = ref(null), hasTHD = ref(false)
const adapterPositivePoints = computed(() => adapterCurrents.value.filter(point => Number(point.value) !== 0))
const adapterNoLoad = computed({
  get: () => adapterCurrents.value.some(point => Number(point.value) === 0 && point.checked),
  set: checked => {
    const zeros = adapterCurrents.value.filter(point => Number(point.value) === 0)
    if (zeros.length) zeros.forEach(point => { point.checked = checked })
    else if (checked) adapterCurrents.value.push({ checked: true, value: 0 })
  },
})
const latestNoLoad = computed(() => noLoadView(latestMeas.value))
const recordVoltage = record => { const noLoad = noLoadView(record); return noLoad ? noLoad.voltage : record?.vout }
let pageDisposed = false
const pdVoltFilter = ref(''), selectedIds = ref(new Set())
const chartCanvas = ref(null), chartPointCount = ref(0), groupStats = ref([])
const fmt = formatEfficiencyNumber
const table = createEfficiencyTable({ records, buildLabel, efficiencyVfFilterOptions, efficiencyPdVoltOptions, selectedIds, efficiencyStats, efficiencyOutlierBounds, showToast })
const { sortBy, rowQuality, rowTooltip, checkDataIntegrity, filterVF, sortKey, sortDir, currentPage, pageSize, filteredRecords, totalPages, pagedRecords, pagedRows, vfFilterOptions, pdVoltOptions, allSelected, stats } = table
const visibleColCount = computed(() => 11 + (hasTHD.value ? 2 : 0))
const chartController = createEfficiencyChart({ chartCanvas, records, buildLabel, chartPointCount, pdVoltFilter })
const { initChart, updateChart, exportChartPNG } = chartController
const groupStatistics = createGroupStatistics({ get, readRecords: () => records.value, readTaskId: () => testStore.task.id, writeGroups: value => { if (!pageDisposed) groupStats.value = value } })
const fetchGroupStats = () => groupStatistics.load()
function receiveLiveRecord(row) { recordActions.noteLiveRecord(row); results.onDataPoint(row) }
const session = useSingleTestSession('efficiency', { onRecord: receiveLiveRecord, reload: () => loadSnapshot(), onDone: () => execution.onTestDone(), events: {
  data: receiveLiveRecord, measurement: row => { if (row) { latestMeas.value = row; if (row.thd != null) hasTHD.value = true } },
} })
const { running, statusMsg, testDuration, canStop: canStopTest, progress } = session
const canStartTest = computed(() => !testStore.running)
const progressPct = computed(() => progress.value.total > 0 ? Math.round(progress.value.current / progress.value.total * 100) : 0)
const results = createEfficiencyResults({ records, latestMeas, hasTHD, selectedIds, chartController, fetchGroupStats, configuration, form, statusMsg, showToast, get, post, copyTableToClipboard, refreshRecords: () => recordActions.refresh(), readDisplayRows: () => table.sortedRows.value, isActive: () => !pageDisposed })
const { loadBackupRecords, restoreBackupRecords, genMockData, copyTableData } = results
useTestRecords('efficiency', { records }) // Shared route record-count observer.
async function loadSnapshot() { await recordActions.refresh() }
const execution = createEfficiencyExecution({ state, form, session, records, chartController, hasTHD, selectedIds, confirm, discardBackup: results.discardBackup, fetchGroupStats })
const { startTest, stopTest } = execution
const recordActions = createEfficiencyRecordActions({ confirm, records, replaceRecords: results.replaceRecords, showToast, get, post, copyTextToClipboard, selectedIds, allSelected, pagedRecords, statusMsg, readDisplayRows: () => table.sortedRows.value, isBusy: () => testStore.running, readTaskId: () => testStore.task.id })
const { onMessage: onRecordsMessage } = useSSE()
const offRecordsSync = onRecordsMessage('records_sync', data => { if (data?.test_type === 'efficiency') recordActions.refresh() })
const { onRowContextmenu, closeCtxMenu, ctxEditCell, ctxCopyRow, ctxDuplicateRow, ctxDeleteRow, undoDelete, dismissUndo, toggleSelect, toggleSelectAll, batchDelete, copyRow, ctxMenu, undoToast } = recordActions
const { exporting, exportXlsx: exportXLSX } = useTestExport('efficiency', showToast)

async function resetAllConfig() {
  if (!await confirm('确定要重置所有配置为默认值吗？')) return
  const keys = []
  for (let i = 0; i < localStorage.length; i++) { const key = localStorage.key(i); if (key && (key.startsWith('eff_') || key === 'config_efficiency')) keys.push(key) }
  keys.forEach(key => localStorage.removeItem(key))
  configuration.reset(); initializeAging(); pdVoltFilter.value = ''; showToast('已重置所有配置为默认值', 'success')
}
function scrollTableTop() { document.querySelector('.table-wrap')?.scrollTo({ top: 0, behavior: 'smooth' }) }
function scrollTableBottom() { const table = document.querySelector('.table-wrap'); table?.scrollTo({ top: table.scrollHeight, behavior: 'smooth' }) }
function printTable() { window.print() }
const shortcutCleanups = []
function closeMenuOnClick() { if (ctxMenu.value.visible) closeCtxMenu() }
onMounted(async () => {
  configuration.load()
  initializeAging()
  await loadSnapshot(); await nextTick()
  if (pageDisposed) return
  initChart()
  document.addEventListener('click', closeMenuOnClick)
  const handlers = { copyTable: copyTableData, selectAll: toggleSelectAll, deleteSelected: () => { if (selectedIds.value.size) batchDelete() }, exportChart: exportChartPNG, stopTest, printTable, checkIntegrity: checkDataIntegrity,
    toggleTestMode: () => { testMode.value = testMode.value === 'points' ? 'sweep' : 'points'; showToast('测试模式: ' + testMode.value, 'info') }, resetConfig: resetAllConfig, genMock: genMockData,
    connectPD: () => { window.location.href = '/pd-test' }, navigateUp: () => document.querySelector('.table-wrap')?.scrollBy({ top: -40, behavior: 'smooth' }), navigateDown: () => document.querySelector('.table-wrap')?.scrollBy({ top: 40, behavior: 'smooth' }) }
  for (const [name, handler] of Object.entries(handlers)) shortcutCleanups.push(onShortcut(name, handler))
})
onActivated(() => {
  loadSnapshot()
  get('/api/status').then(snapshot => { if (pageDisposed || !snapshot) return; deviceStore.updateModels(snapshot.device_models); for (const [name, connected] of Object.entries(snapshot.devices || {})) deviceStore.updateStatus(name, connected) }).catch(() => {})
})
onUnmounted(() => {
  pageDisposed = true
  offRecordsSync(); recordActions.dispose(); chartController.dispose(); configuration.dispose(); table.dispose()
  document.removeEventListener('click', closeMenuOnClick); shortcutCleanups.forEach(cleanup => cleanup())
})
watch([filterVF, pageSize], () => { currentPage.value = 1 })

const { pdGroupRows, canAddPdGroup, changePdGroup, removePdGroup, appendPdGroup, checkPdGroup } = usePdVoltageGroups({ rows: pdRows, power: pdRatedPower, pcts: pdPcts, fullKey: 'fullLoad', changed: onPdRowCheckChange })
const hasSelectedPdGroup = computed(() => pdGroupRows.value.some(row => row.checked))
</script>

<style scoped>
.pd-shared-table .pd-row-disabled { opacity: 1; }
.pd-shared-table .pd-row-disabled > td:not(.pd-shared-no-load) { opacity: 0.55; }
.pd-shared-table .pd-shared-no-load { vertical-align: middle; background: var(--accent-bg); }
.pd-shared-no-load-content { display: flex; flex-direction: column; align-items: center; gap: 4px; color: var(--text-primary); font-family: var(--font-sans); font-weight: 600; }
.pd-shared-no-load-mode { color: var(--text-secondary); font-size: 12px; font-weight: 500; }
.pd-shared-table .pd-shared-no-load-disabled { background: transparent; }
.pd-shared-no-load-disabled .pd-shared-no-load-content { opacity: 0.4; }
.test-instructions { margin-top: 12px; color: var(--text-secondary); font-size: 13px; line-height: 1.6; }
.test-instructions summary { cursor: pointer; }
.test-instructions p { margin: 8px 0 0; }
.efficiency {
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}
.w-60 { width: 60px; }
.inline-fields { display: contents; }
.progress-card { padding: 12px 20px; }
.progress-info {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-secondary, #8b90a0);
  margin-bottom: 6px;
}
.progress-info .pct { color: var(--accent); font-weight: 600; }
.progress-bar {
  width: 100%;
  height: 8px;
  background: var(--bg-input);
  border-radius: var(--radius-full);
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--accent-strong), var(--accent));
  transition: width 0.3s ease;
  border-radius: var(--radius-full);
}
.meas-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 12px;
}
.meas-item {
  background: var(--bg-elevated);
  border-radius: var(--radius-card);
  padding: 10px 14px;
  border: 1px solid var(--border-subtle);
}
.meas-label {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 6px;
}
.meas-value {
  font-size: 18px;
  font-weight: 600;
  font-family: var(--font-mono);
  color: var(--text-primary, #e8eaf0);
}
.meas-value.pin { color: var(--danger); }
.meas-value.vout { color: var(--info); }
.meas-value.iout { color: var(--success); }
.meas-value.pout { color: var(--warning); }
.meas-value.eff { color: var(--accent); }
.meas-value.thd-val { color: var(--warning); }
.meas-value.pf-val { color: #1abc9c; }
.export-link {
  font-size: 11px;
  color: var(--accent-hover);
  text-decoration: none;
  margin-left: 8px;
  text-transform: none;
  letter-spacing: 0;
}
.export-link:hover { text-decoration: underline; }
.pd-volt-filter {
  font-size: 11px;
  padding: 4px 8px;
  background: var(--bg-input);
  color: var(--text-primary, #e8eaf0);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-control);
  margin-left: 8px;
}
.chart-container {
  position: relative;
  min-height: 300px;
  height: 450px;
  max-height: 500px;
  width: 100%;
}
.table-actions { margin-left: auto; display: flex; gap: 6px; }
.search-bar {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.search-input { flex: 1; min-width: 180px; }
.filter-select { min-width: 120px; }
.sep { font-size: 11px; color: var(--text-muted); }
th:hover { color: var(--text-primary, #e8eaf0); }
th:first-child, td:first-child { text-align: center; }
.td-check, .th-check { width: 32px; text-align: center; }
tbody tr.measurement-failed, tbody tr.measurement-failed:hover { background: var(--danger-bg); }
tbody tr.measurement-warning, tbody tr.measurement-warning:hover { background: var(--warning-bg); }
tbody tr.selected { background: var(--accent-bg); }
.eff-cell { font-weight: 600; color: var(--accent-hover); }
.measurement-badge { display: inline-flex; justify-content: center; align-items: center; width: 16px; height: 16px; margin-right: 4px; border: 1px solid currentColor; border-radius: 50%; font-size: 12px; line-height: 1; vertical-align: middle; }
.measurement-badge.failed { color: var(--danger); }
.measurement-badge.warning { color: var(--warning); }
.no-load-setting { display: inline-flex; flex-direction: column; align-items: flex-start; gap: 4px; }
.no-load-label { color: var(--info); font-family: var(--font-ui, inherit); font-size: 13px; font-weight: 600; white-space: nowrap; }
.card-title > .no-load-label { margin-left: 10px; }
.sort-arrow { display: inline-block; width: 0; height: 0; margin-left: 4px; }
.sort-arrow.asc { border-left: 3px solid transparent; border-right: 3px solid transparent; border-bottom: 5px solid var(--accent); vertical-align: middle; }
.sort-arrow.desc { border-left: 3px solid transparent; border-right: 3px solid transparent; border-top: 5px solid var(--accent); vertical-align: middle; }
.batch-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding: 8px 12px;
  background: var(--accent-bg);
  border-radius: var(--radius-control);
  font-size: 12px;
  color: var(--text-secondary, #8b90a0);
}
.group-stats { margin-top: 14px; }
.group-stats-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary, #8b90a0);
  margin-bottom: 8px;
}
.group-stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 10px;
}
.group-card {
  background: var(--bg-elevated);
  border-radius: var(--radius-card);
  padding: 10px 14px;
  border: 1px solid var(--border-subtle);
}
.group-card-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary, #e8eaf0);
  margin-bottom: 6px;
}
.group-card-stats {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: var(--text-muted, #8389a0);
}
.g-val { font-weight: 600; }
.g-val.min { color: var(--danger); }
.g-val.max { color: var(--success); }
.g-val.avg { color: var(--info); }
@media (max-width: 768px) {
  .meas-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .stats-panel { grid-template-columns: repeat(2, 1fr); }
  .group-stats-grid { grid-template-columns: 1fr; }
  .params-card, .controls-card { padding: 12px !important; }
  .test-table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
  .pd-table-wrap { overflow-x: auto !important; -webkit-overflow-scrolling: touch; }
}
.mobile-view .pd-table-wrap,
.mobile-view .pd-cur-table {
  overflow-x: auto !important;
  -webkit-overflow-scrolling: touch;
}

.radio-label {
  display: inline-flex; align-items: center; gap: 4px;
  font-size: 12px; color: var(--text-secondary, #8b90a0);
  cursor: pointer; margin-right: 8px;
}
.radio-label input[type="radio"] { cursor: pointer; accent-color: var(--accent); }
.mode-section { margin-top: 8px; }

/* 电流点行 */

/* PD config */
.pd-config {
  margin-top: 12px;
  border-top: 1px solid var(--border-default);
  padding-top: 12px;
}
.pd-config-header {
  display: flex; justify-content: space-between; align-items: center;
  flex-wrap: wrap; gap: 6px; margin-bottom: 8px;
  font-size: 12px; color: var(--accent-hover);
}
.pd-cur-table th:hover { color: var(--text-secondary, #8b90a0); }
.pd-cur-table td {
  padding: 2px; text-align: center;
  border: 1px solid var(--border-default);
}
.pd-hint {
  font-size: 11px; color: var(--text-muted, #8389a0); margin-top: 6px;
}

/* ── 列显隐面板 ── */
.col-toggle-wrap { position: relative; }
.col-toggle-panel {
  position: absolute;
  top: 100%;
  right: 0;
  z-index: 100;
  background: var(--bg-elevated);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-card);
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 120px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.3);
}
.col-toggle-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-secondary, #8b90a0);
  cursor: pointer;
  white-space: nowrap;
}
.col-toggle-item input[type="checkbox"] { cursor: pointer; accent-color: var(--accent); }

/* ── 右键上下文菜单 ── */
.ctx-menu {
  position: fixed;
  z-index: 10001;
  background: var(--bg-elevated);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-control);
  padding: 6px 0;
  min-width: 160px;
  box-shadow: 0 4px 20px rgba(0,0,0,0.4);
  animation: ctx-fadeIn 0.12s ease;
}
@keyframes ctx-fadeIn {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 1; transform: translateY(0); }
}
.ctx-menu-item {
  padding: 7px 16px;
  font-size: 12px;
  color: var(--text-primary, #e8eaf0);
  cursor: pointer;
  transition: background 0.1s;
}
.ctx-menu-item:hover { background: var(--accent-bg); }
.ctx-menu-item.ctx-danger { color: var(--danger); }
.ctx-menu-item.ctx-danger:hover { background: var(--danger-bg); }
.ctx-menu-sep {
  height: 1px;
  background: rgba(255,255,255,0.08);
  margin: 4px 0;
}

/* ── 删除撤销 Toast ── */
.undo-toast {
  position: fixed;
  bottom: 40px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 10000;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 20px;
  background: var(--success);
  color: #fff;
  border-radius: var(--radius-control);
  font-size: 13px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.3);
  animation: undo-slideUp 0.3s ease;
}
@keyframes undo-slideUp {
  from { transform: translateX(-50%) translateY(20px); opacity: 0; }
  to { transform: translateX(-50%) translateY(0); opacity: 1; }
}
.undo-btn {
  background: rgba(255,255,255,0.25);
  border: 1px solid rgba(255,255,255,0.4);
  color: #fff;
  padding: 4px 14px;
  border-radius: var(--radius-control);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}
.undo-btn:hover { background: rgba(255,255,255,0.35); }
.undo-close {
  background: none;
  border: none;
  color: rgba(255,255,255,0.7);
  font-size: 18px;
  cursor: pointer;
  padding: 0 4px;
  line-height: 1;
}
.undo-close:hover { color: #fff; }

/* ── 图表数据点计数 ── */
.chart-point-count {
  font-size: 12px;
  color: var(--accent);
  font-weight: 600;
  text-transform: none;
  letter-spacing: 0;
}

/* ── 滚动按钮 ── */
.scroll-buttons { display: inline-flex; gap: 3px; margin-right: 4px; }
.scroll-btn { padding: 2px 8px !important; font-size: 13px !important; min-width: 28px; }

</style>

