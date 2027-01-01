import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  testMatch: "commerce.acceptance.ts",
  timeout: 180000,
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:8000",
    trace: "off",
    screenshot: "off",
    video: "off",
    viewport: { width: 1440, height: 1100 },
  },
});
