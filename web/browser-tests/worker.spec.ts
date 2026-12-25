import { spawnSync } from 'node:child_process';
import { existsSync, writeFileSync } from 'node:fs';
import { expect } from '@playwright/test';
import { startApp, test } from './worker.ts';

test('a worker leaves the app folder alone when its port is in use', async ({ appUrl }, {
  parallelIndex,
}) => {
  // A build empties the folder, so this file shows whether one ran.
  const kept = `node_modules/.browser-test/${parallelIndex}/of-the-first-run.txt`;
  writeFileSync(kept, '');
  await expect(startApp(parallelIndex)).rejects.toThrow(`Port ${new URL(appUrl).port}`);
  expect(existsSync(kept)).toBe(true);
});

test('a second run stops when it reads the config, because this run holds its port', () => {
  // A list of the tests reads the config as a run does, and it changes nothing if it goes through.
  const { BROWSER_RUN_HOLDS_PORT: _, ...env } = process.env;
  const cli = 'node_modules/@playwright/test/cli.js';
  const second = spawnSync(process.execPath, [cli, 'test', '--list'], { env, encoding: 'utf8' });
  expect(second.stdout + second.stderr).toContain('address already in use 127.0.0.1:4182');
  expect(second.status).toBe(1);
});
