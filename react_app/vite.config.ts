import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '127.0.0.1',
    proxy: (() => {
      const backendUrl = new URL(process.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000');
      if (
        !['http:', 'https:'].includes(backendUrl.protocol) ||
        !['127.0.0.1', 'localhost', '[::1]'].includes(backendUrl.hostname)
      ) {
        throw new Error('The development workbench backend must use an HTTP(S) loopback address.');
      }
      const target = backendUrl.href;
      const wsBackendUrl = target.replace(/^http/, 'ws');
      return {
        '/api': {
          target,
          changeOrigin: true,
        },
        '/health': {
          target,
          changeOrigin: true,
        },
        '/docs': {
          target,
          changeOrigin: true,
        },
        '/openapi.json': {
          target,
          changeOrigin: true,
        },
        '/stream': {
          target,
          changeOrigin: true,
        },
        '/ws': {
          target: wsBackendUrl,
          ws: true,
        },
      };
    })(),
  },
  build: {
    rollupOptions: {
      maxParallelFileOps: 2,
      output: {
        onlyExplicitManualChunks: true,
        manualChunks(id) {
          const moduleId = id.replaceAll('\\', '/');
          if (moduleId.includes('/node_modules/three/')) return 'three';
          if (moduleId.includes('/node_modules/@react-three/')) return 'react-three';
          if (moduleId.includes('/node_modules/framer-motion/')) return 'framer-motion';
          if (moduleId.includes('/node_modules/zustand/')) return 'zustand';
          if (moduleId.includes('/node_modules/dockview/')) return 'dockview';
          if (moduleId.includes('/node_modules/@ag-grid-community/')) return 'ag-grid';
          return undefined;
        },
      },
    },
    // Enable chunk size warnings
    chunkSizeWarningLimit: 500,
  },
})
