import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 把 /api 转发到后端，避免前端跨域配置
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET || 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
