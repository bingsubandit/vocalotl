// A counter the session list watches: bump it after import or any other change made outside the list.
export const sessionsRev = $state({ n: 0 });
export const bumpSessions = () => {
  sessionsRev.n++;
};

/// The session saved by the recording flow that just ended: its page is the result screen ("Your voice today", the
/// "Saved to Progress" badge) until the user leaves it. `note` says what could not be stored, if anything.
export const justSaved = $state<{ id: string | null; note: string }>({
  id: null,
  note: '',
});
