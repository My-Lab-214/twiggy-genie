import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [tailwindcss()],
  server: {
    host: '0.0.0.0', port: 5173, strictPort: true,
    proxy: {
      '/api': process.env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000',
      '/mcp': process.env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000'
    }
  }
});
