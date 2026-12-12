// Version of the measurement method the app runs. Every stored session records it (`Session.methodVersion`, absent
// means 1). When a new method ships (M3b), raise this number: sessions with a lower version are recomputed from their
// stored recording on request (`recompute.ts`); sessions without a recording keep their old numbers and the charts
// mark the break. 1 = m0avg (vowel-formant ratio averaged), the method the app has run so far.
export const METHOD_VERSION = 1;

/// Method version of a stored session (sessions saved before versioning ran method 1).
export const methodOf = (s: { methodVersion?: number }) => s.methodVersion ?? 1;
