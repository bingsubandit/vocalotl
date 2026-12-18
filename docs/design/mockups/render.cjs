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
// Storage and sync round (2026-12-15). Variants are [page, query, output name, widths, only, themes].
pages.push('first-use', 'upgrade-notice', 'settings-data', 'settings-sync', 'settings-delete');
dark.push('first-use', 'upgrade-notice', 'settings-data', 'settings-sync', 'settings-delete');
variants.push(
  ['result-status', 's=res', 'result-status-res', [1440, 390], , ['light', 'dark']],
  ['result-status', 's=rec', 'result-status-rec', [1440, 390]],
  ['result-status', 's=drive', 'result-status-drive', [1440, 390]],
  ['result-status', 's=wait', 'result-status-wait', [1440, 390]],
  ['result-status', 's=failed', 'result-status-failed', [1440, 390]],
  ['result-status', 's=none', 'result-status-none', [1440, 390]],
  ['result-status', 's=deleted', 'result-status-deleted', [1440, 390], , ['light', 'dark']],
  ['soundcheck', 's=off', 'soundcheck-off', [1440, 390], , ['light', 'dark']],
  ['soundcheck', 's=locked', 'soundcheck-locked', [1440, 390]],
  ['first-use', 'd=drive', 'first-use-drive', [1440, 390]],
  ['first-use', 'rec=0&prog=0', 'first-use-off', [1440, 390]],
  ['settings-data', 'c=off', 'settings-data-off', [1440, 390], , ['light', 'dark']],
  ['session-audio', 's=none', 'session-audio-none', [1440, 390], , ['light', 'dark']],
  ['session-audio', 's=cloud', 'session-audio-cloud', [1440, 390]],
  ['progress-audio', '', 'progress-audio', [1440, 390], , ['light', 'dark']],
  ['progress-audio', 'menu=1', 'progress-audio-menu', [1440], 'viewport'],
);
// Goals round (M4b, 2026-12-15): goal profiles, label-free map, take comparison. Review index: docs/design/goals-review-1.md.
const goalPages = ['goal-start', 'goal-edit', 'goal-mix', 'map-free', 'home-goal', 'session-goal', 'progress-goal', 'compare'];
pages.push(...goalPages);
dark.push(...goalPages);
variants.push(
  ['goal-edit', 'p=higher', 'goal-edit-higher', [1440, 390]],
  ['goal-edit', 'focus=1', 'goal-edit-focus', [1440]],
  ['map-free', 'v=list', 'map-free-list', [1440, 390], , ['light', 'dark']],
  ['map-free', 'labels=0', 'map-free-nolabels', [1440, 390]],
  ['map-free', 'v=list&labels=0', 'map-free-list-nolabels', [1440]],
  ['home-goal', 'p=explore', 'home-goal-explore', [1440, 390], , ['light', 'dark']],
  ['home-goal', 'p=higher', 'home-goal-higher', [1440, 390]],
  ['session-goal', 'p=explore', 'session-goal-explore', [1440, 390]],
  ['progress-goal', 'p=explore', 'progress-goal-explore', [1440, 390], , ['light', 'dark']],
);
// Privacy policy round (2026-12-15): static page app/public/privacy.html. Review index: docs/design/privacy-review-1.md.
pages.push('privacy');
dark.push('privacy');
// Perception estimate and practice round (M3c and M4c, 2026-12-17). Review index: docs/design/m3c-m4c-review-1.md.
const m3Pages = ['perception-result', 'perception-why', 'perception-evidence', 'perception-settings', 'perception-bands', 'practice', 'practice-live', 'drill'];
pages.push(...m3Pages);
dark.push('perception-result', 'perception-why', 'perception-evidence', 'practice-live', 'drill');
variants.push(
  ['perception-result', 'b=1', 'perception-result-b1', [1440, 390]],
  ['perception-result', 'b=2', 'perception-result-b2', [1440]],
  ['perception-result', 'b=3', 'perception-result-b3', [1440, 390]],
  ['perception-result', 'b=5', 'perception-result-b5', [1440]],
  ['perception-result', 's=less', 'perception-result-less', [1440, 390], , ['light', 'dark']],
  ['perception-result', 's=short', 'perception-result-short', [1440, 390]],
  ['perception-result', 's=noisy', 'perception-result-noisy', [1440, 390]],
  ['perception-result', 's=invite', 'perception-result-invite', [1440, 390]],
  ['perception-result', 's=hidden', 'perception-result-hidden', [1440]],
  ['perception-result', 's=hide-dialog', 'perception-result-hide-dialog', [1440, 390], 'viewport'],
  ['perception-result', 'menu=1', 'perception-result-menu', [1440], 'viewport'],
  ['perception-why', 's=less', 'perception-why-less', [1440]],
  ['perception-why', 'm=1', 'perception-why-missing', [1440, 390]],
  ['perception-result', 'm=1', 'perception-result-missing', [1440, 390]],
  ['perception-why', 'exp=none', 'perception-why-noexp', [1440]],
  ['perception-settings', 's=off', 'perception-settings-off', [1440, 390]],
  ['practice-live', 's=ready', 'practice-live-ready', [1440, 390]],
  ['practice-live', 's=uncertain', 'practice-live-uncertain', [1440, 390]],
  ['practice-live', 's=silent', 'practice-live-silent', [1440, 390]],
  ['practice-live', 's=explore', 'practice-live-explore', [1440]],
  ['practice-live', 'aim=raise', 'practice-live-raise', [1440]],
  ['drill', 'd=pitch&s=listen', 'drill-pitch-listen', [1440, 390]],
  ['drill', 'd=pitch&s=try', 'drill-pitch-try', [1440, 390]],
  ['drill', 'd=pitch&s=replay', 'drill-pitch-replay', [1440, 390]],
  ['drill', 'd=resonance&s=listen', 'drill-resonance-listen', [1440, 390], , ['light', 'dark']],
  ['drill', 'd=resonance&s=try', 'drill-resonance-try', [1440, 390]],
  ['drill', 'd=resonance&s=replay', 'drill-resonance-replay', [1440, 390]],
  ['drill', 'd=both&s=listen', 'drill-both-listen', [1440, 390]],
  ['drill', 'd=both&s=try', 'drill-both-try', [1440, 390]],
  ['drill', 'd=both&s=replay', 'drill-both-replay', [1440, 390]],
);
// Claims, Drive and voice quality round (2026-12-17). Review index: docs/design/progress-drive-vq-review-1.md.
pages.push('settings-drive');
dark.push('settings-drive');
variants.push(
  ['progress', 'v=none', 'progress-claim-none', [1440, 390], , ['light', 'dark']],
  ['progress', 'v=up', 'progress-claim-up', [1440, 390]],
  ['progress', 'v=down', 'progress-claim-down', [1440, 390]],
  ['progress', 'v=nocomp', 'progress-claim-nocomp', [1440, 390], , ['light', 'dark']],
  ['home-returning', 'v=none', 'home-claim-none', [1440, 390], , ['light', 'dark']],
  ['home-returning', 'v=up', 'home-claim-up', [1440, 390]],
  ['home-returning', 'v=nocomp', 'home-claim-nocomp', [1440, 390]],
  ['session', 'v=none', 'session-claim-none', [1440, 390], , ['light', 'dark']],
  ['session', 'v=up', 'session-claim-up', [1440, 390]],
  ['session', 'v=down', 'session-claim-down', [1440, 390]],
  ['session', 'v=nocomp', 'session-claim-nocomp', [1440, 390], , ['light', 'dark']],
  ['session', 'v=none&q=noise', 'session-vq-noise', [1440, 390], , ['light', 'dark']],
  ['session', 'v=none&q=shift', 'session-vq-shift', [1440, 390]],
  ['session', 'v=none&q=nobase', 'session-vq-nobase', [1440, 390]],
  ['session', 'v=none&q=gaps', 'session-vq-gaps', [1440, 390]],
  ['session', 'v=none&q=device', 'session-vq-device', [1440, 390]],
  ['progress', 'v=none&q=noise', 'progress-vq-noise', [1440, 390], , ['light', 'dark']],
  ['progress', 'v=none&q=shift', 'progress-vq-shift', [1440, 390]],
  ['progress', 'v=none&q=nobase', 'progress-vq-nobase', [1440, 390]],
  ['progress', 'v=none&q=device', 'progress-vq-device', [1440, 390]],
  ['settings-drive', 's=list', 'settings-drive-list', [1440, 390], , ['light', 'dark']],
  ['settings-drive', 's=list-empty', 'settings-drive-list-empty', [1440, 390]],
  ['settings-drive', 's=list-loading', 'settings-drive-list-loading', [1440, 390]],
  ['settings-drive', 's=list-error', 'settings-drive-list-error', [1440, 390]],
  ['settings-drive', 's=list-confirm', 'settings-drive-list-confirm', [1440, 390], , ['light', 'dark']],
  ['settings-drive', 's=conflict', 'settings-drive-conflict', [1440, 390]],
  ['settings-drive', 's=pending', 'settings-drive-pending', [1440, 390]],
  ['settings-drive', 's=signout', 'settings-drive-signout', [1440, 390], , ['light', 'dark']],
  ['settings-drive', 's=signout-offline', 'settings-drive-signout-offline', [1440, 390]],
  ['settings-drive', 's=signout-clean', 'settings-drive-signout-clean', [1440, 390]],
  ['settings-drive', 's=signedout', 'settings-drive-signedout', [1440, 390]],
);
// Passages round (2026-12-18). Review index: docs/design/passages-review-1.md.
pages.push('passage-pick', 'passage-result', 'passage-progress');
dark.push('passage-pick', 'passage-result', 'passage-progress');
variants.push(
  ['passage-pick', 'p=wind', 'passage-pick-wind', [1440, 390], , ['light', 'dark']],
  ['passage-result', 's=same', 'passage-result-same', [1440, 390]],
  ['passage-progress', 'f=wind', 'passage-progress-wind', [1440, 390], , ['light', 'dark']],
);
const onlyAt = process.argv.indexOf('--only'); // --only first-use,result-save : render just those output names (prefix match)
const onlyList = onlyAt > 0 ? process.argv[onlyAt + 1].split(',') : null;
const axeAt = process.argv.indexOf('--axe');
(async () => {
  const b = await chromium.launch();
  const jobs = [];
  for (const n of pages) for (const w of [1440, 390]) jobs.push([n, w, '']);
  for (const n of dark) for (const w of [1440, 390]) jobs.push([n, w, 'dark']);
  jobs.push(['components', 1440, '']);
  for (const [n, q, name, ws, vp, themes] of variants) for (const w of ws) for (const t of themes || ['light']) jobs.push([n, w, t === 'dark' ? 'dark' : '', q, name, vp]);
  for (const [n, w, theme, q, name, vp] of jobs) {
    const only = vp; // 'viewport' = no full-page capture
    if (onlyList && !onlyList.some((o) => (name || n).startsWith(o))) continue;
    const h = w === 1440 ? 900 : 844;
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    p.on('pageerror', (e) => console.error('page error in', n, e.message));
    await p.goto('file://' + path.join(here, n + '.html') + (theme || q ? '?' + [theme && 'theme=' + theme, q].filter(Boolean).join('&') : ''));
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
