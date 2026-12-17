// Build-time feature flags. A flag is off in every build until its feature ships.
export const FEATURES = {
  /// The "Cloud storage" group (Google Drive row) on the storage decisions, and Drive sync (src/lib/drive). On in a
  /// production build (turn off with `VITE_CLOUD_STORAGE=0`); off in the dev server and in unit tests unless
  /// `VITE_CLOUD_STORAGE=1`. Off: the build offers "This browser" only and the Google sign-in script can never load.
  /// vite.config.ts widens the Content-Security-Policy to the Google hosts under the same rule.
  cloudStorage: import.meta.env.PROD
    ? import.meta.env.VITE_CLOUD_STORAGE !== '0'
    : import.meta.env.VITE_CLOUD_STORAGE === '1',
};
