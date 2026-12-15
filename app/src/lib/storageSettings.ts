// The storage settings (design: docs/design/storage-architecture.md, "Rules"): three separate decisions, kept in this
// browser. The rules for what a finished take stores are pure functions here, so they are tested without a browser.

/// localStorage key of the settings (listed in `reset.ts`: "Delete everything" removes it).
export const STORAGE_SETTINGS_KEY = 'vocalotl-storage';

export interface StorageSettings {
  /// Keep the recording of each take (off by default: a recording is a voice, so keeping it is a choice).
  keepRecordings: boolean;
  /// Keep the results of each take, to track change over time (on by default).
  keepProgress: boolean;
  /// The one place both kinds of data go (`StorageDestination.id`); 'browser' is this browser.
  destinationId: string;
  /// The person has seen "Before you record" (new user) or the upgrade notice (data from before this setting).
  introduced: boolean;
}

export const DEFAULT_SETTINGS: StorageSettings = {
  keepRecordings: false,
  keepProgress: true,
  destinationId: 'browser',
  introduced: false,
};

/// Parse the stored text; anything missing or of the wrong type falls back to its default.
export function parseSettings(text: string | null): StorageSettings {
  if (!text) return { ...DEFAULT_SETTINGS };
  try {
    const o: unknown = JSON.parse(text);
    if (typeof o !== 'object' || o === null) return { ...DEFAULT_SETTINGS };
    const r = o as Record<string, unknown>;
    const bool = (k: keyof StorageSettings) =>
      typeof r[k] === 'boolean'
        ? (r[k] as boolean)
        : (DEFAULT_SETTINGS[k] as boolean);
    return {
      keepRecordings: bool('keepRecordings'),
      keepProgress: bool('keepProgress'),
      destinationId:
        typeof r.destinationId === 'string' && r.destinationId
          ? r.destinationId
          : DEFAULT_SETTINGS.destinationId,
      introduced: bool('introduced'),
    };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

/// What a finished take stores. The recording only if `keepRecordings`; the result (the session) only if `keepProgress`.
/// Whatever is not stored lives in memory until the page closes.
export interface SavePlan {
  recording: boolean;
  progress: boolean;
}
export function savePlan(
  s: Pick<StorageSettings, 'keepRecordings' | 'keepProgress'>,
): SavePlan {
  return { recording: s.keepRecordings, progress: s.keepProgress };
}

/// With both switches off nothing is stored, so there is nothing to place: the "Where to store" card is dimmed.
export function placeDisabled(
  s: Pick<StorageSettings, 'keepRecordings' | 'keepProgress'>,
): boolean {
  return !s.keepRecordings && !s.keepProgress;
}

/// Read the settings from localStorage (defaults when absent, damaged or blocked).
export function loadSettings(): StorageSettings {
  try {
    return parseSettings(localStorage.getItem(STORAGE_SETTINGS_KEY));
  } catch {
    return parseSettings(null);
  }
}

/// Write the settings; a blocked localStorage (private mode) means the choice lasts until the page closes.
export function saveSettings(s: StorageSettings) {
  try {
    localStorage.setItem(STORAGE_SETTINGS_KEY, JSON.stringify(s));
  } catch {
    /* not stored */
  }
}
