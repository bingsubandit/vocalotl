import { describe, expect, it } from 'vitest';
import {
  DEFAULT_SETTINGS,
  parseSettings,
  placeDisabled,
  savePlan,
} from './storageSettings';

describe('storage settings', () => {
  it('default to: no recordings kept, progress kept, this browser, not yet introduced', () => {
    expect(DEFAULT_SETTINGS).toEqual({
      keepRecordings: false,
      keepProgress: true,
      destinationId: 'browser',
      introduced: false,
    });
    expect(parseSettings(null)).toEqual(DEFAULT_SETTINGS);
  });

  it('parse what was stored, and fall back per field on wrong types', () => {
    expect(
      parseSettings(
        '{"keepRecordings":true,"keepProgress":false,"destinationId":"drive","introduced":true}',
      ),
    ).toEqual({
      keepRecordings: true,
      keepProgress: false,
      destinationId: 'drive',
      introduced: true,
    });
    expect(parseSettings('{"keepRecordings":"yes","destinationId":3}')).toEqual(
      DEFAULT_SETTINGS,
    );
  });

  it('survive damaged text', () => {
    expect(parseSettings('{oops')).toEqual(DEFAULT_SETTINGS);
    expect(parseSettings('7')).toEqual(DEFAULT_SETTINGS);
    expect(parseSettings('null')).toEqual(DEFAULT_SETTINGS);
  });
});

describe('save rules', () => {
  it('store the recording only with keepRecordings, the result only with keepProgress', () => {
    for (const keepRecordings of [false, true])
      for (const keepProgress of [false, true])
        expect(savePlan({ keepRecordings, keepProgress })).toEqual({
          recording: keepRecordings,
          progress: keepProgress,
        });
  });

  it('dim the place only when both switches are off', () => {
    expect(placeDisabled({ keepRecordings: false, keepProgress: false })).toBe(
      true,
    );
    expect(placeDisabled({ keepRecordings: true, keepProgress: false })).toBe(
      false,
    );
    expect(placeDisabled({ keepRecordings: false, keepProgress: true })).toBe(
      false,
    );
  });
});
