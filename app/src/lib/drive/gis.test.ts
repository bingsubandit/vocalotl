import { afterEach, describe, expect, it, vi } from 'vitest';
import { loadGis, resetGis } from './gis';
import { uninstallGis } from './testsupport';

afterEach(() => {
  uninstallGis();
  resetGis();
  vi.restoreAllMocks();
  vi.resetModules();
  vi.unstubAllEnvs();
  document.head.querySelectorAll('script').forEach((s) => s.remove());
});

describe('the Google script', () => {
  it('is not on the page until loadGis is called, then comes from accounts.google.com/gsi/client only', async () => {
    expect(document.querySelector('script[src*="google"]')).toBeNull();
    const p = loadGis();
    const s = document.querySelector('script[src*="google"]') as HTMLScriptElement;
    expect(s.src).toBe('https://accounts.google.com/gsi/client');
    (globalThis as never as { google: unknown }).google = { accounts: { oauth2: {} } };
    s.onload?.(new Event('load'));
    await p;
    // already there: no second script
    await loadGis();
    expect(document.querySelectorAll('script[src*="google"]').length).toBe(1);
  });

  it('says it could not reach Google when the script fails, and can be tried again', async () => {
    const p = loadGis();
    (document.querySelector('script[src*="google"]') as HTMLScriptElement).onerror?.(new Event('error'));
    await expect(p).rejects.toMatchObject({ kind: 'script', message: 'Could not reach Google. Check your connection.' });
    const again = loadGis();
    expect(document.querySelectorAll('script[src*="google"]').length).toBe(1);
    (globalThis as never as { google: unknown }).google = { accounts: { oauth2: {} } };
    (document.querySelector('script[src*="google"]') as HTMLScriptElement).onload?.(new Event('load'));
    await again;
  });
});

describe('the feature flag', () => {
  it('offers only This browser, and no Google code path, while the flag is off', async () => {
    vi.stubEnv('VITE_CLOUD_STORAGE', '');
    const { registeredDestinations } = await import('../destination');
    expect(registeredDestinations().map((d) => d.id)).toEqual(['browser']);
    expect(document.querySelector('script[src*="google"]')).toBeNull();
  });
  it('offers Google Drive as the cloud row when the flag is on', async () => {
    vi.stubEnv('VITE_CLOUD_STORAGE', '1');
    const { registeredDestinations } = await import('../destination');
    expect(registeredDestinations().map((d) => d.id)).toEqual(['browser', 'drive']);
    expect(document.querySelector('script[src*="google"]')).toBeNull(); // still nothing loaded
  });
});
