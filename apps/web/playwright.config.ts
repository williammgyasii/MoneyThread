import { defineConfig, devices } from '@playwright/test'

// Runs against the local stack (README, "Run locally"): web on :5173, API on :8787.
export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  outputDir: './e2e/results',
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  // The local API reads a database in the cloud; a full page has taken over 5 s (the default) to fill.
  expect: { timeout: 15_000 },
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // Watch runs slow each step down so a person can follow along.
    launchOptions: { slowMo: Number(process.env.SLOW_MO ?? 0) },
  },
  projects: [
    { name: 'phone', use: { ...devices['iPhone 15'], browserName: 'chromium' } },
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
  ],
})
