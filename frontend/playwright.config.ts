import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests run against a live stack:
 *  - backend with ENV=test on the joborbit_e2e database, fixtures loaded (`python -m app.cli e2e-fixtures`)
 *  - frontend (next dev or next start) on E2E_BASE_URL
 *  - Mailpit on MAILPIT_URL to read confirmation emails
 * See docs/DEPLOYMENT.md, "Running end-to-end tests".
 */
const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  globalSetup: "./e2e/global-setup.ts",
  use: { baseURL, channel: "chrome", trace: "retain-on-failure", locale: "en-US" },
  projects: [
    { name: "desktop-1440", use: { ...devices["Desktop Chrome"], channel: "chrome", viewport: { width: 1440, height: 900 } } },
    { name: "tablet-768", testMatch: /(search|i18n|layout)\.spec\.ts/, use: { channel: "chrome", viewport: { width: 768, height: 1024 } } },
    { name: "mobile-375", testMatch: /(search|i18n|layout)\.spec\.ts/, use: { channel: "chrome", viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true } },
  ],
});
