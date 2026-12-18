import { describe, expect, it } from 'vitest';
import { roundRows } from './rounding';

describe('roundRows', () => {
  it('rounds to whole Hz and two decimals when every row differs', () => {
    expect(
      roundRows([
        { f0: 204.3, scale: 1.039 },
        { f0: 188.4, scale: 0.981 },
      ]),
    ).toEqual([
      { f0: '204', scale: '104 %' },
      { f0: '188', scale: '98 %' },
    ]);
  });
  it('adds a digit only to rows that would read the same', () => {
    expect(
      roundRows([
        { f0: 204.3, scale: 1.039 },
        { f0: 204.4, scale: 1.036 },
        { f0: 190.2, scale: 0.97 },
      ]),
    ).toEqual([
      { f0: '204.3', scale: '103.9 %' },
      { f0: '204.4', scale: '103.6 %' },
      { f0: '190', scale: '97 %' },
    ]);
  });
});
