import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // Inlined files would need a looser security policy, so nothing is inlined.
  build: { assetsInlineLimit: 0, modulePreload: { polyfill: false } },
  test: { environment: "jsdom", restoreMocks: true, unstubGlobals: true },
});
