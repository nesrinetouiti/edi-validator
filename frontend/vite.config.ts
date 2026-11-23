/// <reference types="vitest" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  root: fileURLToPath(new URL('.', import.meta.url)),
  css: { postcss: fileURLToPath(new URL('.', import.meta.url)) },
  plugins: [react()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173,
    // node_modules peut être une jonction vers une autre copie du dépôt : ses fichiers (polices) restent servis.
    fs: { allow: [fileURLToPath(new URL('../../../..', import.meta.url))] },
    // Développement : le service FastAPI est relayé sous /api (même origine : cookie de session et contrôle d'origine).
    proxy: { '/api': { target: process.env.EDI_API_TARGET ?? 'http://127.0.0.1:8000', rewrite: (p) => p.replace(/^\/api/, '') } },
  },
  // Bibliothèques séparées du code de l'application : fichiers plus petits, mieux mis en cache entre deux versions.
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          ui: ['@radix-ui/react-dialog', '@radix-ui/react-tabs', '@radix-ui/react-tooltip', '@tanstack/react-query', 'sonner'],
        },
      },
    },
  },
  // Production locale (npm run preview) : même relais /api que le développement.
  preview: {
    port: 4173,
    proxy: { '/api': { target: process.env.EDI_API_TARGET ?? 'http://127.0.0.1:8000', rewrite: (p) => p.replace(/^\/api/, '') } },
  },
  test: {
    environment: 'jsdom',
    // Les tests d'écran du prototype tournent sur la démonstration ; realApi est testé à part, fetch simulé.
    env: { VITE_USE_DEMO: 'true' },
    globals: true,
    setupFiles: ['src/test/setup.ts'],
  },
})
