// A counter the session list watches: bump it after import or any other change made outside the list.
export const sessionsRev = $state({ n: 0 });
export const bumpSessions = () => {
  sessionsRev.n++;
};
