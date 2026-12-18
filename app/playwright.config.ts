import { defineConfig } from '@playwright/test';
import { resolve } from 'node:path';

const fixture = resolve(import.meta.dirname, 'tests/fixtures/mic.wav'); // the fake microphone: fixture.wav with a 5 s sound check in front (make_mic_fixture.py)
const external = process.env.E2E_BASE_URL; // e.g. the GitHub Pages URL

/// Storage settings every spec starts with, except the ones that test the first visit (they use an empty state): the
/// person has been through "Before you record" and keeps recordings, as before the settings existed. The key is
/// `STORAGE_SETTINGS_KEY` (src/lib/storageSettings.ts).
const seeded = (origin: string) => ({
  cookies: [],
  origins: [
    {
      origin,
      localStorage: [
        {
          name: 'vocalotl-storage',
          value: JSON.stringify({
            keepRecordings: true,
            keepProgress: true,
            destinationId: 'browser',
            introduced: true,
          }),
        },
      ],
    },
  ],
});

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
  // "prod": the built site (vite preview, or E2E_BASE_URL). "dev": only the gallery and listening specs, on the dev server, because
  // the component gallery and the listening audit are not part of the production build.
  projects: [
    {
      name: 'prod',
      testIgnore: /(gallery|listen)\.spec\.ts/,
      use: {
        storageState: seeded(
          new URL(external ?? 'http://localhost:4173/').origin,
        ),
      },
    },
    {
      name: 'dev',
      testMatch: /(gallery|listen)\.spec\.ts/,
      use: {
        baseURL: 'http://localhost:5174/',
        storageState: seeded('http://localhost:5174'),
      },
    },
  ],
  webServer: [
    ...(external
      ? []
      : [
          {
            command: 'npx vite preview --port 4173 --strictPort',
            url: 'http://localhost:4173/',
            reuseExistingServer: true,
          },
        ]),
    {
      command: 'npx vite --port 5174 --strictPort',
      url: 'http://localhost:5174/',
      reuseExistingServer: true,
    },
  ],
});
