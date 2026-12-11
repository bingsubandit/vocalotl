// Playwright test: headless Chromium, fake audio device fed from a WAV file.
// Usage: node test.js   (set CHROMIUM_ARGS_EXTRA to add flags)
const { chromium } = require('playwright');
const path = require('path'),
  os = require('os'),
  fs = require('fs');
const make = require('./make-wavs');
(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rawaudio-'));
  const wavs = make(dir),
    srv = require('http').createServer((q, r) => {
      r.setHeader('content-type', 'text/html');
      r.end(fs.readFileSync(path.join(__dirname, 'index.html')));
    });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const page_url = 'http://localhost:' + srv.address().port + '/';
  const results = [];
  const cases = [
    ['clean', false],
    ['agc', false],
    ['gate', false],
    ['lowpass', false],
    ['clean', true],
  ];
  for (const [name, wantDefault] of cases) {
    const browser = await chromium.launch({
      args: [
        '--use-fake-device-for-media-stream',
        '--use-fake-ui-for-media-stream',
        '--use-file-for-fake-audio-capture=' + wavs[name],
        '--autoplay-policy=no-user-gesture-required',
      ],
    });
    const ctx = await browser.newContext({ permissions: ['microphone'] });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => console.log('pageerror', e.message));
    await page.goto(page_url);
    if (wantDefault) await page.check('#wantDefault');
    await page.click('#go');
    await page.waitForFunction(
      () => /Done|failed/.test(document.getElementById('status').textContent),
      null,
      { timeout: 40000 },
    );
    const status = await page.textContent('#status');
    if (/failed/.test(status)) {
      console.log('STOP: capture failed:', status);
      await browser.close();
      process.exit(2);
    }
    const r = await page.evaluate(() => ({
      settings: JSON.parse(document.getElementById('settings').textContent),
      verdict: document.getElementById('verdict').innerText,
      meas: document.getElementById('meas').textContent,
    }));
    const s = r.settings;
    console.log(
      `\n=== input=${name}${wantDefault ? ' (browser-default constraints)' : ' (raw request)'} ===`,
    );
    console.log('requested', JSON.stringify(s.requested));
    console.log(
      'getSettings',
      JSON.stringify(s.settings),
      'ctxSampleRate',
      s.contextSampleRate,
    );
    console.log(r.verdict);
    results.push({ name, wantDefault, verdict: r.verdict });
    if (name === 'clean' && !wantDefault) {
      // A/B on the clean input
      await page.click('#ab');
      await page.waitForFunction(() => window.__ab, null, { timeout: 40000 });
      console.log(
        'A/B:',
        JSON.stringify(await page.evaluate(() => window.__ab)),
      );
    }
    await browser.close();
  }
  fs.rmSync(dir, { recursive: true });
  srv.close();
})();
