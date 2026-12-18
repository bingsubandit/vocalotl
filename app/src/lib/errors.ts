export function explainError(e: unknown): string {
  const m = e instanceof Error ? e.message : String(e);
  // Browsers word the same failure differently (Safari: "The request is not allowed by the user agent..."), so the
  // error name is checked too: a DOMException from getUserMedia has a stable name.
  const name = e instanceof Error ? e.name : '';
  switch (m) {
    case 'too-short':
      return 'The recording is too short. Read the whole passage. You can read more slowly.';
    case 'no-alignment':
      return 'The recording does not match the passage. Read the text on screen and make sure it is loud enough to hear.';
    case 'no-vowels':
      return 'There was not enough speech to measure. Read the whole passage at a normal volume.';
    case 'worker-failed':
      return 'The analysis could not start. Check your connection and reload the page.';
    case 'unsupported':
      return 'This browser cannot record. Try another browser, or use a file.';
    default:
      if (/NotAllowed|Permission|SecurityError/i.test(`${name} ${m}`))
        return 'The microphone is blocked. Allow it for this page in your browser settings, or use a file.';
      if (/NotFound|Overconstrained/i.test(name) || /NotFound/i.test(m))
        return 'No microphone found. Connect one, or use a file.';
      if (/NotReadable|TrackStart/i.test(name))
        return 'The microphone is in use by another app. Close it and try again.';
      if (/EncodingError/i.test(name) || /decode audio/i.test(m))
        return 'This file cannot be read as audio. Try a WAV, MP3 or M4A file.';
      return `Something went wrong. Try again. (${m})`;
  }
}
