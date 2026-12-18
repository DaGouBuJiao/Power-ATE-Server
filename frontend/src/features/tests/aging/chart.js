import Chart from 'chart.js/auto'
import { useTheme } from '../../../composables/useTheme.js'
import { applyChartTheme, bindChartTheme, getChartThemeColors } from '../chartTheme.js'
import { agingChartSegments, fmtTemp } from './model.js'
import { smoothAgingSeries, agingTemperatureRange } from './display.js'

/** Aging: chart. Dependencies are page refs and explicit callbacks. */
export function createAgingCharts({ NUM_CH, chartCanvas, fmtDuration, viewFilter, smoothMode, channelEnabled, channelNames, downsample, CHART_COLORS, viChartCanvas, isDark = useTheme().isDark, ChartClass = Chart }) {
  let disposed = false
  let chart = null
  
  let seriesData = Array.from({ length: NUM_CH }, () => [])
  
  let chartUpdateTimer = null
  
  let viChart = null
  
  let viSeries = { v: [], i: [] }
  const viAxisRoles = { y: 'voltage', y1: 'current' }
  const themeBinding = bindChartTheme(() => [chart, { chart: viChart, axisRoles: viAxisRoles }], { isDark })
  
  function initChart() {
    if (disposed || chart || !chartCanvas.value) return
    const ctx = chartCanvas.value.getContext('2d')
    const { grid: gridColor, tick: tickColor, legend: legendColor } = getChartThemeColors(isDark.value)
  
    const config = {
      type: 'line',
      data: { datasets: [] },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        // 修复156: 动画已移除 (onProgress 裁剪导致坐标轴丢失等 BUG), 静态显示
        animation: false,
        parsing: false,
        normalized: true,
        scales: {
          x: {
            type: 'linear',
            title: { display: true, text: '已运行时间', color: tickColor },
            grid: { color: gridColor },
            ticks: { color: tickColor, callback: v => fmtDuration(Math.floor(v)) },
            min: 0,
          },
          y: {
            title: { display: true, text: '温度 (°C)', color: tickColor },
            grid: { color: gridColor },
            ticks: { color: tickColor, callback: fmtTemp },
          },
        },
        plugins: {
          legend: { position: 'bottom', labels: { color: legendColor, boxWidth: 14, boxHeight: 14, padding: 8, font: { size: 11 } } },
          tooltip: {
            callbacks: {
              title: items => items.length ? '已运行 ' + fmtDuration(Math.floor(items[0].parsed.x)) : '',
              label: ctx => ctx.dataset.label + ': ' + fmtTemp(ctx.parsed.y),
            },
          },
        },
      },
    }
    applyChartTheme({ options: config.options }, isDark.value)
    chart = new ChartClass(ctx, config)
  }
  
  function buildDatasets() {
    const datasets = []
    for (let i = 0; i < NUM_CH; i++) {
      // 修复149: 禁用的通道不绘制
      if (!channelEnabled.value[i]) continue
      for (const segment of agingChartSegments(seriesData[i], viewFilter.value)) datasets.push({
        label: (channelNames.value[i] || ('CH' + (i + 1))) + (viewFilter.value === 'all' ? ` · ${segment.seg[0] === 'c' ? '冷却' : '点'}${segment.seg.slice(1)}` : ''),
        data: downsample(smoothAgingSeries(segment.points, smoothMode?.value ?? 'std')),
        borderColor: CHART_COLORS[i % CHART_COLORS.length],
        backgroundColor: 'transparent',
        tension: 0,
        pointRadius: 0,
        pointHoverRadius: 3,
        borderWidth: 1.4,
        spanGaps: false,
      })
    }
    return datasets
  }
  
  function updateChart() {
    if (disposed || !chart) return
    chart.data.datasets = buildDatasets()
    Object.assign(chart.options.scales.y, agingTemperatureRange(chart.data.datasets))
    chart.update('none')  // 修复156: 无动画更新
  }
  
  function initViChart() {
    if (disposed || viChart || !viChartCanvas.value) return
    const ctx = viChartCanvas.value.getContext('2d')
    const { grid: gridColor, tick: tickColor, legend: legendColor } = getChartThemeColors(isDark.value)
  
    const config = {
      type: 'line',
      data: { datasets: [] },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        // 修复156: 动画已移除 (onProgress 裁剪导致坐标轴丢失等 BUG), 静态显示
        animation: false,
        parsing: false,
        normalized: true,
        interaction: { mode: 'index', intersect: false },
        scales: {
          x: {
            type: 'linear',
            title: { display: true, text: '已运行时间', color: tickColor },
            grid: { color: gridColor },
            ticks: { color: tickColor, callback: v => fmtDuration(Math.floor(v)) },
            min: 0,
          },
          y: {
            position: 'left',
            title: { display: true, text: '输出电压 (V)', color: '#3498DB' },
            grid: { color: gridColor },
            ticks: { color: '#3498DB', callback: v => v + 'V' },
            // 修复149: 电压纵轴固定以 0V 为起点, 不再细缩放到波动范围
            min: 0,
          },
          y1: {
            position: 'right',
            title: { display: true, text: '输出电流 (A)', color: '#E67E22' },
            grid: { drawOnChartArea: false },
            ticks: { color: '#E67E22', callback: v => v + 'A' },
            min: 0,
            grace: '15%',
          },
        },
        plugins: {
          legend: { position: 'bottom', labels: { color: legendColor, boxWidth: 14, boxHeight: 14, padding: 8, font: { size: 11 } } },
          tooltip: {
            callbacks: {
              title: items => items.length ? '已运行 ' + fmtDuration(Math.floor(items[0].parsed.x)) : '',
              label: ctx => ctx.dataset.yAxisID === 'y1'
                ? ctx.dataset.label + ': ' + ctx.parsed.y.toFixed(3) + 'A'
                : ctx.dataset.label + ': ' + ctx.parsed.y.toFixed(2) + 'V',
            },
          },
        },
      },
    }
    applyChartTheme({ options: config.options }, isDark.value, viAxisRoles)
    viChart = new ChartClass(ctx, config)
  }
  
  function updateViChart() {
    if (disposed || !viChart) return
    // 修复153: V/I 序列同样降采样 (7200 点 ×2 曲线)
    viChart.data.datasets = [
      ...agingChartSegments(viSeries.v, viewFilter.value).map(segment => ({
        label: '输出电压' + (viewFilter.value === 'all' ? ` · ${segment.seg}` : ''),
        data: downsample(segment.points),
        yAxisID: 'y',
        borderColor: '#3498DB',
        backgroundColor: 'transparent',
        tension: 0,
        pointRadius: 0,
        pointHoverRadius: 3,
        borderWidth: 1.4,
        spanGaps: false,
      })),
      ...agingChartSegments(viSeries.i, viewFilter.value).map(segment => ({
        label: '输出电流' + (viewFilter.value === 'all' ? ` · ${segment.seg}` : ''),
        data: downsample(segment.points),
        yAxisID: 'y1',
        borderColor: '#E67E22',
        backgroundColor: 'transparent',
        tension: 0,
        pointRadius: 0,
        pointHoverRadius: 3,
        borderWidth: 1.4,
        spanGaps: false,
      })),
    ]
    viChart.update('none')  // 修复156: 无动画更新
  }
  
  function cancelPending() { if (chartUpdateTimer) { clearTimeout(chartUpdateTimer); chartUpdateTimer = null } }
  function scheduleUpdate() { if (disposed) return; cancelPending(); chartUpdateTimer = setTimeout(() => { chartUpdateTimer = null; updateChart(); updateViChart() }, 300) }
  function dispose() { disposed = true; themeBinding.dispose(); cancelPending(); if (chart) { chart.destroy(); chart = null }; if (viChart) { viChart.destroy(); viChart = null } }
  

  return { initChart, buildDatasets, updateChart, initViChart, updateViChart, cancelPending, scheduleUpdate, dispose, get chart() { return chart }, get seriesData() { return seriesData }, set seriesData(value) { seriesData = value }, get viSeries() { return viSeries }, set viSeries(value) { viSeries = value } }
}
