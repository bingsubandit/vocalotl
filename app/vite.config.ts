import { svelte } from '@sveltejs/vite-plugin-svelte';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

const align = fileURLToPath(new URL('../crates/align/web', import.meta.url));

// base './': the site lives under /vocalotl/ on GitHub Pages and at / in development; every asset URL is relative.
export default defineConfig({
  base: './',
  plugins: [svelte()],
  resolve: {
    alias: { '@align': align },
    conditions: ['browser'],
  },
  server: { fs: { allow: ['..'] } },
  worker: { format: 'es' },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts'],
    setupFiles: ['src/test-setup.ts'],
    testTimeout: 60000,
  },
});
