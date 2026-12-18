// Shared bits of the storage and sync mockups: sync status states and a few helpers.
window.SYNC = {
  ok: { b: 'ok', i: 'cloud-check', t: 'Up to date', d: 'today at 21:41', a: [['secondary', 'refresh-cw', 'Sync now']] },
  pending: { b: 'accent', i: 'cloud-upload', t: '3 changes waiting', d: '11 Dec at 20:03', a: [['primary', 'refresh-cw', 'Sync now']] },
  failed: { b: 'danger', i: 'cloud-off', t: 'Last sync failed', d: 'Your cloud storage is full. Last sync: 11 Dec at 20:03.', a: [['primary', 'refresh-cw', 'Retry'], ['secondary', 'info', 'Details']] },
  reconnect: { b: 'warn', i: 'unplug', t: 'Sign in again to continue', d: 'Google signed you out. Sync is paused.', a: [['primary', 'cloud', 'Sign in']] },
  offline: { b: '', i: 'wifi-off', t: 'You are offline', d: 'Uploads continue when you are online.', a: [['secondary', 'refresh-cw', 'Sync now']] },
};
window.syncStatus = function (k) {
  const s = SYNC[k];
  return `<span class="badge ${s.b}" data-i="${s.i}" data-s="12">${s.t}</span>`;
};
window.syncButtons = function (k) {
  return SYNC[k].a.map(([c, i, l]) => `<button class="btn btn-${c}" data-i="${i}" data-s="18">${l}</button>`).join('');
};

// The three decisions, shared by the first-use screen and Settings, Your data. Same order and wording in both.
// 1 Keep recordings (switch)  2 Keep progress (switch)  3 Where to store (one place for both).
// A cloud destination is one more row under "Cloud storage"; only its own row names the provider.
window.decisions = function ({ rec, prog, dest, signed, wrap, compact, cloud = true }) {
  const none = !rec && !prog;
  const sw = (on, id, dis) => `<span class="switch ${on ? 'on' : ''}" role="switch" aria-checked="${on}" aria-labelledby="${id}" ${dis ? 'aria-disabled="true"' : 'tabindex="0"'}></span>`;
  const radio = (id, ic, t, d, extra) => `<div class="cbox ${dest === id ? 'sel' : ''}"><div class="choice" role="radio" aria-checked="${dest === id}" ${none ? 'aria-disabled="true"' : 'tabindex="0"'}><span class="rd"></span><div><b><span data-i="${ic}" data-s="18"></span>${t}</b>${compact ? '' : `<span class="d">${d}</span>`}</div></div>${extra ? `<div class="extra">${extra}</div>` : ''}</div>`;
  // compact (Settings, as built): no explanations, no "Cloud storage" label, no sign-in note; "Sign in" is the button; no badge once signed in (the Drive card says it)
  const drive = !signed
    ? `<button class="btn ${dest === 'drive' && !none ? 'btn-primary' : 'btn-secondary'}" ${none ? 'disabled' : ''} aria-label="Sign in with Google">${compact ? 'Sign in' : 'Sign in with Google'}</button>${dest === 'drive' && !compact ? '<span class="d" style="margin-top:var(--sp-1)">Recordings stay on this device until you sign in.</span>' : ''}`
    : compact ? '' : `<span class="badge ok" data-i="circle-check" data-s="12" style="margin-top:var(--sp-2)">Signed in · name@example.com</span>`;
  const c = wrap || 'section';
  return `<${c} class="card dec" aria-labelledby="d1"><div class="decrow"><div class="t"><h2 id="d1">Keep recordings</h2>${compact ? '' : '<p id="d1d">Save your recordings to play them later.</p>'}</div>${sw(rec, 'd1')}</div></${c}>
<${c} class="card dec" aria-labelledby="d2"><div class="decrow"><div class="t"><h2 id="d2">Keep progress</h2>${compact ? '' : '<p>Save your results to track changes over time.</p>'}</div>${sw(prog, 'd2')}</div></${c}>
<${c} class="card dec ${none ? 'off' : ''}" aria-labelledby="d3"><h2 id="d3">Where to store</h2>
 ${none ? '<p>Turn on Keep recordings or Keep progress first.</p>' : ''}
 <fieldset class="choices" role="radiogroup" aria-labelledby="d3" style="margin:0">
  ${radio('browser', 'hard-drive', 'This browser', 'Anyone who uses this browser can play them.')}
  ${cloud ? `${compact ? '' : '<div class="grouplabel">Cloud storage</div>'}
  ${radio('drive', 'cloud', 'Google Drive', 'Anyone with access to your Google account can play these recordings.', drive)}` : ''}
 </fieldset></${c}>`;
};
