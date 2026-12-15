// A counter the session list watches: bump it after import or any other change made outside the list.
export const sessionsRev = $state({ n: 0 });
export const bumpSessions = () => {
  sessionsRev.n++;
};

/// What is stored of the take on screen, for the status line on the result page: the results, the recording and the
/// results, the recording alone, or nothing.
export type TakeStatus = 'results' | 'both' | 'recording' | 'none';

/// The session saved by the recording flow that just ended: its page is the result screen ("Your voice today", the
/// "Saved to Progress" badge) until the user leaves it. `note` says what could not be stored, if anything.
export const justSaved = $state<{
  id: string | null;
  note: string;
  status: TakeStatus;
}>({
  id: null,
  note: '',
  status: 'none',
});
