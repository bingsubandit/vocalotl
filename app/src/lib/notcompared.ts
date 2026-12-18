import type { NotComparable } from './change';
/// The reason of a "Not compared" state, in two words.
export const reasonText = (why: NotComparable | null) =>
  why === 'text' ? 'Different text' : 'Different mic';
