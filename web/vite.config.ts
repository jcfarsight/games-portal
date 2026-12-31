import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import aws from "./aws.json" with { type: "json" };

const { address } = aws;

if (address && !/^https:\/\/[a-z0-9]+\.cloudfront\.net$/.test(address)) {
  throw new Error(`${address} in aws.json isn't a CloudFront address. scripts/release.mjs fills it in.`);
}

// GitHub Pages can't send security headers, so the page carries its own rules. It may only
// talk to our AWS address, and only show pictures that it fetched from there itself.
export const RULES = [
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' blob:",
  `connect-src ${address || "'none'"}`,
  "base-uri 'none'",
  "form-action 'none'",
].join("; ");

export default defineConfig({
  base: "/games-portal/",
  plugins: [
    react(),
    {
      name: "security-rules",
      apply: "build",
      transformIndexHtml: () => [
        {
          tag: "meta",
          attrs: { "http-equiv": "Content-Security-Policy", content: RULES },
          injectTo: "head-prepend",
        },
      ],
    },
  ],
  // Inlined files would need looser security rules, so nothing is inlined.
  build: { assetsInlineLimit: 0, modulePreload: { polyfill: false } },
  // Where the page is read. GitHub's own clock is on UTC, which hides mistakes with days.
  test: { env: { TZ: "Pacific/Auckland" }, environment: "jsdom", restoreMocks: true, unstubGlobals: true },
});
