import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  workers: 2, // Match the local analyzer capacity; overload is tested explicitly.
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:8000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "desktop",
      testIgnore: /api-benchmark.spec.ts/,
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1440, height: 1100 },
      },
    },
    {
      name: "mobile",
      testIgnore: /api-benchmark.spec.ts/,
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
      },
    },
    {
      name: "api-benchmark",
      testMatch: /api-benchmark.spec.ts/,
      dependencies: ["desktop", "mobile"],
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1440, height: 1100 },
        trace: "off",
      },
    },
  ],
});
