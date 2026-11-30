import { defineConfig } from "@playwright/test";

// A small Android phone. The API is replaced inside the tests: run
// "npm run build" first, nothing else is needed.
export default defineConfig({
  testDir: "./e2e",
  reporter: "line",
  forbidOnly: true,
  use: {
    baseURL: "http://127.0.0.1:3100",
    viewport: { width: 360, height: 740 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  },
  webServer: {
    command: "npm run start -- -p 3100",
    url: "http://127.0.0.1:3100/ar",
    reuseExistingServer: false,
  },
});
