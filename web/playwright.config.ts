import { defineConfig, devices } from '@playwright/test';

// These ports differ from the ports of a normal start, so both can run at once.
const serverPort = '8010';
const webPort = '4183';
const serverUrl = `http://127.0.0.1:${serverPort}`;
const webUrl = `http://127.0.0.1:${webPort}`;
const buildFolder = 'node_modules/.browser-test';

export default defineConfig({
  testDir: 'browser-tests',
  forbidOnly: process.env['CI'] !== undefined,
  // Every test file shares one server and one owner, who has one step at a time.
  workers: 1,
  reporter: 'list',
  // The full check runs these tests beside the behavior tests, so an answer can take a while.
  expect: { timeout: 10_000 },
  use: { baseURL: webUrl, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: devices['Desktop Chrome'] }],
  webServer: [
    {
      command: 'uv run python -m tests.browser_server',
      cwd: '../server',
      env: { PORT: serverPort, SURO_WEB_ORIGIN: webUrl },
      url: `${serverUrl}/openapi.json`,
    },
    {
      command: `npx vite build --outDir ${buildFolder} && npx vite preview --outDir ${buildFolder} --host 127.0.0.1 --port ${webPort} --strictPort`,
      // The scripted server answers at once, so the app asks it again after 100 ms, not 2 s.
      env: { VITE_API_URL: serverUrl, VITE_ASK_EVERY_MS: '100' },
      url: webUrl,
    },
  ],
});
