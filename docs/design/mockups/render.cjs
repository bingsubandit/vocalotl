// Render every mockup to ../png (1440x900 and 390x844, deviceScaleFactor 2; "-full" = whole page) and optionally scan with axe-core.
// Usage: node docs/design/mockups/render.cjs [--axe /path/to/axe.min.js]   (Playwright must be resolvable: NODE_PATH or a local install)
// The committed PNGs were then quantised to 256 colours (Pillow, no dither) to keep the repository small.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const here = __dirname;
const out = path.join(here, '..', 'png');
const pages = ['home-first', 'home-returning', 'soundcheck', 'reading', 'result', 'map', 'progress', 'settings'];
const dark = ['result', 'map', 'progress'];
const axeAt = process.argv.indexOf('--axe');
(async () => {
  const b = await chromium.launch();
  const jobs = [];
  for (const n of pages) for (const w of [1440, 390]) jobs.push([n, w, '']);
  for (const n of dark) for (const w of [1440, 390]) jobs.push([n, w, 'dark']);
  jobs.push(['components', 1440, '']);
  for (const [n, w, theme] of jobs) {
    const h = w === 1440 ? 900 : 844;
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    p.on('pageerror', (e) => console.error('page error in', n, e.message));
    await p.goto('file://' + path.join(here, n + '.html') + (theme ? '?theme=' + theme : ''));
    await p.waitForTimeout(400);
    const base = path.join(out, n + (theme ? '-' + theme : '') + '-' + w);
    await p.screenshot({ path: base + '.png' });
    if ((await p.evaluate(() => document.documentElement.scrollHeight)) > h + 40) {
      // Full-page captures: pin fixed bars (tab bar, reading dock, bottom sheet) to the end of the page instead of mid-page.
      await p.addStyleTag({ content: 'body{position:relative} .tabbar,.dock,.sheet{position:absolute!important}' });
      await p.screenshot({ path: base + '-full.png', fullPage: true });
    }
    if (axeAt > 0) {
      await p.addScriptTag({ content: fs.readFileSync(process.argv[axeAt + 1], 'utf8') });
      const v = await p.evaluate(async () => (await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'] })).violations.map((x) => x.id + ' x' + x.nodes.length));
      console.log(n, theme || 'light', w, v.length ? v.join(', ') : 'axe: no violations');
    }
    await p.close();
  }
  await b.close();
})();
