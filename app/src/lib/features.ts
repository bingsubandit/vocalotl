// Build-time feature flags. A flag is off in every build until its feature ships.
export const FEATURES = {
  /// The "Cloud storage" group (Google Drive row) on the storage decisions, and Drive sync (src/lib/drive). OFF in
  /// every build unless `VITE_CLOUD_STORAGE=1` (owner decision: stays off on the public site until sign-in, sync and
  /// audio playback have been tested against real Google; see docs/self-hosting.md and the drive-preview workflow).
  /// Off: the build offers "This browser" only and the Google sign-in script can never load.
  /// vite.config.ts widens the Content-Security-Policy to the Google hosts under the same rule.
  cloudStorage: import.meta.env.VITE_CLOUD_STORAGE === '1',
};
