export function explainError(e: unknown): string {
  const m = e instanceof Error ? e.message : String(e);
  switch (m) {
    case 'too-short':
      return 'The recording is too short for the whole passage. Read all of it, a bit slower is fine.';
    case 'no-alignment':
      return 'We could not find the passage in this recording. Check that the right text was read and that the sound is audible.';
    case 'no-vowels':
      return 'We could not find enough vowel sounds to measure. Check the volume and that the passage was read.';
    case 'unsupported':
      return 'This browser cannot record from a microphone. Try another browser, or upload a recording file.';
    default:
      if (/NotAllowed|Permission/i.test(m))
        return 'Microphone access was blocked. Allow the microphone for this page in your browser settings, or upload a recording file.';
      if (/NotFound/i.test(m))
        return 'No microphone was found. Connect one, or upload a recording file.';
      return `Something went wrong: ${m}`;
  }
}
