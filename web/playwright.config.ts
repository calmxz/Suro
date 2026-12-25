import { availableParallelism } from 'node:os';
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: 'browser-tests',
  forbidOnly: process.env['CI'] !== undefined,
  // Each worker has its own server and database: see browser-tests/worker.ts. The cap leaves
  // connections of Postgres and time of the computer for the behavior tests: see ADR 0018.
  fullyParallel: true,
  workers: Math.min(6, availableParallelism()),
  reporter: 'list',
  // The full check runs these tests beside the behavior tests, so an answer can take a while.
  expect: { timeout: 10_000 },
  use: { trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: devices['Desktop Chrome'] }],
});
