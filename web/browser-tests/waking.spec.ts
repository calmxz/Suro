import { expect } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import { giveMaterial, messageBox, named, newName, session, toSessions } from './support.ts';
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

test('while the server wakes, the teaching shows a skeleton, and then starts with no reload', async ({
  page,
}) => {
  await giveMaterial(page);
  let asleep = true;
  let failures = 0;
  await page.route('**/teaching', (route) => {
    failures += 1;
    return asleep ? route.abort() : route.continue();
  });
  await page.getByRole('button', { name: 'Start learning' }).click();

  await expect(skeleton(page)).toBeVisible();
  await expect.poll(() => failures).toBeGreaterThan(4);
  await expect(page.getByRole('alert')).toHaveCount(0);
  asleep = false;

  await expect(messageBox(page)).toBeVisible();
  await expect(skeleton(page)).toHaveCount(0);
});

test('the list says in words that it loads, for a learner who does not see the skeleton', async ({
  page,
}) => {
  await sleep(page);
  await page.goto('/');

  await expect(page.getByText('Suro is loading your sessions.')).toBeAttached();
});

test('when a list that is on the screen cannot load again, the learner reads it at once', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  await toSessions(page);
  await expect(session(page, name)).toBeVisible();
  // The learner leaves the review during the request, so its answer loads the list again.
  await session(page, name).getByRole('button', { name: 'Open' }).click();
  let held: Route | undefined;
  await page.route('**/api/materials/text', (route) => {
    held = route;
  });
  await page.getByLabel('Or paste the text').fill('Cells make energy from food. Once more.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(session(page, name)).toBeVisible();
  let failures = 0;
  await page.route('**/api/materials', (route) => {
    failures += 1;
    return route.abort();
  });
  await expect.poll(() => held).toBeDefined();
  await held?.abort();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not show your sessions. Reload the page later.',
  );
  expect(failures).toBe(1);
});

test('when the sign-in at Cloudflare has ended, the page asks for a reload at once', async ({
  page,
}) => {
  await page.goto('/');
  let requests = 0;
  // Cloudflare Access answers each request with a redirect to its sign-in.
  await page.route('**/api/materials', (route) => {
    requests += 1;
    return route.fulfill({
      status: 302,
      headers: { Location: 'https://team.cloudflareaccess.test/login' },
    });
  });
  await page.reload();

  await expect(page.getByRole('alert')).toHaveText(
    'Your sign-in has ended. Reload the page to sign in again.',
  );
  expect(requests).toBe(1);
});
