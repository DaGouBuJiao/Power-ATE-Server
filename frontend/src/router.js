import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from './views/Dashboard.vue'
import Settings from './views/Settings.vue'
import { TEST_LIST } from './features/tests/registry.js'
import { createShellRoutes } from './features/shell/routes.js'

const testComponents = {
  efficiency: () => import('./views/Efficiency.vue'), ripple: () => import('./views/Ripple.vue'),
  energy_efficiency: () => import('./views/EnergyEfficiency.vue'),
  harmonics: () => import('./views/Harmonics.vue'),
  short_power: () => import('./views/ShortPower.vue'), brown: () => import('./views/Brown.vue'),
  dynamic: () => import('./views/Dynamic.vue'),
  aging: () => import('./views/Aging.vue'), freecombo: () => import('./views/FreeCombo.vue')
}
const routes = createShellRoutes({
  tests: TEST_LIST, settings: Settings, dashboard: Dashboard,
  testComponents, waveformTest: () => import('./views/WaveformTest.vue'),
})

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
