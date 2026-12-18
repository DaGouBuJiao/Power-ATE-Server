import { xlsxTestFilename } from '../../../utils/xlsxTestFilename.js'
import { downloadBlob } from '../../../utils/download.js'
import Chart from 'chart.js/auto'
import { _num, segKeyOf as segmentIdentity, fmtTemp } from './model.js'
import { csvCell, measurementQuality, measurementReasons } from '../waveform/model.js'

export function agingExportRows(records, indexes, names) {
  const header = ['#', '时间', '点', '阶段', '已运行(s)', '输出电压(V)', '输出电流(A)', ...indexes.map(index => `${names[index] || `CH${index + 1}`} (°C)`), '质量', '失败 / 复核原因', '温度覆盖率', '漏采', '负载核验', '完整采样元数据']
  const rows = records.map(record => [record.n, record.ts ?? record.timestamp ?? '', Number(segmentIdentity(record).slice(1)), record.stage === 'cool' ? '冷却' : '测试',
    _num(record.elapsed), _num(record.vout), _num(record.iout), ...indexes.map(index => _num(Array.isArray(record.temps) ? record.temps[index] : null)),
    measurementQuality(record).label, measurementReasons(record).join('；'), _num(record.coverage), _num(record.missed_samples),
    record.load_verified === true ? '是' : record.load_verified === false ? '否' : '--', JSON.stringify(record)])
  return { header, rows }
}

export function agingCsv(records, indexes, names) {
  const data = agingExportRows(records, indexes, names)
  return '\ufeff' + [data.header, ...data.rows].map(row => row.map(csvCell).join(',')).join('\r\n')
}

/** Aging: export. Dependencies are page refs and explicit callbacks. */
export function createAgingExport({ records, statusMsg, activeChannelIndexes, channelNames, showToast, vfGroups, chartController, fmtDuration, isActive = () => true,
  ChartClass = Chart, createCanvas = () => document.createElement('canvas'), createImage = () => new Image(), download = downloadBlob }) {
  let disposed = false
  let imageJob = null
  const images = new Set()
  const active = () => !disposed && isActive()
  function imageFeedback(message, type = 'error') { statusMsg.value = message; showToast(message, type) }
  function finishImage(job, message, type = 'error') {
    if (imageJob !== job) return
    clearTimeout(job.timer)
    if (job.image) { job.image.onload = null; job.image.onerror = null; images.delete(job.image) }
    imageJob = null
    if (message && active()) imageFeedback(message, type)
  }
  function imagePending(job) {
    if (imageJob !== job) return false
    if (active()) return true
    finishImage(job)
    return false
  }
  function exportCsv() {
    if (!active()) return
    if (!records.value.length) { statusMsg.value = '无数据可导出'; return }
    // 修复151: CSV 内容与采样记录表格完全一致 — 每行一条记录, 平铺列:
    // # / 时间 / 点 / 阶段 / 已运行 / 输出电压(V) / 输出电流(A) / 各启用通道温度
    // (格式与表格渲染一致: HH:MM:SS、V/A/°C 单位、禁用通道不导、无值 '--')
    // 修复152: 表头用通道名称, 取值必须用索引数组 — 之前误用名称数组当索引
    // (temps['CH1'] → undefined → 温度列全为 '--'), 温度数据丢失
    const blob = new Blob([agingCsv(records.value, activeChannelIndexes.value, channelNames.value)], { type: 'text/csv;charset=utf-8' })
    const ts = new Date()
    const stamp = ts.getFullYear() + String(ts.getMonth() + 1).padStart(2, '0') + String(ts.getDate()).padStart(2, '0')
      + '_' + String(ts.getHours()).padStart(2, '0') + String(ts.getMinutes()).padStart(2, '0') + String(ts.getSeconds()).padStart(2, '0')
    downloadBlob(blob, '老化温度曲线_' + stamp + '.csv')
    showToast('CSV 导出成功', 'success')
  }
  
  function agingVoltText() {
    const vs = []
    records.value.forEach(r => {
      const v = _num(r.ac_v)
      if (v !== null && v >= 0 && !vs.includes(v)) vs.push(v)
    })
    if (!vs.length) {
      vfGroups.value.forEach(g => {
        const v = _num(g.v)
        if (g.selected && v !== null && v >= 0 && !vs.includes(v)) vs.push(v)
      })
    }
    vs.sort((a, b) => a - b)
    return vs.map(v => (Math.round(v * 10) / 10) + 'V').join('/')
  }
  
  function exportTempChartImage() {
    if (!active()) return
    if (imageJob) { showToast('图片正在生成，请稍候', 'info'); return }
    if (!records.value.length) { imageFeedback('无数据可导出', 'warning'); return }
    const sourceChart = chartController.chart
    const chartW = sourceChart?.width, chartH = sourceChart?.height
    if (!sourceChart || !Number.isFinite(chartW) || chartW <= 0 || !Number.isFinite(chartH) || chartH <= 0) {
      imageFeedback('图表尚未渲染，请稍后重试'); return
    }
    const job = { image: null, timer: null }
    imageJob = job
    statusMsg.value = '正在生成图片…'
    job.timer = setTimeout(() => finishImage(job, '图片导出超时，请重试'), 30000)
    const SCALE = 2
    let xMax = 0
    for (const dataset of sourceChart.data.datasets) for (const point of dataset.data) if (Number.isFinite(point.x)) xMax = Math.max(xMax, point.x)
    const displayedY = sourceChart.scales?.y || sourceChart.options.scales?.y || {}
    const yBounds = {
      ...(Number.isFinite(displayedY.min) ? { min: displayedY.min } : {}),
      ...(Number.isFinite(displayedY.max) ? { max: displayedY.max } : {}),
    }
    const voltTxt = agingVoltText()
    const chartTitle = voltTxt ? voltTxt + '老化温度曲线' : '老化测试温度曲线'
    // 1) 离屏 chart (2x 物理像素), 浅色导出配色
    let chartUrl = ''
    let offChart = null
    try {
      const off = createCanvas()
      off.width = Math.round(chartW * SCALE)
      off.height = Math.round(chartH * SCALE)
      // 修复166续13: 导出线粗+高饱和 — 页面是深色主题细线(1.4px)偏暗色板,
      // 白底导出会显得太细太淡; 这里换成白底专属粗线高饱和色板
      // (注意: 页面色板含 CSS 变量 var(--success), canvas 无法解析, 也一并规避)
      const EXPORT_COLORS = ['#E53935', '#2E7D32', '#1E88E5', '#F4511E', '#8E24AA', '#00897B', '#F9A825', '#455A64']
      const datasets = (sourceChart.data.datasets || []).map((d, i) => ({
        ...d,
        data: d.data.map(point => ({ ...point })),
        borderColor: EXPORT_COLORS[i % EXPORT_COLORS.length],
        borderWidth: 3 * SCALE,
        backgroundColor: 'transparent',
      }))
      const cfg = {
        type: 'line',
        data: { ...sourceChart.data, datasets },
        options: {
          responsive: false,
          devicePixelRatio: 1,
          animation: false,
          parsing: sourceChart.options.parsing,
          normalized: !!sourceChart.options.normalized,
          layout: sourceChart.options.layout || {},
          scales: {
            x: {
              type: 'linear', min: 0, max: Math.max(1, xMax),
              title: { display: true, text: '已运行时间', color: '#333a45', font: { size: 13 * SCALE } },
              grid: { color: '#e2e6ec' },
              ticks: { color: '#3f4a5a', font: { size: 11 * SCALE }, callback: v => fmtDuration(Math.floor(v)) },
            },
            y: {
              ...yBounds,
              title: { display: true, text: '温度 (°C)', color: '#333a45', font: { size: 13 * SCALE } },
              grid: { color: '#e2e6ec' },
              ticks: { color: '#3f4a5a', font: { size: 11 * SCALE }, callback: fmtTemp },
            },
          },
          plugins: {
            legend: { position: 'bottom', labels: { color: '#4a5568', boxWidth: 14 * SCALE, boxHeight: 14 * SCALE, padding: 8 * SCALE, font: { size: 11 * SCALE } } },
            tooltip: { enabled: false },
          },
        },
      }
      offChart = new ChartClass(off.getContext('2d'), cfg)
      offChart.update('none')
      chartUrl = offChart.toBase64Image('image/png')
    } catch (e) { chartUrl = '' }
    finally { try { offChart?.destroy() } catch (error) { chartUrl = '' } }
    if (!chartUrl) { finishImage(job, '图片生成失败'); return }
    // 2) 顶部拼标题区合成最终图片: 白底 + "老化测试温度曲线" + 曲线
    let img
    try { img = createImage() } catch (error) { finishImage(job, '图片生成失败'); return }
    job.image = img
    images.add(img)
    img.onload = () => {
      images.delete(img)
      if (!imagePending(job)) return
      // 标题含输入电压信息 (AC90V → "90V老化温度曲线"); 无电压信息时回退原名
      try {
        const ratio = img.naturalWidth / chartW
        const HEADER = 64
        const headerH = Math.round(HEADER * ratio)
        const fontPx = Math.max(16, Math.round(24 * ratio))
        const c = createCanvas()
        c.width = img.naturalWidth
        c.height = img.naturalHeight + headerH
        const ctx = c.getContext('2d')
        ctx.fillStyle = '#ffffff'
        ctx.fillRect(0, 0, c.width, c.height)
        ctx.fillStyle = '#1f2937'
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.font = '600 ' + fontPx + 'px "Microsoft YaHei", "PingFang SC", sans-serif'
        ctx.fillText(chartTitle, c.width / 2, headerH / 2)
        ctx.drawImage(img, 0, headerH)
        c.toBlob(blob => {
          if (!imagePending(job)) return
          if (!blob) { finishImage(job, '图片合成失败'); return }
          const ts = new Date()
          const stamp = ts.getFullYear() + String(ts.getMonth() + 1).padStart(2, '0') + String(ts.getDate()).padStart(2, '0')
            + '_' + String(ts.getHours()).padStart(2, '0') + String(ts.getMinutes()).padStart(2, '0') + String(ts.getSeconds()).padStart(2, '0')
          try {
            download(blob, chartTitle + '_' + stamp + '.png')
            finishImage(job, '图片已生成，已发起下载', 'success')
          } catch (error) { finishImage(job, '图片下载失败，请重试') }
        }, 'image/png')
      } catch (e) { finishImage(job, '图片合成失败') }
    }
    img.onerror = () => { images.delete(img); finishImage(job, '图片生成失败') }
    try { img.src = chartUrl } catch (error) { finishImage(job, '图片生成失败') }
  }
  

  async function exportBackupXlsx(backupTime) {
    if (!active() || !records.value.length) return false
    const source = records.value.slice()
    const data = agingExportRows(source, activeChannelIndexes.value.slice(), channelNames.value.slice())
    try {
      const XLSX = await import('xlsx')
      if (!active()) return false
      const workbook = XLSX.utils.book_new(), sheet = XLSX.utils.aoa_to_sheet([data.header, ...data.rows])
      sheet['!autofilter'] = { ref: sheet['!ref'] }
      XLSX.utils.book_append_sheet(workbook, sheet, '老化历史记录')
      downloadBlob(new Blob([XLSX.write(workbook, { bookType: 'xlsx', type: 'array' })], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), xlsxTestFilename('老化测试', source, backupTime))
      showToast(`历史 XLSX 已导出全部 ${data.rows.length} 条记录`, 'success'); return true
    } catch (error) { if (active()) showToast('历史 XLSX 导出失败: ' + error.message, 'error'); return false }
  }
  function dispose() { disposed = true; if (imageJob) finishImage(imageJob); for (const image of images) { image.onload = null; image.onerror = null }; images.clear() }
  return { exportCsv, agingVoltText, exportTempChartImage, exportBackupXlsx, dispose }
}
