import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [
    vue(),
    // 移除 VitePWA
  ],
  build: {
    rollupOptions: { input: { main: fileURLToPath(new URL('./index.html', import.meta.url)) } },
    target: 'chrome83',  // 兼容 QWebEngineView Chromium 83
    outDir: '../src/report/templates/dist',  // 构建产物输出到 Flask 静态目录
    emptyOutDir: true,  // 每次构建清理旧产物
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8080',
      '/ws': { target: 'ws://127.0.0.1:8080', ws: true }
    }
  }
})
