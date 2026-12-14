import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    // 智能问答版固定 5174：与原项目（5173）错开，两套可以同时运行。
    // strictPort 让端口被占用时直接报错，避免 vite 悄悄换端口导致白屏。
    port: 5174,
    strictPort: true,
  },
})
