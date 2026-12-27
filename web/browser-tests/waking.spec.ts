import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { giveMaterial, named, newName, session, toSessions } from './support.ts';
import { test } from './worker.ts';

const skeleton = (page: Page) => page.locator('.skeleton');

/** The server sleeps: each request about the sessions fails until the result is called. */
async function sleep(page: Page) {
  let asleep = true;
  let failures = 0;
  await page.route('**/api/materials{,/*}', (route) => {
    if (!asleep) {
      return route.continue();
    }
    failures += 1;
    return failures % 2 === 0
      ? route.fulfill({ status: 503, body: 'Service Unavailable' })
      : route.abort();
  });
  return {
    failures: () => failures,
    wake: () => {
      asleep = false;
    },
  };
}

test('while the server wakes, the list shows a skeleton, and then the sessions with no reload', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const server = await sleep(page);
  await page.goto('/');

  await expect(skeleton(page)).toBeVisible();
  // More than the three failures after which the app gives up on a server that is awake.
  await expect.poll(server.failures).toBeGreaterThan(4);
  await expect(skeleton(page)).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
  server.wake();

  await expect(session(page, name)).toBeVisible();
  await expect(skeleton(page)).toHaveCount(0);
});

test('while the server wakes, the address of a session shows a skeleton, and then the session', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const server = await sleep(page);
  await page.reload();

  await expect(skeleton(page)).toBeVisible();
  await expect.poll(server.failures).toBeGreaterThan(4);
  await expect(page.getByRole('alert')).toHaveCount(0);
  server.wake();

  await expect(page.getByRole('heading', { name })).toBeVisible();
  await expect(skeleton(page)).toHaveCount(0);
});

test('a server that never wakes ends the skeleton with a message', async ({ page }) => {
  await sleep(page);
  await page.goto('/');

  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not show your sessions. Reload the page later.',
  );
  await expect(skeleton(page)).toHaveCount(0);
});

test('a learner who leaves a session that does not open sees the list', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const server = await sleep(page);
  await page.reload();
  await expect(skeleton(page)).toBeVisible();
  await toSessions(page);
  server.wake();

  await expect(session(page, name)).toBeVisible();
});
