import { COMPOSABLE_TEST_TYPES } from '../tests/registry.js'

export function shellMode(name) {
  if (name === 'settings') return 'settings'
  if (name === 'calculator') return 'calculator'
  if (name === 'drawings') return 'drawings'
  if (name === 'ai-tools' || name === 'assistant' || name === 'waveform-lab') return 'ai'
  return 'single'
}

// Route metadata and lazy component selection remain one declarative contract.
export function createShellRoutes({ tests, settings, dashboard, calculator,
  assistant, aiTools, drawings, testComponents, waveformTest }) {
  return [
    { path: '/', redirect: '/settings' },
    { path: '/mobile-idle', name: 'mobile-idle', component: { name: 'MobileIdle', render: () => null } },
    { path: '/settings', name: 'settings', component: settings },
    ...(aiTools ? [
      { path: '/ai-tools', name: 'ai-tools', component: aiTools, meta: { title: 'AI 工具' } },
      { path: '/tools-ai', redirect: to => ({ path: '/ai-tools', query: to.query, hash: to.hash }) },
    ] : []),
    ...(drawings ? [{ path: '/drawings', name: 'drawings', component: drawings, meta: { title: '图纸' } }] : []),
    ...tests.map(test => ({
      path: test.route, name: test.route.slice(1),
      ...(COMPOSABLE_TEST_TYPES.includes(test.type)
        ? { redirect: to => ({ path: '/freecombo', query: { ...to.query, case: test.type }, hash: to.hash || '' }) }
        : { component: testComponents[test.type] || waveformTest }),
      meta: { testType: test.configKey, canonicalTestType: test.type, title: test.label },
    })),
    { path: '/dashboard', name: 'dashboard', component: dashboard,
      props: to => ({ active: true, focusInstrument: to.query.instrument === 'km003c' ? 'km003c' : '' }) },
    { path: '/pd-test', name: 'pd-test', redirect: to => ({ path: '/dashboard', query: { ...to.query, instrument: 'km003c' }, hash: '#instrument-km003c' }) },
    { path: '/:pathMatch(.*)*', redirect: '/settings' },
  ]
}
