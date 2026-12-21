import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': process.env.VITE_DEV_API_TARGET || 'http://127.0.0.1:3000',
      '/mcp': process.env.VITE_DEV_API_TARGET || 'http://127.0.0.1:3000'
    }
  }
});
