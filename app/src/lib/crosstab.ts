// Other tabs of the app. A session saved or deleted in one tab is announced on a BroadcastChannel (IndexedDB has no
// change event); a setting kept in the browser's key-value storage reaches the others through the browser's own `storage` event. The tab
// that changed something never hears itself, so nothing here can loop.
const NAME = 'vocalotl-changes';
let channel: BroadcastChannel | null | undefined;
const ch = () => {
  if (channel === undefined) {
    try {
      channel =
        typeof BroadcastChannel === 'undefined'
          ? null
          : new BroadcastChannel(NAME);
    } catch {
      channel = null;
    }
  }
  return channel;
};

/// Tell the other tabs that the saved sessions or recordings changed.
export function announceSessionsChanged() {
  try {
    ch()?.postMessage('sessions');
  } catch {
    /* a closed channel: the other tabs catch up when they navigate */
  }
}

/// Call `onSessions` when another tab changed the sessions, `onKey` when another tab wrote a stored setting (null: it
/// cleared them all). Returns the function that stops listening.
export function listenToOtherTabs(
  onSessions: () => void,
  onKey: (key: string | null) => void,
): () => void {
  const c = ch();
  const msg = () => onSessions();
  c?.addEventListener('message', msg);
  const st = (e: StorageEvent) => onKey(e.key);
  window.addEventListener('storage', st);
  return () => {
    c?.removeEventListener('message', msg);
    window.removeEventListener('storage', st);
  };
}
