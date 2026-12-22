import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const target = process.env.TWIGGY_API_TARGET || 'http://127.0.0.1:8000';
export default defineConfig({
  plugins: [react()],
  cacheDir: './.vite-cache',
  server: { proxy: { '/api': { target, changeOrigin: true } } },
  preview: { proxy: { '/api': { target, changeOrigin: true } } },
});
