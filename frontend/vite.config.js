import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Calls to /api are forwarded to FastAPI, so the browser sees one origin
    // during development and CORS never gets in the way.
    proxy: {
      '/api': { target: process.env.VITE_API_BASE_URL || 'http://localhost:8000', changeOrigin: true },
      '/health': { target: process.env.VITE_API_BASE_URL || 'http://localhost:8000', changeOrigin: true },
    },
  },
  build: { outDir: 'dist', sourcemap: true },
})
