import { defineConfig, devices } from "@playwright/test";

// Locally the installed Chrome is used, so there is no browser to download.
const channel = process.env.CI ? undefined : "chrome";

export default defineConfig({
  testDir: "./e2e",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  use: { baseURL: "http://localhost:3100", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], channel } },
    { name: "mobile", use: { ...devices["Pixel 7"], channel } },
  ],
  // The API is mocked in the tests, so only the web app has to run.
  webServer: {
    command: "pnpm exec next start -p 3100",
    url: "http://localhost:3100",
    reuseExistingServer: false,
    // Server rendering cannot be mocked from the browser; point it at a dead port so
    // tests never read a real API that happens to be running.
    env: { API_INTERNAL_URL: "http://127.0.0.1:9" },
  },
});
