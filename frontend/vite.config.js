import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    // 固定 5173；strictPort 让端口被占用时直接报错，
    // 避免 vite 悄悄换成 5174 而启动脚本仍打开 5173 的空白页。
    port: 5173,
    strictPort: true,
  },
})
