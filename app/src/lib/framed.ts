// A meta Content-Security-Policy cannot set frame-ancestors, so a page could frame Vocalotl. Inside a frame, sign-in and
// the deletes that reach a cloud account are off (docs/design/drive-security-review.md section 3.1).
export const isFramed = (): boolean => {
  try {
    return window.top !== window.self;
  } catch {
    return true; // a cross-origin parent: the access is denied
  }
};
