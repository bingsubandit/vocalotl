import { defineConfig } from '@playwright/test';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, 'tests/fixtures/fixture.wav');
const external = process.env.E2E_BASE_URL; // e.g. the GitHub Pages URL

export default defineConfig({
  testDir: 'e2e',
  timeout: 180_000,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: external ?? 'http://localhost:4173/',
    permissions: ['microphone'],
    deviceScaleFactor: 1,
    launchOptions: {
      args: [
        '--use-fake-device-for-media-stream',
        '--use-fake-ui-for-media-stream',
        `--use-file-for-fake-audio-capture=${fixture}`,
      ],
    },
  },
  webServer: external
    ? undefined
    : {
        command: 'npx vite preview --port 4173 --strictPort',
        url: 'http://localhost:4173/',
        reuseExistingServer: true,
      },
});
