const definition = (type, label, overrides = {}) => Object.freeze({
  type, label, route: '/' + type, runApi: '/api/run/' + type,
  recordsApi: '/api/' + type + '/records', clearApi: '/api/' + type + '/clear',
  event: type + '_data', backupType: type, configKey: type, ...overrides
})
export const TESTS = Object.freeze({
  efficiency: definition('efficiency', '效率测试', { runApi: '/api/run', recordsApi: '/api/snapshot', clearApi: '/api/clear', event: 'record' }),
  energy_efficiency: definition('energy_efficiency', '七级能效测试', { route: '/energy-efficiency' }),
  harmonics: definition('harmonics', '谐波测试'),
  short_power: definition('short_power', '输出短路测试'), brown: definition('brown', 'Brown-in/out测试'),
  ripple: definition('ripple', '纹波测试'), dynamic: definition('dynamic', '动态响应'),
  ocp: definition('ocp', '过流测试'), short: definition('short', '短路保护'),
  vds_primary: definition('vds_primary', '原边Vds', { route: '/vds-primary', runApi: '/api/run/primary_vds', recordsApi: '/api/primary_vds/records', clearApi: '/api/primary_vds/clear', event: 'primary_vds_data', configKey: 'vds-primary' }),
  vds_secondary: definition('vds_secondary', '副边Vds', { route: '/vds-secondary', runApi: '/api/run/secondary_vds', recordsApi: '/api/secondary_vds/records', clearApi: '/api/secondary_vds/clear', event: 'secondary_vds_data', configKey: 'vds-secondary' }),
  zvs: definition('zvs', 'ZVS波形'), cs: definition('cs', 'CS波形'),
  aging: definition('aging', '老化温度'), cpscan: definition('cpscan', '恒功率扫描'),
  freecombo: definition('freecombo', '自由组合', { clearApi: '/api/freecombo/records/clear' })
})
const ALIASES = Object.freeze({ 'energy-efficiency': 'energy_efficiency', 'vds-primary': 'vds_primary', 'vds-secondary': 'vds_secondary', primary_vds: 'vds_primary', secondary_vds: 'vds_secondary' })
export function canonicalTestType(value) { const key = String(value || '').replace(/^\//, ''); return ALIASES[key] || key }
export function getTestDefinition(value) {
  const type = canonicalTestType(value)
  if (!TESTS[type]) throw new Error('未知测试类型: ' + type)
  return TESTS[type]
}
export const TEST_LIST = Object.freeze(Object.values(TESTS))
// Historical identities and APIs remain available; these tests are composed as cases.
export const COMPOSABLE_TEST_TYPES = Object.freeze(['short', 'vds_primary', 'vds_secondary', 'zvs', 'cs', 'cpscan'])
export const STANDALONE_TEST_LIST = Object.freeze(TEST_LIST.filter(test => !COMPOSABLE_TEST_TYPES.includes(test.type)))
export const testExportUrl = type => '/api/export/xlsx' + (type ? '?test_type=' + encodeURIComponent(getTestDefinition(type).type) : '')
