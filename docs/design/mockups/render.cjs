// Render every mockup to ../png (1440x900 and 390x844, deviceScaleFactor 2; "-full" = whole page) and optionally scan with axe-core.
// Usage: node docs/design/mockups/render.cjs [--axe /path/to/axe.min.js]   (Playwright must be resolvable: NODE_PATH or a local install)
// The committed PNGs were then quantised to 256 colours (Pillow, no dither) to keep the repository small.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const here = __dirname;
const out = path.join(here, '..', 'png');
const pages = ['home-first', 'home-returning', 'soundcheck', 'reading', 'result', 'map', 'progress', 'settings'];
// State variants: [page, query, output name, widths, 'viewport' = no full-page capture]. session = details of an older session (2 Dec, with audio).
const variants = [
  ['session', 's=past', 'session-past', [1440, 390]],
  ['session', 's=noaudio', 'session-past-noaudio', [1440, 390]],
  ['session', 'menu=1', 'session-past-menu', [1440], 'viewport'],
  ['progress', 'hover=1', 'progress-hover', [1440], 'viewport'],
  ['map', 'trail=1', 'map-trail-hover', [1440], 'viewport'],
];
const dark = ['result', 'session', 'map', 'progress']; // session-dark = the 2 Dec session
const axeAt = process.argv.indexOf('--axe');
(async () => {
  const b = await chromium.launch();
  const jobs = [];
  for (const n of pages) for (const w of [1440, 390]) jobs.push([n, w, '']);
  for (const n of dark) for (const w of [1440, 390]) jobs.push([n, w, 'dark']);
  jobs.push(['components', 1440, '']);
  for (const [n, q, name, ws, only] of variants) for (const w of ws) jobs.push([n, w, '', q, name, only]);
  for (const [n, w, theme, q, name, only] of jobs) {
    const h = w === 1440 ? 900 : 844;
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    p.on('pageerror', (e) => console.error('page error in', n, e.message));
    await p.goto('file://' + path.join(here, n + '.html') + (theme ? '?theme=' + theme : q ? '?' + q : ''));
    await p.waitForTimeout(400);
    const base = path.join(out, (name || n) + (theme ? '-' + theme : '') + '-' + w);
    await p.screenshot({ path: base + '.png' });
    if (!only && (await p.evaluate(() => document.documentElement.scrollHeight)) > h + 40) {
      // Full-page captures: pin fixed bars (tab bar, reading dock, bottom sheet) to the end of the page instead of mid-page.
      await p.addStyleTag({ content: 'body{position:relative} .tabbar,.dock,.sheet{position:absolute!important}' });
      await p.screenshot({ path: base + '-full.png', fullPage: true });
    }
    if (axeAt > 0) {
      await p.addScriptTag({ content: fs.readFileSync(process.argv[axeAt + 1], 'utf8') });
      const v = await p.evaluate(async () => (await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'] })).violations.map((x) => x.id + ' x' + x.nodes.length));
      console.log(name || n, theme || 'light', w, v.length ? v.join(', ') : 'axe: no violations');
    }
    await p.close();
  }
  await b.close();
})();
