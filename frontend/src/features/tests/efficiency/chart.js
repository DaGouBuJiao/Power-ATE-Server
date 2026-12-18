import { appendEfficiencyPoint, buildEfficiencyDatasets } from './model.js'
import { CHART_COLORS } from '../../../utils/testConstants.js'
import Chart from 'chart.js/auto'
import { useTheme } from '../../../composables/useTheme.js'
import { applyChartTheme, bindChartTheme, getChartThemeColors } from '../chartTheme.js'

/** Efficiency: chart. Dependencies are page refs and explicit callbacks. */
export function createEfficiencyChart({ chartCanvas, records, buildLabel, chartPointCount, pdVoltFilter, isDark = useTheme().isDark, ChartClass = Chart }) {
  let disposed = false
  let chart = null
  const themeBinding = bindChartTheme(() => [chart], { isDark })
  
  let chartDatasets = {}
  
  let chartUpdateTimer = null
  
  function updateChartData(d) {
    if (disposed) return
    if (!appendEfficiencyPoint(chartDatasets, d)) return
    if (chartUpdateTimer) clearTimeout(chartUpdateTimer)
    chartUpdateTimer = setTimeout(() => updateChart(), 300)
  }
  
  function initChart() {
    if (disposed || chart || !chartCanvas.value) return
    const ctx = chartCanvas.value.getContext('2d')
    const { grid: gridColor, tick: tickColor, legend: legendColor } = getChartThemeColors(isDark.value)
  
    const avgLinePlugin = {
      id: 'avgLine',
      afterDraw(chart) {
        const effs = chart.data.datasets.flatMap(dataset => dataset.data.map(point => point.y))
        if (effs.length < 2) return
        const avg = effs.reduce((a, b) => a + b, 0) / effs.length
        const yScale = chart.scales.y
        const xScale = chart.scales.x
        const yPixel = yScale.getPixelForValue(avg)
        if (yPixel < yScale.top || yPixel > yScale.bottom) return
        const ctx2 = chart.ctx
        ctx2.save()
        const annotationColor = getChartThemeColors(isDark.value).annotation
        ctx2.strokeStyle = annotationColor
        ctx2.lineWidth = 1
        ctx2.setLineDash([6, 4])
        ctx2.beginPath()
        ctx2.moveTo(xScale.left, yPixel)
        ctx2.lineTo(xScale.right, yPixel)
        ctx2.stroke()
        ctx2.fillStyle = annotationColor
        ctx2.font = '11px Consolas, monospace'
        ctx2.fillText('avg: ' + avg.toFixed(2) + '%', xScale.right - 90, yPixel - 4)
        ctx2.restore()
      }
    }
  
    const config = {
      type: 'line',
      data: { datasets: [] },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        scales: {
          x: { type: 'linear', title: { display: true, text: '输出电流 (A)', color: tickColor }, grid: { color: gridColor }, ticks: { color: tickColor, stepSize: 0.5 }, min: 0, max: 5 },
          y: { title: { display: true, text: '效率 (%)', color: tickColor }, grid: { color: gridColor }, ticks: { color: tickColor, callback: v => v + '%', stepSize: 10 }, min: 0, max: 100 }
        },
        plugins: {
          legend: { position: 'bottom', labels: { color: legendColor, boxWidth: 15, boxHeight: 15, padding: 10, font: { size: 11 } } },
          tooltip: {
            callbacks: {
              label(ctx) {
                let label = ctx.dataset.label + ': ' + ctx.parsed.y.toFixed(2) + '% @ ' + ctx.parsed.x.toFixed(2) + 'A'
                const matchRec = records.value.find(r => Math.abs(r.cur - ctx.parsed.x) < 1e-6 && Math.abs(r.eff - ctx.parsed.y) < 1e-4 && buildLabel(r.ac_v, r.ac_f, r.pd_v) === ctx.dataset.label)
                if (matchRec) label += ' | Pin=' + (matchRec.pin || 0).toFixed(2) + 'W Pout=' + (matchRec.pout || 0).toFixed(2) + 'W'
                return label
              }
            }
          }
        }
      },
      plugins: [avgLinePlugin]
    }
    applyChartTheme({ options: config.options }, isDark.value)
    chart = new ChartClass(ctx, config)
  }
  
  function updateChart() {
    if (disposed || !chart) return
    if (records.value.length === 0) {
      chartPointCount.value = 0
      chart.data.datasets = []
      chart.options.scales.x.min = 0; chart.options.scales.x.max = 5
      chart.options.scales.x.ticks.stepSize = 0.5; chart.options.scales.x.grace = undefined
      chart.options.scales.y.min = 0; chart.options.scales.y.max = 100
      chart.options.scales.y.ticks.stepSize = 10; chart.options.scales.y.grace = undefined
      chart.update('none')
      return
    }
    const datasets = buildEfficiencyDatasets(chartDatasets, pdVoltFilter.value, CHART_COLORS)
    chart.options.scales.x.min = undefined; chart.options.scales.x.max = undefined
    chart.options.scales.x.ticks.stepSize = undefined; chart.options.scales.x.grace = '10%'
    // Y轴自适应: 上限=min(100,ceil(max_eff+1)), 下限=floor(min_eff-1)
    const _effVals = datasets.flatMap(ds => ds.data.map(p => p.y)).filter(v => v != null && !isNaN(v))
    if (_effVals.length) {
      chart.options.scales.y.max = Math.min(100, Math.ceil(Math.max(..._effVals) + 1))
      chart.options.scales.y.min = Math.floor(Math.min(..._effVals) - 1)
    } else {
      chart.options.scales.y.min = 0; chart.options.scales.y.max = 100
    }
    chart.options.scales.y.ticks.stepSize = undefined; chart.options.scales.y.grace = undefined
    chart.data.datasets = datasets
    chartPointCount.value = datasets.reduce((count, dataset) => count + dataset.data.length, 0)
    chart.update('none')
  }
  
  function exportChartPNG() {
    if (!chart) return
    const a = document.createElement('a')
    a.href = chart.toBase64Image('image/png', 1)
    a.download = '效率曲线_' + Date.now() + '.png'
    a.click()
  }
  
  function cancelPending() { if (chartUpdateTimer) { clearTimeout(chartUpdateTimer); chartUpdateTimer = null } }
  function dispose() { disposed = true; themeBinding.dispose(); cancelPending(); if (chart) { chart.destroy(); chart = null } }
  

  return { updateChartData, initChart, updateChart, exportChartPNG, cancelPending, dispose, get datasets() { return chartDatasets }, set datasets(value) { chartDatasets = value } }
}
