// The storage settings as reactive state, persisted by `storageSettings.ts`. Read once at start; every
// change is written.
import {
  loadSettings,
  saveSettings,
  type StorageSettings,
} from './storageSettings';

export const storageSettings = $state<StorageSettings>(loadSettings());

/// Change some settings and persist them.
export function updateSettings(patch: Partial<StorageSettings>) {
  Object.assign(storageSettings, patch);
  saveSettings($state.snapshot(storageSettings));
}

/// Test hook: read the settings again from the browser.
export function reloadSettings() {
  Object.assign(storageSettings, loadSettings());
}
