import { spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { existsSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { expect } from '@playwright/test';
import { giveMaterial, hold, messageBox, startTeaching, tutor } from './support.ts';
import { endSteps, endRequests, serverUrlOf, startApp, test } from './worker.ts';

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

/** A server that counts the requests. It never answers, or gives these answers in turn. */
async function countingServer(answers: Array<string> = []) {
  const seen = { requests: 0 };
  const server = createServer((_, response) => {
    const answer = answers[seen.requests];
    seen.requests += 1;
    if (answer !== undefined) {
      response.end(answer);
    }
  });
  await once(server.listen(0, '127.0.0.1').unref(), 'listening');
  const address = server.address();
  if (address === null || typeof address === 'string') {
    throw new Error('The server has no port.');
  }
  return { seen, url: `http://127.0.0.1:${address.port}/` };
}

test('a test passes when a poll still runs at its end, also in a page that it opened', async ({
  page: first,
  context,
}) => {
  const { seen, url } = await countingServer();
  for (const page of [first, await context.newPage()]) {
    await page.route(url, async (route) => {
      const response = await route.fetch();
      await route.fulfill({ response });
    });
    await page.goto('/');
    await page.evaluate((address) => void fetch(address).catch(() => null), url);
  }
  await expect.poll(() => seen.requests).toBe(2);
});

test('the end of a test does not send a request that the test held back', async ({
  page,
  context,
}) => {
  const { seen, url } = await countingServer();
  await page.goto('/');
  const heldRequest = await hold(page, url);
  await page.evaluate((address) => void fetch(address).catch(() => null), url);
  await heldRequest();

  await endRequests(context);

  // Time for the request to arrive, if it was sent.
  await page.waitForTimeout(500);
  expect(seen.requests).toBe(0);
});

test('the end of a test asks the server again until it is not busy', async () => {
  const { seen, url } = await countingServer(['true', 'true', 'false']);

  await endSteps(url.slice(0, -1));

  expect(seen.requests).toBe(3);
});

test('the end of a test waits until the tutor has written its reply', async ({ page }, {
  parallelIndex,
}) => {
  await startTeaching(page);
  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(tutor(page).last()).toContainText('You');

  await endSteps(serverUrlOf(parallelIndex));

  // The server refuses a new material while it writes.
  await giveMaterial(page);
});
