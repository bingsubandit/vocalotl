// Google Drive sync configuration. The OAuth client id is public (it is sent to Google in every sign-in); there is no
// client secret anywhere in this app. Self-hosters register their own client and set `VITE_GOOGLE_CLIENT_ID`
// (docs/self-hosting.md, "Google Drive sync").
export const OFFICIAL_CLIENT_ID =
  '649540462469-jja9onkioqa2cqa9qk4omqvpetltdve5.apps.googleusercontent.com';

export const GOOGLE_CLIENT_ID: string =
  (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined)?.trim() ||
  OFFICIAL_CLIENT_ID;

/// The only scope: this app's own hidden folder in the person's Drive. No profile, no email, no other files.
export const DRIVE_SCOPE = 'https://www.googleapis.com/auth/drive.appdata';
export const GIS_URL = 'https://accounts.google.com/gsi/client';
export const API_URL = 'https://www.googleapis.com/drive/v3';
export const UPLOAD_URL = 'https://www.googleapis.com/upload/drive/v3';
