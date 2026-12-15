import { expect, test } from '@playwright/test';
import { writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

// The fake microphone plays the sound check protocol (3 s quiet, 3 s "aaah", then quiet) in a room with a 60 Hz mains hum (the fundamental and
// three harmonics, total -45 dBFS) over faint noise: the sound check must say so in plain words, with the way out.
const RATE = 16000;
const SECONDS = 12;
// Not under test-results: Playwright empties that folder before it launches the browser.
const hum = resolve(tmpdir(), `vocalotl-hum60-${process.pid}.wav`);

function wav(): Buffer {
  const n = RATE * SECONDS;
  const pcm = Buffer.alloc(n * 2);
  const shape = [1, 0.7, 0.5, 0.35];
  const scale =
    10 ** (-45 / 20) / Math.sqrt(shape.reduce((a, v) => a + (v * v) / 2, 0));
  let seed = 7;
  for (let i = 0; i < n; i++) {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    let v = (seed / 2 ** 32 - 0.5) * 0.0006;
    for (let k = 0; k < 4; k++)
      v += scale * shape[k] * Math.sin((2 * Math.PI * 60 * (k + 1) * i) / RATE);
    const t = i / RATE;
    if (t >= 3 && t < 6)
      for (let k = 1; k <= 10; k++)
        v += (0.1 / k) * Math.sin(2 * Math.PI * 140 * k * t);
    pcm.writeInt16LE(Math.round(Math.max(-1, Math.min(1, v)) * 32767), 2 * i);
  }
  const h = Buffer.alloc(44);
  h.write('RIFF', 0);
  h.writeUInt32LE(36 + pcm.length, 4);
  h.write('WAVEfmt ', 8);
  h.writeUInt32LE(16, 16);
  h.writeUInt16LE(1, 20);
  h.writeUInt16LE(1, 22);
  h.writeUInt32LE(RATE, 24);
  h.writeUInt32LE(RATE * 2, 28);
  h.writeUInt16LE(2, 32);
  h.writeUInt16LE(16, 34);
  h.write('data', 36);
  h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}
writeFileSync(hum, wav());

test.use({
  launchOptions: {
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      `--use-file-for-fake-audio-capture=${hum}`,
      ...(process.env.E2E_NO_SANDBOX ? ['--no-sandbox'] : []),
    ],
    ...(process.env.E2E_CHROME
      ? { executablePath: process.env.E2E_CHROME }
      : {}),
  },
});

test('sound check in a room with a 60 Hz hum: finding with the plain-word fix', async ({ page }) => {
  await page.goto('./');
  await page.getByTestId('start-mic').click();
  await page.getByTestId('run-check').click();
  await expect(
    page.getByRole('heading', { name: 'Sound check result' }),
  ).toBeVisible({ timeout: 30_000 });
  const problems = page.getByTestId('problems');
  await expect(problems).toContainText(
    'There is a steady hum in the background.',
  );
  await expect(problems).toContainText(
    'Unplug nearby chargers or move away from them.',
  );
});
