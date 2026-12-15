// Shared bits of the storage and sync mockups: sync status states and a few helpers.
window.SYNC = {
  ok: { b: 'ok', i: 'cloud-check', t: 'Up to date', d: 'Last synced today at 21:41. Nothing is waiting.', a: [['secondary', 'refresh-cw', 'Sync now']] },
  pending: { b: 'accent', i: 'cloud-upload', t: '3 changes waiting', d: 'Results from your latest sessions. Last synced 11 Dec at 20:03.', a: [['primary', 'refresh-cw', 'Sync now']] },
  failed: { b: 'danger', i: 'cloud-off', t: 'Last sync failed', d: 'Your cloud storage is full. Nothing was lost. Your results and recordings on this device are unchanged. Last sync: 11 Dec at 20:03.', a: [['primary', 'refresh-cw', 'Try again'], ['secondary', 'info', 'Details']] },
  reconnect: { b: 'warn', i: 'unplug', t: 'Sign in again to continue', d: 'Google signed you out, which can happen after a few days. Sync is paused. Everything else works as usual.', a: [['primary', 'cloud', 'Sign in with Google']] },
  offline: { b: '', i: 'wifi-off', t: 'You are offline', d: 'Sync is paused. Recordings waiting to upload stay on this device and upload when you are online again.', a: [['secondary', 'refresh-cw', 'Sync now']] },
};
window.syncStatus = function (k) {
  const s = SYNC[k];
  return `<span class="badge ${s.b}" data-i="${s.i}" data-s="12">${s.t}</span>`;
};
window.syncButtons = function (k) {
  return SYNC[k].a.map(([c, i, l]) => `<button class="btn btn-${c}" data-i="${i}" data-s="18">${l}</button>`).join('');
};
