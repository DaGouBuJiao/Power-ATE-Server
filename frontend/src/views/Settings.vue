<template>
  <div class="settings test-page">
    <div class="page-header">
      <h1>仪器连接</h1>
      <a class="mobile-app-link" href="/mobile-app" aria-label="下载 PowerTest 安卓 App">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="6" y="2" width="12" height="20" rx="3" /><path d="M10 18h4" /></svg>
        安卓 App
      </a>
    </div>

    <!-- 仪器连接状态 (DevicePanel 组件内聚连接/断开, 不再依赖父级 emit) -->
    <section id="instrument-connections" aria-label="仪器与继电器插座连接">
      <DevicePanel />
    </section>

    <!-- 主题切换 -->
    <section class="card appearance-card" aria-labelledby="settings-theme-title">
      <h2 id="settings-theme-title" class="card-title">外观</h2>
      <div class="theme-row" role="group" aria-label="选择界面主题">
        <button
          type="button"
          :class="['theme-btn', { active: isDark }]"
          :aria-pressed="isDark"
          @click="setTheme('dark')"
        ><span class="theme-preview dark" aria-hidden="true"></span>深色</button>
        <button
          type="button"
          :class="['theme-btn', { active: !isDark }]"
          :aria-pressed="!isDark"
          @click="setTheme('light')"
        ><span class="theme-preview light" aria-hidden="true"></span>浅色</button>
      </div>
    </section>

    <!-- 关于信息 -->
    <details class="card about-card">
      <summary class="card-title">关于软件</summary>
      <dl class="about-grid">
        <div class="about-item">
          <dt class="about-label">软件名称</dt>
          <dd class="about-value">电源效率测试工具</dd>
        </div>
        <div class="about-item">
          <dt class="about-label">版本号</dt>
          <dd class="about-value">v3.0.0</dd>
        </div>
        <div class="about-item">
          <dt class="about-label">前端框架</dt>
          <dd class="about-value">Vue 3 + Vite</dd>
        </div>
        <div class="about-item">
          <dt class="about-label">后端框架</dt>
          <dd class="about-value">Flask + Python</dd>
        </div>
        <div class="about-item about-instruments">
          <dt class="about-label">仪器</dt>
          <dd class="about-value">{{ instrumentLabels }}</dd>
        </div>
      </dl>
    </details>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useTheme } from '../composables/useTheme'
import DevicePanel from '../components/DevicePanel.vue'
import { useDeviceStore } from '../stores/device.js'
import '../styles/test-common.css'

const deviceStore = useDeviceStore()
const instrumentLabels = computed(() => Object.values(deviceStore.devices).map(device => device.label).join(' / '))

// 主题状态与切换逻辑复用全局 useTheme 单例, 与导航栏主题按钮实时同步
const { isDark, setTheme, initTheme } = useTheme()

onMounted(() => {
  initTheme()
})
</script>

<style scoped>
.settings {
  display: grid;
  gap: 20px;
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}
.settings > .card, .settings .page-header { margin-bottom: 0; }
.settings .page-header { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.mobile-app-link { display: inline-flex; align-items: center; gap: 7px; min-height: var(--control-height); padding: 5px 12px; border: 1px solid var(--border-default); border-radius: var(--radius-control); color: var(--text-secondary); text-decoration: none; font-size: 13px; white-space: nowrap; }
.mobile-app-link:hover { color: var(--text-primary); border-color: var(--border-primary); }
.mobile-app-link:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.settings :deep(.device-panel) { margin-bottom: 0; }
.settings .card-title { margin: 0; font-size: 14px; line-height: 22px; }
.appearance-card { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.theme-row { display: flex; gap: 8px; flex-wrap: wrap; }
.theme-btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  min-height: var(--control-height); padding: 5px 14px; border: 1px solid var(--border-default);
  border-radius: var(--radius-control); font-size: 13px; font-weight: 500;
  cursor: pointer; background: var(--bg-elevated); color: var(--text-secondary);
  transition: background var(--dur-fast), border-color var(--dur-fast), color var(--dur-fast);
}
.theme-btn:hover { border-color: var(--border-primary); color: var(--text-primary); }
.theme-btn.active { background: var(--accent-bg); color: var(--accent); border-color: var(--accent); }
.theme-preview { width: 18px; height: 18px; border: 1px solid var(--border-default); border-radius: 50%; box-shadow: inset 0 0 0 3px rgba(128,128,128,.12); }
.theme-preview.dark { background: #121a22; }
.theme-preview.light { background: #f6f8fa; }
.about-card > summary { display: list-item; margin-left: 16px; cursor: pointer; color: var(--text-secondary); }
.about-card[open] > summary { margin-bottom: 16px; }
.about-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px 24px; margin: 0; }
.about-label { font-size: 13px; line-height: 20px; color: var(--text-secondary); margin-bottom: 4px; }
.about-value { margin: 0; font-size: 13px; line-height: 1.7; color: var(--text-primary); overflow-wrap: anywhere; }
.about-instruments { grid-column: 1 / -1; padding-top: 16px; border-top: 1px solid var(--border-subtle); }
.theme-btn:focus-visible, .about-card > summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
@media (max-width: 768px) {
  .settings { gap: 16px; padding: 12px; }
}
@media (max-width: 440px) {
  .appearance-card { align-items: stretch; flex-direction: column; gap: 14px; }
  .theme-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .about-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
