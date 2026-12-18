import { watch } from 'vue'
import { useTheme } from '../../composables/useTheme.js'

const PALETTES = {
  dark: Object.freeze({
    grid: '#334256', tick: '#b9c8dc', legend: '#c6d4e5',
    tooltipBackground: '#182332', tooltipText: '#f4f7fc', tooltipBorder: '#50627b',
    voltage: '#64b8f3', current: '#f5ab61', annotation: '#efb452',
  }),
  light: Object.freeze({
    grid: '#d5deea', tick: '#40546c', legend: '#34485f',
    tooltipBackground: '#ffffff', tooltipText: '#172c44', tooltipBorder: '#aabacd',
    voltage: '#1371b2', current: '#a05213', annotation: '#965b05',
  }),
}

export function getChartThemeColors(isDark) {
  return PALETTES[isDark ? 'dark' : 'light']
}

/** Change only chart presentation; records, callbacks and scale ranges keep their identity. */
export function applyChartTheme(chart, isDark, axisRoles = {}) {
  if (!chart?.options) return
  const colors = getChartThemeColors(isDark)
  const options = chart.options
  options.color = colors.legend
  for (const [key, scale] of Object.entries(options.scales || {})) {
    const textColor = colors[axisRoles[key]] || colors.tick
    for (const [part, color] of [['grid', colors.grid], ['border', colors.grid], ['ticks', textColor], ['title', textColor]]) {
      if (scale[part] === false) continue
      scale[part] ||= {}
      scale[part].color = color
    }
  }
  options.plugins ||= {}
  if (options.plugins.legend !== false) {
    options.plugins.legend ||= {}
    options.plugins.legend.labels ||= {}
    options.plugins.legend.labels.color = colors.legend
  }
  if (options.plugins.tooltip !== false) {
    options.plugins.tooltip ||= {}
    Object.assign(options.plugins.tooltip, {
      backgroundColor: colors.tooltipBackground,
      titleColor: colors.tooltipText,
      bodyColor: colors.tooltipText,
      footerColor: colors.tooltipText,
      borderColor: colors.tooltipBorder,
      borderWidth: 1,
    })
  }
}

/** Keep live and KeepAlive charts in sync; callers own the lifecycle and stop the watcher. */
export function bindChartTheme(getCharts, { isDark = useTheme().isDark } = {}) {
  let disposed = false
  function apply() {
    if (disposed) return
    for (const entry of getCharts() || []) {
      const chart = entry?.chart || entry
      if (!chart?.options) continue
      applyChartTheme(chart, isDark.value, entry?.axisRoles)
      chart.update('none')
    }
  }
  const stop = watch(isDark, apply, { flush: 'sync' })
  return {
    dispose() { if (!disposed) { disposed = true; stop() } },
  }
}
