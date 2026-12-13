import { describe, expect, it } from 'vitest';
import {
  checkPhase,
  clock,
  expectedReadingS,
  meterPos,
  phaseFrac,
  phaseLeft,
  zoneOf,
} from './level';

describe('level meter', () => {
  it('maps dBFS on a 60 dB range', () => {
    expect(meterPos(0)).toBe(0);
    expect(meterPos(10 ** -1.5)).toBeCloseTo(0.5, 6); // -30 dBFS
    expect(meterPos(1)).toBe(1);
    expect(meterPos(10)).toBe(1);
    expect(meterPos(1e-4)).toBe(0);
  });
  it('has quiet, good and loud zones', () => {
    expect(zoneOf(0.2)).toBe('quiet');
    expect(zoneOf(0.52)).toBe('good');
    expect(zoneOf(0.85)).toBe('good');
    expect(zoneOf(0.9)).toBe('loud');
  });
});

describe('sound check timing', () => {
  it('walks quiet, vowel, quiet over 9 s', () => {
    expect(checkPhase(0)).toBe(0);
    expect(checkPhase(2.5)).toBe(1);
    expect(checkPhase(6.5)).toBe(2);
    expect(phaseLeft(0)).toBe(3);
    expect(phaseLeft(6.4)).toBe(1);
    expect(phaseFrac(4.5)).toBeCloseTo(0.5, 6);
  });
});

describe('reading timing', () => {
  it('estimates from the word count', () => {
    expect(expectedReadingS('word '.repeat(150))).toBeCloseTo(60, 6);
    expect(clock(61.9)).toBe('1:01');
    expect(clock(-1)).toBe('0:00');
  });
});
