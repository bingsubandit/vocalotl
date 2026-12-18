// Resonance as people see it: a percentage of the reference voice (the stored scale value x 100, rounded). 100 % is the
// reference; a higher number is a shorter vocal tract. The stored data stays the scale value (a ratio near 1).
export const resPct = (scale: number): number => Math.round(scale * 100);
export const fmtRes = (scale: number): string => `${resPct(scale)} %`;
/// "95–128 %" for a range of scale values.
export const fmtResRange = (lo: number, hi: number): string => `${resPct(lo)}–${resPct(hi)} %`;
