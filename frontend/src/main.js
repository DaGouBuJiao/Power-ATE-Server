import { createApp } from 'vue'
import { createPinia } from 'pinia'
import './styles/tokens.css'
import './style.css'
import './styles/instrument-readings.css'
import App from './App.vue'
import router from './router'
import { useSharedUI } from './composables/useSharedUI'
import { createShellBootstrap } from './features/shell/bootstrap.js'

// 测试和表单状态共用实时通道。路由由各浏览器单独管理。
const bootstrap = createShellBootstrap({ router, getShared: useSharedUI })
bootstrap.start()

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.onUnmount(bootstrap.dispose)
app.mount('#app')

// 刷新后首屏稳定 (3s) 清除重载标记, 恢复后续 chunk 失败自动刷新能力
// (标记未清除期间再失败不重刷, 防止新版本也损坏时无限循环刷新)
bootstrap.mounted()

if (import.meta.hot) import.meta.hot.dispose(() => { bootstrap.dispose(); app.unmount() })
