import { svelte } from "@sveltejs/vite-plugin-svelte";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const align = fileURLToPath(new URL("../crates/align/web", import.meta.url));

// The dev server injects styles as <style> elements and talks to the browser over a WebSocket, which the strict CSP in
// index.html (kept for the production build) would block. Only in `vite` (serve) the policy is relaxed for those two.
const devCsp = {
  name: "dev-csp",
  apply: "serve" as const,
  transformIndexHtml: (html: string) =>
    html
      .replace("style-src 'self';", "style-src 'self' 'unsafe-inline';")
      .replace("connect-src 'self';", "connect-src 'self' ws: http:;"),
};

// Google Drive sync (src/lib/drive, docs/design/drive-security-review.md section 3.1). When the build has it, the page's
// Content-Security-Policy gains exactly the Google hosts the sign-in script and the Drive calls need, and nothing else.
// The flag is the same as src/lib/features.ts: on in a production build (off with VITE_CLOUD_STORAGE=0), off in the dev
// server and in unit tests unless VITE_CLOUD_STORAGE=1. The hosts only matter once the person asks to connect: the script is not loaded before.
let building = false;
const cloudCsp = {
  name: "cloud-csp",
  configResolved: (c: { command: string }) => {
    building = c.command === "build";
  },
  transformIndexHtml: {
    order: "post" as const,
    handler(html: string) {
      const flag = process.env.VITE_CLOUD_STORAGE;
      const on = building ? flag !== "0" : flag === "1";
      if (!on) return html;
      const g = "https://accounts.google.com/gsi/";
      return html
        .replace("script-src 'self' 'wasm-unsafe-eval'", `script-src 'self' 'wasm-unsafe-eval' ${g}client`)
        .replace("connect-src 'self'", `connect-src 'self' https://www.googleapis.com ${g}`)
        .replace(/(style-src 'self'(?: 'unsafe-inline')?);/, `$1 ${g}style;`)
        .replace("object-src 'none'", `frame-src ${g}; object-src 'none'`);
    },
  },
};

// base './': the site lives under /vocalotl/ on GitHub Pages and at / in development; every asset URL is relative.
export default defineConfig({
  base: "./",
  plugins: [svelte(), devCsp, cloudCsp],
  resolve: {
    alias: { "@align": align },
    conditions: ["browser"],
  },
  server: { fs: { allow: [".."] } },
  worker: { format: "es" },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.ts"],
    setupFiles: ["src/test-setup.ts"],
    testTimeout: 60000,
  },
});
