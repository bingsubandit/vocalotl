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

// base './': the site lives under /vocalotl/ on GitHub Pages and at / in development; every asset URL is relative.
export default defineConfig({
  base: "./",
  plugins: [svelte(), devCsp],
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
