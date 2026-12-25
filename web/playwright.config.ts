import { once } from 'node:events';
import { createServer } from 'node:net';
import { availableParallelism } from 'node:os';
import { defineConfig, devices } from '@playwright/test';

// A run holds this port until its process ends, so a second run stops here. Later is too late:
// Playwright empties test-results before any setup, and the first run still writes there. The
// ports of the workers are not enough, because each one is free while its worker starts again.
const runPort = 4182;
// The workers read this file too, and they get the environment of their run.
if (process.env['BROWSER_RUN_HOLDS_PORT'] === undefined) {
  const holder = createServer().listen(runPort, '127.0.0.1').unref();
  try {
    await once(holder, 'listening');
  } catch (error) {
    throw new Error(
      `Port ${runPort} is already in use, probably by another run of the browser tests.`,
      { cause: error },
    );
  }
  process.env['BROWSER_RUN_HOLDS_PORT'] = '1';
}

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
