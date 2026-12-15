export function explainError(e: unknown): string {
  const m = e instanceof Error ? e.message : String(e);
  switch (m) {
    case 'too-short':
      return 'The recording is too short. Read the whole passage. You can read more slowly.';
    case 'no-alignment':
      return 'The recording does not match the passage. Read the text on screen and make sure it is loud enough to hear.';
    case 'no-vowels':
      return 'There was not enough speech to measure. Read the whole passage at a normal volume.';
    case 'unsupported':
      return 'This browser cannot record. Try another browser, or use a file.';
    default:
      if (/NotAllowed|Permission/i.test(m))
        return 'The microphone is blocked. Allow it for this page in your browser settings, or use a file.';
      if (/NotFound/i.test(m))
        return 'No microphone found. Connect one, or use a file.';
      return `Something went wrong. Try again. (${m})`;
  }
}
