// Build-time feature flags. A flag is off in every build until its feature ships.
export const FEATURES = {
  /// The "Cloud storage" group (Google Drive row) on the storage decisions. Off: the build offers "This browser" only.
  /// Turn on with `VITE_CLOUD_STORAGE=1`; the row is drawn per the approved mockup but cannot sign in yet.
  cloudStorage: import.meta.env.VITE_CLOUD_STORAGE === '1',
};
