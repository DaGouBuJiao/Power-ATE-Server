<template>
  <div class="app">
    <a class="skip-link" href="#workspace-main">跳转到主要内容</a>
    <!-- Toast 通知容器（全局浮动通知） -->
    <div class="toast-container">
      <div
        v-for="t in toasts"
        :key="t.id"
        :class="['toast', `toast-${t.type}`]"
        :role="t.type === 'error' ? 'alert' : 'status'"
        @click="removeToast(t.id)"
      >
        {{ t.message }}
      </div>
    </div>

    <!-- 启动加载动画 (Splash Screen) -->
    <div v-if="splashVisible" class="splash" :class="{ 'splash-hide': splashFading }">
      <div class="splash-logo">电源效率测试工具</div>
      <div class="splash-spinner"></div>
      <div class="splash-tip">正在加载...</div>
    </div>

    <!-- 全屏加载遮罩 (Loading Overlay) -->
    <div v-if="isLoading" class="loading-overlay">
      <div class="loading-box">
        <div class="loading-spinner"></div>
        <div class="loading-text">{{ loadingText }}</div>
      </div>
    </div>

    <!-- 自定义确认对话框 (opts.input 存在时显示输入框 = prompt/password 模式) -->
    <div v-if="confirmState.visible" class="confirm-overlay" @click.self="_resolve(false)">
      <div ref="confirmDialogRef" class="confirm-box" tabindex="-1" role="dialog" aria-modal="true" aria-label="确认操作" aria-describedby="confirm-message">
        <form class="confirm-form" @submit.prevent="_resolve(true)">
          <p id="confirm-message" class="confirm-msg">{{ confirmState.message }}</p>
          <input
            v-if="confirmState.input"
            v-model="confirmState.input.value"
            class="confirm-input"
            :type="confirmState.input.type || 'text'"
            :name="confirmState.input.name"
            :autocomplete="confirmState.input.autocomplete || 'off'"
            :placeholder="confirmState.input.placeholder"
            @keyup.esc="_resolve(false)"
          >
          <div class="confirm-btn-group">
            <button type="submit" class="btn btn-red confirm-ok">{{ confirmState.confirmText }}</button>
            <button type="button" class="btn btn-gray confirm-cancel" @click="_resolve(false)">{{ confirmState.cancelText }}</button>
          </div>
        </form>
      </div>
    </div>

    <!-- 顶部导航 + 状态指示 -->
    <nav class="tabs" aria-label="主导航">
      <div class="tabs-scroll mode-tabs">
        <router-link to="/settings">仪器连接</router-link>
        <router-link to="/efficiency" :class="{ 'router-link-active': currentMode === 'single' }">单项测试</router-link>
      </div>

      <div class="nav-right">
        <!-- 主题切换按钮 -->
        <button
          class="theme-toggle-btn"
          :title="isDark ? '切换到浅色主题 (Alt+Shift+L)' : '切换到深色主题 (Alt+Shift+L)'"
          :aria-label="isDark ? '切换到浅色主题' : '切换到深色主题'"
          @click="toggleTheme"
        >{{ isDark ? '☀' : '☾' }}</button>

        <!-- 心跳质量指示器 -->
        <div class="heartbeat-indicator">
          <span
            :class="['hb-dot', `hb-${quality}`]"
            :title="healthError || (latency !== null ? `HTTP 健康检查响应：${latency} ms（含网络和服务器处理）` : '等待 HTTP 健康检查')"
          ></span>
          <span v-if="uptime" class="hb-uptime">{{ uptime }}</span>
        </div>
        <!-- 运行状态指示器 -->
        <div v-if="testStore.running" class="run-indicator">
          <span class="run-dot"></span>
          <span class="run-text">{{ TASK_LABELS[testStore.task.state] }}</span>
        </div>
      </div>
    </nav>

    <!-- 单项测试子导航 (仅单项测试模式显示) -->
    <nav v-if="currentMode === 'single'" class="tabs sub-tabs" aria-label="测试项目">
      <div ref="testTabStrip" class="tabs-scroll">
        <router-link v-for="test in STANDALONE_TEST_LIST" :key="test.type" :to="test.route">{{ test.label }}</router-link>
      </div>
    </nav>

    <TaskStatus />

    <main id="workspace-main" tabindex="-1">
      <div id="drawings-workspace-host" v-show="currentMode === 'drawings'" />
      <router-view v-slot="{ Component }">
        <keep-alive :include="cachedViews">
          <component :is="Component" :key="routeKey" />
        </keep-alive>
      </router-view>
    </main>

    <!-- 底部状态栏 -->
    <footer class="status-bar-bottom" aria-label="连接与运行状态">
      <span class="sb-item" role="status" aria-live="polite">
        <span :class="['sb-dot', sseConnected ? 'sb-green' : 'sb-red']"></span>
        {{ sseConnected ? '已连接' : '断开' }}
      </span>
      <span v-if="healthError" class="sb-item sb-mono" title="HTTP 健康检查失败；左侧连接灯表示 SSE 实时连接">{{ healthError }}</span>
      <span v-else-if="latency !== null" class="sb-item sb-mono" title="最近一次 HTTP 健康检查响应耗时，含网络和服务器处理，每 15 秒检测">{{ latency }}ms</span>
      <span v-if="uptime" class="sb-item sb-mono" title="服务器进程运行时长">&#9201; {{ uptime }}</span>
      <span class="sb-item sb-host">&#128225; {{ serverHost }}</span>
      <span class="sb-item sb-mono">&#128203; {{ testStore.recordCount }}</span>
      <span v-if="testStore.testDurationStr" class="sb-item sb-timer">&#9201; {{ testStore.testDurationStr }}</span>
      <span class="sb-spacer"></span>
      <span class="sb-item sb-mono sb-clock">{{ clock }}</span>
    </footer>

    <!-- SSE 断连横幅 -->
    <div v-if="!sseConnected" class="disconnect-banner" role="alert">
      实时连接已断开<template v-if="reconnectCount > 0">，正在重连 ({{ reconnectCount }}/5)...</template><template v-else>...</template>
    </div>

    <!-- 帮助面板 -->
    <div v-if="helpVisible" class="help-overlay" @click.self="toggleHelp">
      <div ref="helpDialogRef" class="help-box" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="help-title">
        <h3 id="help-title">键盘快捷键</h3>
        <table class="help-table">
          <tr><td>Alt+Shift+C</td><td>复制表格到剪贴板</td></tr>
          <tr><td>Alt+Shift+A</td><td>全选/取消全选可见行</td></tr>
          <tr><td>Alt+Shift+D</td><td>删除选中行</td></tr>
          <tr><td>Alt+Shift+H</td><td>显示/隐藏此帮助</td></tr>
          <tr><td>Alt+Shift+E</td><td>导出图表PNG</td></tr>
          <tr><td>Ctrl+Shift+S</td><td>导出JSON快照</td></tr>
          <tr><td>Alt+Shift+P</td><td>打印表格</td></tr>
          <tr><td>Alt+Shift+F</td><td>聚焦搜索框</td></tr>
          <tr><td>Alt+Shift+G</td><td>跳转到指定行</td></tr>
          <tr><td>Alt+Shift+L</td><td>切换深色/浅色主题</td></tr>
          <tr><td>Alt+Shift+Q</td><td>数据完整性校验</td></tr>
          <tr><td>Alt+Shift+T</td><td>切换测试模式</td></tr>
          <tr><td>Ctrl+Shift+D</td><td>连接协议诱骗器</td></tr>
          <tr><td>Alt+Shift+R</td><td>重置所有配置</td></tr>
          <tr><td>Ctrl+Shift+M</td><td>生成模拟数据</td></tr>
          <tr><td>Ctrl+Shift+F</td><td>FPS 监测面板</td></tr>
          <tr><td>Delete</td><td>删除选中行</td></tr>
          <tr><td>&#8593; / &#8595;</td><td>表格行导航</td></tr>
          <tr><td>Esc</td><td>停止测试</td></tr>
        </table>
        <div class="help-close">
          <button class="help-btn" @click="toggleHelp">关闭</button>
        </div>
      </div>
    </div>

    <!-- FPS 监测面板 -->
    <div v-if="fpsVisible" class="fps-panel" @dblclick="fpsVisible = false">
      <span class="fps-label">FPS</span>
      <span class="fps-value" :class="{ 'fps-good': fps >= 50, 'fps-ok': fps >= 30 && fps < 50, 'fps-bad': fps < 30 }">{{ fps }}</span>
    </div>

    <!-- 仪表控制悬浮窗 -->
    <div v-if="!dashboardMinimized && !MOBILE_WORKSPACE" class="dashboard-float" :style="floatStyle">
      <div class="float-header" @mousedown.stop="startDrag">
        <span>仪表控制</span>
        <button ref="dashboardCollapseRef" type="button" class="float-min-btn" title="收起面板" aria-label="收起仪表控制" @mousedown.stop @click="setDashboardMinimized(true)">—</button>
      </div>
      <div class="float-body">
        <Dashboard :active="!dashboardMinimized" />
      </div>
    </div>
    <!-- 最小化时的悬浮球 -->
    <button v-else-if="!MOBILE_WORKSPACE" ref="dashboardExpandRef" type="button" class="dashboard-float-min" aria-label="展开仪表控制" @click="setDashboardMinimized(false)">
      仪表
    </button>
  </div>
</template>

<script setup>
import { onMounted, computed, ref, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSSE } from './composables/useSSE'
import { useHeartbeat } from './composables/useHeartbeat'
import { useToast } from './composables/useToast'
import { useTestStore } from './stores/test'
import { useShortcuts } from './composables/useShortcuts'
import { useConfirm } from './composables/useConfirm'
import { useDialogFocus } from './composables/useDialogFocus.js'
import { useLoading } from './composables/useLoading'
import { useTheme } from './composables/useTheme'
import { useShellShortcuts } from './features/shell/shortcuts.js'
import { useFloatingPanel } from './features/shell/floatingPanel.js'
import { useStatusIndicators } from './features/shell/statusIndicators.js'
import { useSplash } from './features/shell/splash.js'
import { shellMode } from './features/shell/routes.js'
import { MOBILE_WORKSPACE, MOBILE_CACHED_VIEWS, DESKTOP_CACHED_VIEWS } from './features/shell/mobileWorkspace.js'
import { STANDALONE_TEST_LIST } from './features/tests/registry.js'
import { TASK_LABELS } from './features/tests/taskModel.js'
import { useTaskEvents } from './features/tests/useTaskEvents.js'
import TaskStatus from './features/tests/components/TaskStatus.vue'
import Dashboard from './views/Dashboard.vue'

const { connected: sseConnected, reconnectCount } = useSSE()
const { quality, uptime, latency, healthError } = useHeartbeat()
const { toasts, removeToast, showToast } = useToast()
const testStore = useTestStore()
const route = useRoute()
const currentMode = computed(() => shellMode(route.name))
const routeKey = computed(() => route.name || 'unknown')
const testTabStrip = ref(null)
watch([routeKey, testTabStrip], async () => {
  await nextTick()
  const strip = testTabStrip.value
  const activeTab = strip?.querySelector('[aria-current="page"]')
  if (!activeTab) return
  const stripBounds = strip.getBoundingClientRect(), tabBounds = activeTab.getBoundingClientRect()
  if (tabBounds.left < stripBounds.left) strip.scrollLeft += tabBounds.left - stripBounds.left
  else if (tabBounds.right > stripBounds.right) strip.scrollLeft += tabBounds.right - stripBounds.right
}, { flush: 'post' })
const cachedViews = MOBILE_WORKSPACE ? MOBILE_CACHED_VIEWS : DESKTOP_CACHED_VIEWS
const { emit: emitShortcut, helpVisible, toggleHelp } = useShortcuts()
const { confirmState, _resolve } = useConfirm()
const confirmDialogRef = ref(null)
const helpDialogRef = ref(null)
useDialogFocus(() => confirmState.visible, confirmDialogRef, { onEscape: () => _resolve(false) })
useDialogFocus(() => helpVisible.value, helpDialogRef, { onEscape: toggleHelp })
const { isLoading, loadingText } = useLoading()
useTaskEvents()

const { isDark, toggleTheme: applyTheme, initTheme } = useTheme()
function toggleTheme() {
  applyTheme()
  showToast(isDark.value ? '已切换到深色主题' : '已切换到浅色主题', 'info')
}
onMounted(() => {
  initTheme()
  document.documentElement.classList.add('mobile-view')
})
const { splashVisible, splashFading } = useSplash()
const { dashboardMinimized, floatStyle, startDrag } = useFloatingPanel()
const dashboardCollapseRef = ref(null)
const dashboardExpandRef = ref(null)
async function setDashboardMinimized(value) {
  const control = value ? dashboardCollapseRef.value : dashboardExpandRef.value
  const restoreFocus = document.activeElement === control
  dashboardMinimized.value = value
  await nextTick()
  if (restoreFocus && dashboardMinimized.value === value) {
    (value ? dashboardExpandRef.value : dashboardCollapseRef.value)?.focus()
  }
}
const { clock, serverHost, fpsVisible, fps } = useStatusIndicators({ tick: () => testStore.tick() })
useShellShortcuts({
  isRunning: () => testStore.running,
  requestStop: () => testStore.requestStop(), emitShortcut, toggleHelp, toggleTheme,
  toggleFps: () => { fpsVisible.value = !fpsVisible.value },
})
</script>

<style>
/* 令牌由 styles/tokens.css 统一提供, 此处不再定义 :root 变量 */
body { margin: 0; background: var(--bg-primary); color: var(--text-primary); font-family: var(--font-sans); }

.app { min-height: 100vh; padding-bottom: 30px; }
.skip-link { position:fixed; top:12px; left:12px; z-index:100002; min-height:var(--control-height); padding:5px 14px; line-height:20px; border:1px solid var(--border-primary); border-radius:var(--radius-control); color:var(--text-primary); background:var(--bg-card); text-decoration:none; opacity:0; clip-path:inset(50%); pointer-events:none; }
.skip-link:focus-visible { opacity:1; clip-path:none; pointer-events:auto; }

html, body { overflow-x: hidden; }
#app { overflow-x: hidden; }

/* 全局移除number输入框的上下箭头 */
input[type="number"]::-webkit-inner-spin-button,
input[type="number"]::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
input[type="number"] {
  -moz-appearance: textfield;
  appearance: textfield;
}

/* 阻止横向滚动链式传播到浏览器导航 */
.table-wrap,
.pd-table-wrap,
.test-table-wrap,
.tabs-scroll,
.sub-tabs,
.tab-bar,
.tab-container,
.dev-grid {
  overscroll-behavior-x: contain;
}

/* ── 顶部导航栏 ── */
.tabs {
  display: flex;
  align-items: center;
  padding: 8px max(var(--shell-gutter), calc((100vw - var(--shell-max-width)) / 2 + var(--shell-gutter)));
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-subtle);
  gap: 12px;
}
.tabs-scroll {
  display: flex;
  gap: 4px;
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: none;
}
.tabs-scroll::-webkit-scrollbar { display: none; }
.tabs-scroll a {
  display: inline-flex;
  align-items: center;
  min-height: var(--control-height);
  color: var(--text-secondary);
  text-decoration: none;
  height: var(--control-height);
  padding: 5px 14px;
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  font-size: 13px;
  line-height: 20px;
  transition: background-color var(--dur-fast), border-color var(--dur-fast), color var(--dur-fast);
  white-space: nowrap;
  flex-shrink: 0;
}
.tabs-scroll a:hover { color:var(--text-primary); background:var(--surface-hover); }
.tabs-scroll a.router-link-active { color:var(--accent); background:var(--surface-active); border-color:var(--border-primary); font-weight:600; }
.tabs-scroll a:focus-visible { outline-offset:-3px; }
.sub-tabs { border-bottom-color:var(--border-default); }
.sub-tabs .tabs-scroll a.router-link-active { background:var(--bg-card); color:var(--text-primary); border-color:var(--border-default); box-shadow:inset 0 -2px 0 var(--accent); }
/* 修复163: 测试运行时协议诱骗入口置灰不可点 */
.tabs-scroll a.nav-disabled {
  opacity: 0.4;
  cursor: not-allowed;
  pointer-events: none;
  background: none;
}
.nav-dev-tag { font-size: 9px; font-weight: 600; padding: 0 5px; border-radius: var(--radius-control); background: var(--warning); color: #fff; margin-left: 4px; letter-spacing: 0.3px; vertical-align: middle; }
.nav-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

/* ── 心跳质量指示器 ── */
.heartbeat-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
}
.hb-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
  flex-shrink: 0;
}
.hb-green { background: var(--success); box-shadow: 0 0 6px var(--success); }
.hb-yellow { background: var(--warning); box-shadow: 0 0 6px var(--warning); }
.hb-red { background: var(--danger); animation: hb-pulse 1s infinite; }
@keyframes hb-pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.3; } }
.hb-uptime {
  font-size: 11px;
  color: var(--text-secondary);
  font-family: 'Consolas', monospace;
}

/* ── 全局进度条 ── */
.global-progress {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 16px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-default);
}
.gp-track {
  flex: 1;
  height: 6px;
  background: var(--bg-input);
  border-radius: var(--radius-full);
  overflow: hidden;
  position: relative;
}
.gp-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--accent-strong), var(--accent));
  border-radius: var(--radius-full);
  transition: width 0.4s ease;
  position: relative;
  overflow: hidden;
}
.gp-shimmer {
  position: absolute;
  top: 0; left: 0; right: 0; bottom: 0;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.25), transparent);
  animation: gp-shimmer 1.5s infinite;
}
@keyframes gp-shimmer {
  0% { transform: translateX(-100%); }
  100% { transform: translateX(100%); }
}
.gp-text {
  font-size: 11px;
  color: var(--text-secondary);
  font-family: 'Consolas', monospace;
  white-space: nowrap;
}

/* ── Toast 通知 ── */
.toast-container {
  position: fixed;
  top: 16px;
  right: 16px;
  z-index: 9999;
  display: flex;
  flex-direction: column;
  gap: 8px;
  pointer-events: none;
  max-width: calc(100vw - 32px);
}
.toast {
  padding: 12px 20px;
  border-radius: var(--radius-control);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
  animation: toast-slideIn var(--dur-base) var(--ease-out);
  max-width: min(400px, calc(100vw - 32px));
  box-shadow:var(--shadow-md);
  pointer-events: auto;
  transition: opacity 0.3s;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.toast:hover { opacity: 0.85; }
.toast-info { background: var(--button-primary); }
.toast-success { background: var(--button-success); }
.toast-warning { background: var(--button-warning); }
.toast-error { background: var(--button-danger); }
@keyframes toast-slideIn {
  from { transform: translateX(100%); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}

/* ── 底部状态栏 ── */
.status-bar-bottom {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 28px;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 0 16px;
  background: var(--bg-secondary);
  border-top: 1px solid var(--border-default);
  font-size:12px;
  color:var(--text-secondary);
  z-index:9000;
  box-sizing: border-box;
}
.sb-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}
.sb-mono { font-family:var(--font-mono); }
.sb-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}
.sb-green { background: var(--success); box-shadow: 0 0 4px var(--success); }
.sb-red { background: var(--danger); animation: hb-pulse 1s infinite; }
.sb-host { color: var(--accent); }
.sb-timer { color: var(--warning); }
.sb-spacer { flex: 1; }
.sb-clock { min-width: 56px; text-align: right; }

/* ── SSE 断连横幅 ── */
.disconnect-banner {
  position: fixed;
  bottom: 28px;
  left: 0;
  right: 0;
  background: var(--danger);
  color: white;
  text-align: center;
  padding: 6px;
  font-size: 13px;
  z-index: 9998;
  animation: banner-slideDown var(--dur-base) var(--ease-out);
}
@keyframes banner-slideDown {
  from { transform: translateY(100%); }
  to { transform: translateY(0); }
}

/* ── 帮助面板 ── */
.help-overlay {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.6);
  z-index: 10000;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: toast-slideIn var(--dur-base) var(--ease-out);
}
.help-box {
  background: var(--bg-card);
  border-radius: var(--radius-dialog);
  padding: 28px 36px;
  max-width: 500px;
  max-height: 80vh;
  overflow-y: auto;
  border: 1px solid var(--border-default);
  box-shadow:var(--shadow-lg);
}
.help-box h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: var(--text-primary);
}
.help-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.help-table td {
  padding: 5px 12px;
  border-bottom: 1px solid var(--border-subtle);
}
.help-table td:first-child {
  color: var(--accent);
  font-family: 'Consolas', monospace;
  white-space: nowrap;
  width: 140px;
}
.help-table td:last-child {
  color: var(--text-secondary);
}
.help-close {
  text-align: center;
  margin-top: 18px;
}
.help-btn {
  padding: 7px 24px;
  border: none;
  border-radius: var(--radius-control);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  background:var(--button-primary);
  color:var(--button-foreground);
}
.help-btn:hover { background:var(--button-primary-hover); }

/* ── 启动加载动画 (Splash Screen) ── */
.splash {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: var(--bg-primary);
  z-index: 99999;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 20px;
  transition: opacity 0.4s ease;
}
.splash.splash-hide { opacity: 0; pointer-events: none; }
.splash-logo {
  font-size: 24px;
  font-weight: 700;
  color: var(--text-primary);
  letter-spacing: 2px;
}
.splash-spinner {
  width: 40px;
  height: 40px;
  border: 3px solid var(--accent-bg);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: splash-spin 0.8s linear infinite;
}
@keyframes splash-spin {
  to { transform: rotate(360deg); }
}
.splash-tip {
  font-size: 13px;
  color: var(--text-secondary);
}

/* ── 全屏加载遮罩 (Loading Overlay) ── */
.loading-overlay {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.5);
  z-index: 99998;
  display: flex;
  align-items: center;
  justify-content: center;
}
.loading-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  padding: 32px 48px;
  background: var(--bg-card);
  border-radius: var(--radius-dialog);
  border: 1px solid var(--border-default);
  box-shadow:var(--shadow-lg);
}
.loading-spinner {
  width: 36px;
  height: 36px;
  border: 3px solid var(--accent-bg);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: splash-spin 0.8s linear infinite;
}
.loading-text {
  font-size: 14px;
  color: var(--text-primary);
}

/* ── 确认对话框 ── */
.confirm-overlay {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.6);
  z-index: 10001;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.confirm-form { margin: 0; width: 100%; max-width: 420px; }
.confirm-box {
  background: var(--bg-card);
  border-radius: var(--radius-dialog);
  padding: 28px 36px;
  width: 100%;
  max-width: 420px;
  max-height: calc(100vh - 40px);
  max-height: calc(100dvh - 40px);
  overflow-y: auto;
  border: 1px solid var(--border-default);
  box-shadow:var(--shadow-lg);
  text-align: center;
}
.confirm-msg {
  font-size: 15px;
  color: var(--text-primary);
  margin: 0 0 20px 0;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.confirm-input {
  width: 100%;
  box-sizing: border-box;
  padding: 8px 12px;
  margin-bottom: 16px;
  font-size: 14px;
  border-radius: var(--radius-control);
  border: 1px solid var(--border-default);
  background: var(--bg-input);
  color: var(--text-primary);
}
.confirm-input:focus {
  outline: none;
  border-color: var(--accent);
}
.confirm-btn-group {
  display: flex;
  gap: 12px;
  justify-content: center;
}

/* ── 运行状态指示器 ── */
.run-indicator {
  display: flex;
  align-items: center;
  gap: 5px;
  padding-left: 10px;
}
.run-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--success);
  animation: run-pulse 1.2s ease-in-out infinite;
}
@keyframes run-pulse {
  0%, 100% { box-shadow: 0 0 4px var(--success); transform: scale(1); }
  50% { box-shadow: 0 0 12px var(--success); transform: scale(1.3); }
}
.run-text {
  font-size: 11px;
  color: var(--success);
  font-weight: 600;
}

/* ── FPS 监测面板 ── */
.fps-panel {
  position: fixed;
  bottom: 40px;
  right: 16px;
  z-index: 9500;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-card);
  font-family: 'Consolas', monospace;
  font-size: 12px;
  box-shadow:var(--shadow-md);
  cursor: pointer;
}
.fps-label { color: var(--text-secondary); }
.fps-value { font-weight: 700; }
.fps-value.fps-good { color: var(--success); }
.fps-value.fps-ok { color: var(--warning); }
.fps-value.fps-bad { color: var(--danger); }

/* ── 浅色主题覆盖已迁移至 styles/tokens.css ── */

/* Narrow-screen shell only. Each feature owns its own cards, forms and grids. */
@media (max-width: 900px) {
  .mobile-view .tabs { padding:8px 12px; }
  .mobile-view .hb-uptime { display:none; }
  .mobile-view .sb-host, .mobile-view .sb-clock, .mobile-view .sb-timer { display:none; }
  .mobile-view main { padding:12px !important; }
  .mobile-view .status-bar-bottom { gap:10px; padding-inline:12px; }
}

/* ── 仪表控制悬浮窗 ── */
.dashboard-float {
  position: fixed;
  bottom: 20px;
  right: 20px;
  width: 380px;
  max-width: calc(100vw - 24px);
  max-height: 70vh;
  z-index: 9999;
  background: var(--bg-card, #1a1d28);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-card);
  box-shadow:var(--shadow-lg);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.float-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  cursor: move;
  background: rgba(0,0,0,0.2);
  border-bottom: 1px solid var(--border-default);
  font-size: 13px;
  font-weight: 600;
}
.float-header button {
  background: none;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 16px;
  /* 修复157: 原热区仅 ~16x19px, 点击易落到 header 拖拽区被移动抢占; 加大热区 */
  padding: 5px 10px;
  min-width: 32px;
  min-height: var(--control-height);
  line-height: 20px;
  border-radius: var(--radius-control);
}
.float-header button:hover {
  background: rgba(255, 255, 255, 0.08);
  color: var(--text-primary);
}
.float-body {
  overflow-y: auto;
  flex: 1;
  padding: 12px;
}
.dashboard-float-min {
  position: fixed;
  bottom: 20px;
  right: 20px;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background:var(--button-primary);
  color:var(--button-foreground);
  border:1px solid var(--border-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 9999;
  box-shadow: 0 4px 16px var(--accent-glow);
  font-size: 12px;
  font-weight: 600;
}

/* ── 悬浮窗内小窗口适配覆盖 ── */
.dashboard-float .card {
  padding: 12px !important;
}
.dashboard-float h1 {
  font-size: 16px !important;
  margin-bottom: 8px !important;
}
.dashboard-float .dashboard {
  padding: 0 !important;
}
.dashboard-float .inst-grid {
  grid-template-columns: minmax(0, 1fr) !important;
}
.dashboard-float .scope-image-container {
  min-height: 140px !important;
  max-height: 200px !important;
}
.dashboard-float .scope-image-container img {
  max-height: 200px !important;
}

/* Floating instruments remain bounded on a small display; desktop never inherits these rules. */
@media (max-width:900px) {
  .mobile-view .dashboard-float { width:calc(100vw - 24px); max-height:60vh; right:12px; bottom:40px; }
  .mobile-view .dashboard-float-min { width:48px; height:48px; bottom:40px; right:12px; }
}

/* ── 主题切换按钮 ── */
.theme-toggle-btn {
  height:var(--control-height);
  min-width:var(--control-height);
  padding:5px 8px;
  border:1px solid var(--border-default);
  border-radius: var(--radius-control);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  font-size: 15px;
  cursor: pointer;
  transition:background-color var(--dur-fast), border-color var(--dur-fast), color var(--dur-fast), box-shadow var(--dur-fast);
  line-height: 1;
}
.theme-toggle-btn:hover {
  color: var(--accent);
  border-color: var(--border-primary);
  box-shadow:var(--shadow-sm);
}

/* ── 路由过渡动画 ── */
.page-enter-from {
  opacity: 0;
}
.page-enter-active {
  transition: opacity var(--dur-base) var(--ease-out);
}
.page-leave-active {
  transition: opacity var(--dur-fast) ease-in;
}
.page-leave-to {
  opacity: 0;
}

/* Desktop/mobile precision without reaching into feature-owned component layouts. */
.help-btn { height:var(--control-height); padding-top:5px; padding-bottom:5px; line-height:20px; }
.nav-right { min-width:0; }
.dashboard-float-min { appearance:none; font-family:var(--font-sans); }
.float-header { background:var(--surface-inset); }
@media (max-width:600px) {
  .tabs:not(.sub-tabs) { flex-wrap:wrap; row-gap:8px; }
  .mode-tabs { flex-basis:100%; }
  .nav-right { width:100%; justify-content:flex-end; }
  .tabs-scroll a { padding-inline:12px; }
  .confirm-box,.help-box { padding:24px 20px; }
}
@media (prefers-reduced-motion:reduce) {
  .tabs-scroll a,.theme-toggle-btn,.page-enter-active,.page-leave-active { transition:none; }
}
</style>
