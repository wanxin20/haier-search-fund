import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import {defineConfig, loadEnv} from 'vite';

export default defineConfig(({mode}) => {
  const env = loadEnv(mode, '.', '');
  return {
    plugins: [react(), tailwindcss()],
    define: {
      'process.env.GEMINI_API_KEY': JSON.stringify(env.GEMINI_API_KEY),
    },
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    server: {
      port: 3000,
      hmr: process.env.DISABLE_HMR !== 'true',
      // 仅代理本地 Agent 请求到 haier_agent (localhost:8765)
      // 云端 API 由前端直连，不经过代理
      proxy: {
        '/agent': {
          target: 'http://localhost:8765',
          changeOrigin: true,
        },
        '/health': {
          target: 'http://localhost:8765',
          changeOrigin: true,
        },
      },
    },
  };
});
