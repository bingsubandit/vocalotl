import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// Privacy tests for the production build (docs/assets-inventory.md, "Network behaviour"). They run against the built
// site: vite preview locally and in pages.yml, or the deployed site with E2E_BASE_URL.
//   1. a fresh visit asks only for the site's own files, with no query strings and no bodies;
//   2. core use works with the network cut off and makes no request at all;
//   3. a reference clip is requested only after an explicit play, and the request carries nothing about the user.

const fixture = resolve(import.meta.dirname, "../tests/fixtures/fixture.wav");
const fixtureSeconds = (readFileSync(fixture).length - 44) / 32000;

interface Seen {
  url: URL;
  method: string;
  body: string | null;
  referer?: string;
  type: string;
}

/// Record every http(s) request of every page and worker in the context.
function watch(context: BrowserContext) {
  const seen: Seen[] = [];
  context.on("request", (r) => {
    if (!/^https?:/.test(r.url())) return; // blob: and data: URLs never leave the browser
    seen.push({
      url: new URL(r.url()),
      method: r.method(),
      body: r.postData(),
      referer: undefined,
      type: r.resourceType(),
    });
  });
  const sockets: string[] = [];
  context.on("page", (p) => p.on("websocket", (w) => sockets.push(w.url())));
  return { seen, sockets };
}

/// The paths a visit may ask for under the site's base path: the page, its bundle, its data files, reference clips.
const ALLOWED = (base: string) =>
  new RegExp(
    `^${base.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(index\\.html|recorder-worklet\\.js|assets/[\\w.-]+|data/[\\w.-]+|clips/(webm|m4a)/[\\w.-]+)?$`,
  );

const sessionCount = (page: Page) =>
  page.evaluate(
    () =>
      new Promise<number>((ok, fail) => {
        const open = indexedDB.open("vocalotl");
        open.onerror = () => fail(open.error);
        open.onsuccess = () => {
          const c = open.result
            .transaction("sessions")
            .objectStore("sessions")
            .count();
          c.onsuccess = () => {
            open.result.close();
            ok(c.result);
          };
        };
      }),
  );

test("fresh visit: only the site's own files, GET only, no query strings, no bodies, no third parties", async ({
  page,
  context,
  baseURL,
}) => {
  const { seen, sockets } = watch(context);
  const sink: string[] = [];
  await page.addInitScript(() => {
    const w = window as unknown as { __attempts: string[] };
    w.__attempts = [];
    const note = (what: string) => w.__attempts.push(what);
    const beacon = navigator.sendBeacon?.bind(navigator);
    navigator.sendBeacon = (...a: Parameters<typeof navigator.sendBeacon>) => {
      note(`beacon ${String(a[0])}`);
      return beacon ? beacon(...a) : false;
    };
    const WS = window.WebSocket;
    window.WebSocket = class extends WS {
      constructor(...a: ConstructorParameters<typeof WS>) {
        note(`websocket ${String(a[0])}`);
        super(...a);
      }
    };
  });
  await page.goto("./");
  await expect(page.getByTestId("start-mic")).toBeVisible();
  for (const hash of ["#/progress", "#/map", "#/practice", "#/settings", "#/"])
    await page.goto(`./${hash}`);
  await page.waitForLoadState("networkidle");
  // the idle preload (src/lib/preload.ts) has fetched what analysis and practice need, all from this origin
  await page.waitForFunction(
    () => (window as unknown as { __preload?: unknown }).__preload,
    null,
    { timeout: 30_000 },
  );
  const names = seen.map((r) => r.url.pathname.split("/").pop());
  for (const f of ["dsp.wasm", "align.wasm", "align.bin", "rainbow.graph", "wind.graph", "bakery.graph", "storm.graph", "rainbow.txt", "wind.txt", "bakery.txt", "storm.txt", "m3_model.json", "reference.json"])
    expect(names, `preloaded ${f}`).toContain(f);

  const base = new URL(baseURL!);
  expect(seen.length).toBeGreaterThan(3); // the page, its bundle, the data files
  for (const r of seen) {
    expect(r.url.origin, `host of ${r.url}`).toBe(base.origin);
    expect(r.url.pathname, `path of ${r.url}`).toMatch(ALLOWED(base.pathname));
    expect(r.url.search, `query of ${r.url}`).toBe("");
    expect(r.url.hash, `fragment of ${r.url}`).toBe("");
    expect(r.url.username + r.url.password).toBe("");
    expect(["GET", "HEAD"], `method of ${r.url}`).toContain(r.method);
    expect(r.body, `body of ${r.url}`).toBeNull();
  }
  // the worker and data files are among them, and no reference clip was asked for
  expect(
    seen.some((r) => /dsp\.wasm$/.test(r.url.pathname) || r.type === "script"),
  ).toBe(true);
  expect(seen.filter((r) => /\/clips\//.test(r.url.pathname))).toEqual([]);
  expect(sockets).toEqual([]);
  expect(
    await page.evaluate(
      () => (window as unknown as { __attempts: string[] }).__attempts,
    ),
  ).toEqual(sink);
});

test("the site's code contains no analytics, tracking or beacon calls", async ({
  request,
  baseURL,
}) => {
  const html = await (await request.get(baseURL!)).text();
  const srcs = [
    ...html.matchAll(/(?:src|href)="(\.\/assets\/[^"]+\.(?:js|css))"/g),
  ].map((m) => new URL(m[1], baseURL!).toString());
  expect(srcs.length).toBeGreaterThan(0);
  const code = (
    await Promise.all(srcs.map(async (u) => (await request.get(u)).text()))
  ).join("\n");
  for (const bad of [
    /sendBeacon/,
    /new\s+WebSocket/,
    /EventSource/,
    /google-analytics|googletagmanager|gtag\(/,
    /plausible\.io|umami\.is|matomo|posthog|mixpanel|segment\.(io|com)|api\.amplitude/i,
    /sentry\.io|bugsnag|datadoghq|hotjar|fullstory/i,
    /navigator\.serviceWorker/,
  ])
    expect(code, String(bad)).not.toMatch(bad);
  // the only absolute URLs in the bundle are links the user can click, never fetched
  expect(html).not.toMatch(/<script[^>]+src="https?:/);
});

test("core use works with the network cut off and makes no request: record, analyse, replay, reopen, export, reimport, delete", async ({
  page,
  context,
}) => {
  test.setTimeout(300_000);
  const { seen, sockets } = watch(context);
  await page.goto("./");
  // warm the assets: one analysis online loads the worker, measuring core, aligner, graph, thresholds and references
  await page.getByTestId("file-input").setInputFiles(fixture);
  await expect(page.getByTestId("pitch")).toBeVisible({ timeout: 90_000 });
  await page.goto("./#/");
  await expect(page.getByTestId("start-mic")).toBeVisible();
  expect(await sessionCount(page)).toBe(1);

  await context.setOffline(true);
  const mark = seen.length;

  // record with the fake microphone, analyse
  await page.getByTestId("start-mic").click();
  const t0 = Date.now();
  await expect(
    page.getByTestId('check-result'),
  ).toBeVisible({ timeout: 30_000 });
  await page.getByTestId("continue").click();
  await page.getByTestId("start-reading").click();
  await page.waitForTimeout(
    Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()),
  );
  await page.getByTestId("stop-reading").click();
  await expect(page.getByTestId("session-title")).toHaveText(
    "Your result today",
    { timeout: 90_000 },
  );
  await expect(page.getByTestId("storage-status")).toContainText(
    "Recording and results saved to this browser.",
  );
  expect(await sessionCount(page)).toBe(2);

  // replay the recording from memory
  const wave = page.getByTestId("waveform");
  await expect(wave).toBeVisible();
  const ring = wave.locator("button.ring");
  await ring.click();
  await expect(ring).toHaveAttribute("data-state", "playing");
  await ring.click();

  // reopen a saved session without reloading
  await page.getByRole("link", { name: "Progress" }).first().click();
  const rows = page.getByTestId("session-row");
  await expect(rows).toHaveCount(2);
  await rows.nth(1).getByTestId("open-session").click();
  await expect(page).toHaveURL(/#\/session\//);
  await expect(page.getByTestId("pitch")).toBeVisible();

  // export (with recordings), delete everything, reimport, delete everything again
  await page.getByRole("link", { name: "Settings" }).first().click();
  await page.getByRole("switch", { name: "Include recordings" }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByTestId("export").click(),
  ]);
  const file = resolve(
    import.meta.dirname,
    "../test-results/privacy-export.json",
  );
  await download.saveAs(file);
  await page.getByTestId("delete-everything").click();
  await page.getByTestId("confirm-wipe-type").fill("DELETE");
  await page.getByTestId("confirm-wipe-yes").click();
  await expect(page.getByTestId("storage-summary")).toContainText(
    "0 recordings",
  );
  await page.getByTestId("import-input").setInputFiles(file);
  await expect(
    page.getByRole("status").filter({ hasText: "Imported 2 new sessions" }),
  ).toBeVisible();
  await page.getByTestId("delete-everything").click();
  await page.getByTestId("confirm-wipe-type").fill("DELETE");
  await page.getByTestId("confirm-wipe-yes").click();
  await expect(page.getByTestId("storage-summary")).toContainText(
    "0 recordings",
  );
  expect(await sessionCount(page)).toBe(0);

  expect(
    seen.slice(mark).map((r) => `${r.method} ${r.url}`),
    "requests attempted while offline",
  ).toEqual([]);
  expect(sockets).toEqual([]);
});

test("reference clips: requested only after an explicit play, and the request carries nothing about the user", async ({
  page,
  context,
  baseURL,
}) => {
  const { seen } = watch(context);
  await page.goto("./");
  await page.getByTestId("file-input").setInputFiles(fixture);
  await expect(page.getByTestId("pitch")).toBeVisible({ timeout: 90_000 });
  const hash = new URL(page.url()).hash;
  const sessionId = decodeURIComponent(hash.replace("#/session/", ""));
  expect(sessionId.length).toBeGreaterThan(8);
  const pitch = (await page
    .getByTestId("pitch")
    .locator(".val")
    .textContent())!.trim();

  const near = page.getByRole("region", { name: "Voices near you" });
  await near.locator("summary").click(); // the list is a closed disclosure
  const buttons = near.getByRole("button", { name: /^Play voice/ });
  await expect(buttons).toHaveCount(5);
  await page.waitForTimeout(2000); // time for any prefetch to show itself
  expect(seen.filter((r) => /\/clips\//.test(r.url.pathname))).toEqual([]);

  const requests: Awaited<
    ReturnType<import("@playwright/test").Request["allHeaders"]>
  >[] = [];
  page.on("request", async (r) => {
    if (/\/clips\//.test(r.url())) requests.push(await r.allHeaders());
  });
  await near.getByRole("button").nth(0).click();
  await expect(near.getByRole("button").nth(0)).toHaveAttribute(
    "data-state",
    "playing",
    { timeout: 20_000 },
  );

  const clips = seen.filter((r) => /\/clips\//.test(r.url.pathname));
  expect(clips.length).toBeGreaterThanOrEqual(1);
  expect(new Set(clips.map((r) => r.url.pathname)).size).toBe(1); // that clip only, no nearest-match prefetch
  const base = new URL(baseURL!);
  for (const c of clips) {
    expect(c.url.origin).toBe(base.origin);
    expect(c.url.pathname).toMatch(ALLOWED(base.pathname));
    expect(c.method).toBe("GET");
    expect(c.url.search).toBe("");
    expect(c.body).toBeNull();
    expect(c.url.toString()).not.toContain(sessionId);
    expect(c.url.toString()).not.toContain(pitch);
  }
  expect(requests.length).toBeGreaterThanOrEqual(1);
  for (const h of requests) {
    const all = JSON.stringify(h);
    expect(all).not.toContain(sessionId);
    expect(h.cookie).toBeUndefined();
    expect(h.authorization).toBeUndefined();
    if (h.referer) {
      expect(h.referer).not.toContain("#");
      expect(h.referer).not.toContain("?");
    }
  }
});

test("the production build has no component gallery (a development tool)", async ({
  page,
}) => {
  await page.goto("./#/gallery");
  await expect(page.getByTestId("start-mic")).toBeVisible();
  await expect(page.getByText("Components and states")).toHaveCount(0);
});

test("the production build has no listening audit (#/listen) and fetches no listening audio", async ({
  page,
}) => {
  const seen: string[] = [];
  page.on("request", (r) => seen.push(r.url()));
  await page.goto("./#/listen");
  await expect(page.getByTestId("start-mic")).toBeVisible();
  await expect(page.getByTestId("progress-text")).toHaveCount(0);
  expect(seen.filter((u) => /\/listening\//.test(u))).toEqual([]);
  expect(
    (await page.request.get("./listening/listening.json")).headers()[
      "content-type"
    ] ?? "",
  ).not.toContain("json");
});

// Content-Security-Policy (index.html, docs/design/drive-security-review.md section 3.1). A meta tag, because GitHub
// Pages cannot set headers.
test("the built page carries a strict Content-Security-Policy meta tag", async ({
  request,
  baseURL,
}) => {
  const html = await (await request.get(baseURL!)).text();
  const m = html.match(
    /<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]+)"/,
  );
  expect(m, "CSP meta tag").not.toBeNull();
  const policy = Object.fromEntries(
    m![1].split(";").map((d) => {
      const [name, ...v] = d.trim().split(/\s+/);
      return [name, v];
    }),
  ) as Record<string, string[]>;
  expect(policy["default-src"]).toEqual(["'self'"]);
  expect(policy["script-src"]).toEqual(["'self'", "'wasm-unsafe-eval'"]);
  expect(policy["connect-src"]).toEqual(["'self'"]);
  expect(policy["object-src"]).toEqual(["'none'"]);
  expect(policy["base-uri"]).toEqual(["'self'"]);
  expect(policy["form-action"]).toEqual(["'none'"]);
  expect(policy["worker-src"]).toEqual(["'self'"]);
  for (const d of ["script-src", "worker-src", "connect-src", "default-src"])
    expect(policy[d].join(" "), d).not.toMatch(
      /blob:|unsafe-inline|https?:|\*/,
    );
  // it comes before anything that loads, and no inline script or style block exists for it to block
  expect(html.indexOf("Content-Security-Policy")).toBeLessThan(
    html.indexOf("<script"),
  );
  expect(html).not.toMatch(/<script(?![^>]*\ssrc=)[^>]*>\s*\S/);
  expect(html).not.toMatch(/<style[\s>]/);
});

test("no Content-Security-Policy violation while recording, analysing, replaying, playing a reference clip, exporting, importing and changing settings", async ({
  page,
  context,
}) => {
  test.setTimeout(300_000);
  const violations: string[] = [];
  const errors: string[] = [];
  await page.exposeFunction("__cspViolation", (s: string) =>
    violations.push(s),
  );
  await page.addInitScript(() => {
    const report = (e: SecurityPolicyViolationEvent) =>
      (
        window as unknown as { __cspViolation: (s: string) => void }
      ).__cspViolation(`${e.violatedDirective} ${e.blockedURI}`);
    document.addEventListener("securitypolicyviolation", report);
  });
  const watchConsole = (p: Page) =>
    p.on("console", (m) => {
      if (/content security policy|refused to/i.test(m.text()))
        errors.push(m.text());
    });
  watchConsole(page);
  context.on("page", watchConsole);
  context.on("weberror", (e) => {
    if (/content security policy/i.test(e.error().message))
      errors.push(e.error().message);
  });

  // the policy is really in force: an inline script is refused, and says so
  await page.goto("./");
  await page.evaluate(() => {
    const s = document.createElement("script");
    s.textContent = "window.__inlineRan = true";
    document.head.append(s);
  });
  await expect.poll(() => violations.length).toBeGreaterThan(0);
  expect(
    await page.evaluate(
      () => (window as unknown as { __inlineRan?: boolean }).__inlineRan,
    ),
  ).toBeUndefined();
  violations.length = 0;
  errors.length = 0;

  // record with the fake microphone (this loads the AudioWorklet), analyse
  await page.getByTestId("start-mic").click();
  const t0 = Date.now();
  await expect(
    page.getByTestId('check-result'),
  ).toBeVisible({ timeout: 30_000 });
  await page.getByTestId("continue").click();
  await page.getByTestId("start-reading").click();
  await page.waitForTimeout(
    Math.max(0, t0 + (fixtureSeconds - 0.7) * 1000 - Date.now()),
  );
  await page.getByTestId("stop-reading").click();
  await expect(page.getByTestId("session-title")).toHaveText(
    "Your result today",
    { timeout: 90_000 },
  );

  // replay the recording (blob: media)
  const wave = page.getByTestId("waveform");
  await expect(wave).toBeVisible();
  const ring = wave.locator("button.ring");
  await ring.click();
  await expect(ring).toHaveAttribute("data-state", "playing");
  await ring.click();

  // reference clip
  const near = page.getByRole("region", { name: "Voices near you" });
  await near.locator("summary").click(); // the list is a closed disclosure
  await near.getByRole("button").nth(0).click();
  await expect(near.getByRole("button").nth(0)).toHaveAttribute(
    "data-state",
    "playing",
    { timeout: 20_000 },
  );
  await near.getByRole("button").nth(0).click();

  // other screens, then settings: export (blob: download), delete, import
  for (const name of ["Progress", "Map"])
    await page.getByRole("link", { name }).first().click();
  await page.getByRole("link", { name: "Settings" }).first().click();
  await page.getByRole("switch", { name: "Include recordings" }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByTestId("export").click(),
  ]);
  const file = resolve(import.meta.dirname, "../test-results/csp-export.json");
  await download.saveAs(file);
  await page.getByTestId("delete-everything").click();
  await page.getByTestId("confirm-wipe-type").fill("DELETE");
  await page.getByTestId("confirm-wipe-yes").click();
  await expect(page.getByTestId("storage-summary")).toContainText(
    "0 recordings",
  );
  await page.getByTestId("import-input").setInputFiles(file);
  await expect(
    page.getByRole("status").filter({ hasText: /Imported \d+ new session/ }),
  ).toBeVisible();

  expect(violations, "securitypolicyviolation events").toEqual([]);
  expect(errors, "CSP console errors").toEqual([]);
});
