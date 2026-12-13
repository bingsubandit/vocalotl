// Reactive media query for the shell: below 640 px the navigation is a top bar plus a bottom tab bar (the medium rail and
// the expanded sidebar share one markup, CSS decides between them).
export const COMPACT_QUERY = '(max-width: 639px)';

export const media = $state({
  compact:
    typeof matchMedia === 'undefined'
      ? false
      : matchMedia(COMPACT_QUERY).matches,
});

/// Start listening; returns the stop function.
export function startMedia(): () => void {
  const q = matchMedia(COMPACT_QUERY);
  const on = () => (media.compact = q.matches);
  on();
  q.addEventListener('change', on);
  return () => q.removeEventListener('change', on);
}
