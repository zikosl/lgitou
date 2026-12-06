import { defineConfig } from "@playwright/test";

// A small Android phone. The API is replaced inside the tests: run
// "npm run build:e2e" first, nothing else is needed. Port 3200 and its own
// build folder, so that a local site on 3100 keeps running.
export default defineConfig({
  testDir: "./e2e",
  reporter: "line",
  forbidOnly: true,
  use: {
    baseURL: "http://127.0.0.1:3200",
    viewport: { width: 360, height: 740 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  },
  webServer: {
    command: "npm run start -- -p 3200",
    env: { NEXT_DIST_DIR: ".next-e2e" },
    url: "http://127.0.0.1:3200/ar",
    reuseExistingServer: false,
  },
});
