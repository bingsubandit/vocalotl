// The Settings page as built (2026-12-18, after the word-budget trim): every group, with the Google Drive build optional.
// settingsPage({cloud, signed, dest, rec, prog, sync, move, conflict}) returns the HTML of <div class="set">. Words at 390 px: 99 without Drive,
// 99 signed in, 106 with the move offer (budget 120, e2e/qafixes.spec.ts).
window.settingsPage = function ({ cloud = false, signed = false, dest = 'browser', rec = true, prog = true, sync = 'ok', move = false, conflict = false } = {}) {
  const sw = (on, id) => `<span class="switch ${on ? 'on' : ''}" role="switch" aria-checked="${on}" aria-labelledby="${id}" tabindex="0"></span>`;
  const row = (ic, t, d, btn, cls) => `<div class="srow ${cls || ''}"><span class="ic" data-i="${ic}"></span><div class="t"><b>${t}</b>${d ? `<span class="d">${d}</span>` : ''}</div>${btn || ''}</div>`;
  const S = { ok: ['cloud-check', 'Up to date', 'today at 21:41', 'secondary', 'Sync now'], pending: ['cloud-upload', '3 changes waiting', '11 Dec at 20:03', 'primary', 'Sync now'], failed: ['cloud-off', 'Last sync failed', 'Your Google storage is full. Last synced 11 Dec at 20:03.', 'primary', 'Retry'], reconnect: ['unplug', 'Sign in again to continue', 'Google signed you out. Sync is paused.', 'primary', 'Sign in'], offline: ['wifi-off', 'You are offline', 'Uploads continue when you are online.', 'secondary', 'Sync now'] }[sync];
  const drive = !cloud || !signed ? (cloud && sync === 'signedout' ? `<section class="card group" aria-labelledby="g5"><h2 id="g5">Google Drive</h2>${row('unplug', 'Signed out', '3 sessions waiting on this device', '<button class="btn btn-primary" data-i="cloud" data-s="16" aria-label="Sign in with Google">Sign in</button>')}</section>` : '') : `<section class="card group" aria-labelledby="g5" data-testid="drive-group"><h2 id="g5">Google Drive</h2>
 ${row('cloud', '', '', '<button class="btn btn-secondary" data-i="log-out" data-s="16">Sign out</button>')}
 ${conflict ? `<div class="srow"><span class="ic" data-i="git-fork"></span><div class="t"><b>2 changed on two devices</b><span class="d">Drive copy kept: Session 2 Dec, Session 12 Dec</span></div><button class="btn btn-ghost">Got it</button></div>` : ''}
 ${row(S[0], S[1], S[2], `<button class="btn btn-${S[3]}" data-i="${S[4] === 'Sign in' ? 'cloud' : 'refresh-cw'}" data-s="16">${S[4]}</button>`)}
 ${move ? row('hard-drive-download', 'Move 3 recordings \u00B7 7 sessions', '', '<div class="btns"><button class="btn btn-primary">Move</button><button class="btn btn-secondary">Keep here</button></div>') : ''}
 ${row('folder-lock', 'Saved copies', '', '<button class="btn btn-secondary">View</button>')}
</section>`;
  return `<div class="pagehead"><h1>Settings</h1></div>
<section class="card group" aria-labelledby="g1"><h2 id="g1">Appearance</h2>
 <div class="srow"><span class="ic" data-i="sun-moon"></span><div class="t"><b>Theme</b><span class="d">Same as your device</span></div>
  <div class="seg" role="group" aria-label="Theme"><button aria-pressed="true" data-i="monitor" data-s="16">System</button><button aria-pressed="false" data-i="sun" data-s="16">Light</button><button aria-pressed="false" data-i="moon" data-s="16">Dark</button></div></div></section>
<h2 class="sr">Your data</h2>
${decisions({ rec, prog, dest, signed, compact: true, cloud })}
${drive}
<section class="card group" id="del" aria-labelledby="g6"><h2 id="g6">Delete</h2>
 ${row('hard-drive', 'Recordings on this device', '3 recordings, 3.9 MB', '<button class="btn btn-danger-o">Delete</button>')}
 ${cloud ? row('cloud', 'Drive recordings', '', `<button class="btn btn-danger-o" ${signed ? '' : 'disabled'}>Delete</button>`, signed ? '' : 'dis') : ''}
 ${row('trash-2', 'Everything', '', '<button class="btn btn-danger">Delete everything</button>', 'danger-row')}
</section>
<section class="card group" aria-labelledby="g7"><h2 id="g7">Export and import</h2>
 <div class="srow"><span class="ic" data-i="download"></span><div class="t"><b>Export</b></div>
  <label class="row sm" style="gap:var(--sp-2)">${sw(false, 'wr')}<span id="wr">Include recordings</span></label><button class="btn btn-secondary" data-i="download" data-s="16">Export</button></div>
 ${row('file-up', 'Import', '', '<button class="btn btn-secondary" data-i="upload" data-s="16">Import</button>')}
</section>
<section class="card group" aria-labelledby="g8"><h2 id="g8">Perception estimate</h2>
 <div class="srow"><span class="ic" data-i="ear"></span><div class="t"><b id="psw">Show how a recording may sound</b><span class="d">Not chosen yet</span></div>${sw(false, 'psw')}</div>
 ${row('flask-conical', 'Cues and evidence', '', '<a class="btn btn-secondary" href="#">Read</a>')}
</section>
<section class="card group" aria-labelledby="g3"><h2 id="g3">Measurement</h2>
 ${row('gauge', 'Measurement method 2', '', '')}
</section>
<section class="card group" aria-labelledby="g4"><h2 id="g4">About</h2>
 ${row('info', 'Early version 0.1.0', 'Pitch, resonance, practice, listener estimate.', '')}
 <div class="srow"><span class="ic" data-i="users"></span><div class="t"><details><summary><b style="display:inline">Credits</b> <span data-i="chevron-down" data-s="18" style="vertical-align:middle"></span></summary></details></div><span class="row sm" style="gap:var(--sp-4)"><a href="#" class="row sm">Source<span data-i="arrow-up-right" data-s="14"></span></a><a href="#">Privacy</a></span></div>
</section>`;
};
