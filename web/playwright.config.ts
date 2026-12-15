import { defineConfig, devices } from '@playwright/test';

// These ports differ from the ports of a normal start, so both can run at once.
const serverUrl = 'http://127.0.0.1:8010';
const webUrl = 'http://127.0.0.1:4183';
const buildFolder = 'node_modules/.browser-test';

export default defineConfig({
  testDir: 'browser-tests',
  forbidOnly: process.env['CI'] !== undefined,
  reporter: 'list',
  use: { baseURL: webUrl, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: devices['Desktop Chrome'] }],
  webServer: [
    {
      command: 'uv run python -m tests.browser_server',
      cwd: '../server',
      env: { PORT: '8010', SURO_WEB_ORIGIN: webUrl },
      url: `${serverUrl}/openapi.json`,
    },
    {
      command: `npx vite build --outDir ${buildFolder} && npx vite preview --outDir ${buildFolder} --host 127.0.0.1 --port 4183 --strictPort`,
      env: { VITE_API_URL: serverUrl },
      url: webUrl,
    },
  ],
});
