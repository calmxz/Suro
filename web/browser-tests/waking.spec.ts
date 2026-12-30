import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  changeBox,
  give,
  giveMaterial,
  hold,
  learner,
  loseFirst,
  messageBox,
  named,
  newName,
  openSession,
  session,
  startTeaching,
  toSessions,
  unique,
} from './support.ts';
import { test } from './worker.ts';

const skeleton = (page: Page) => page.locator('.skeleton');

/** The server sleeps: each request to this address fails until the result is called. */
async function sleep(page: Page, url = '**/api/materials{,/*}') {
  let asleep = true;
  let failures = 0;
  await page.route(url, (route) => {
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
  const server = await sleep(page, '**/teaching');
  await page.getByRole('button', { name: 'Start learning' }).click();

  await expect(skeleton(page)).toBeVisible();
  await expect.poll(server.failures).toBeGreaterThan(4);
  await expect(page.getByRole('alert')).toHaveCount(0);
  server.wake();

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
  await openSession(page, name);
  const heldRequest = await hold(page, '**/api/materials/text');
  await give(page, 'Cells make energy from food. Once more.');
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(session(page, name)).toBeVisible();
  let failures = 0;
  await page.route('**/api/materials', (route) => {
    failures += 1;
    return route.abort();
  });
  await (await heldRequest()).abort();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not show your sessions. Reload the page later.',
  );
  expect(failures).toBe(1);
});

const signInEnded =
  'Your sign-in has ended. Reload the page to sign in again. To keep what you typed, sign in again in a new tab first, and then send it here.';

/** Cloudflare Access answers each request to this address with a redirect to its sign-in. */
async function endSignIn(page: Page, url: string) {
  let requests = 0;
  await page.route(url, (route) => {
    requests += 1;
    return route.fulfill({
      status: 302,
      headers: { Location: 'https://team.cloudflareaccess.test/login' },
    });
  });
  return () => requests;
}

test('when the sign-in at Cloudflare has ended, the page asks for a reload at once', async ({
  page,
}) => {
  // Its request can come after the load of the page, and it does not count.
  const first = page.waitForResponse('**/api/materials');
  await page.goto('/');
  await first;
  const requests = await endSignIn(page, '**/api/materials');
  await page.reload();

  await expect(page.getByRole('alert')).toHaveText(signInEnded);
  expect(requests()).toBe(1);
});

test('a message that the learner wrote when the sign-in ended can be sent after a new sign-in', async ({
  page,
}) => {
  await startTeaching(page);
  await expect(messageBox(page)).toBeVisible();
  await endSignIn(page, '**/teaching{,/*}');
  await messageBox(page).fill('Cells make energy.');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(page.getByRole('alert')).toHaveText(signInEnded);
  await expect(messageBox(page)).toHaveValue('Cells make energy.');
  // The learner signed in again in a new tab.
  await page.unroute('**/teaching{,/*}');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(learner(page)).toHaveText(['Cells make energy.']);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('when the sign-in ends while the learner waits for a reply, the page says so at once', async ({
  page,
}) => {
  await startTeaching(page);
  await expect(messageBox(page)).toBeVisible();
  await page.route('**/teaching/messages', (route) => route.abort());
  const requests = await endSignIn(page, '**/teaching');
  await messageBox(page).fill('Cells make energy.');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(page.getByRole('alert')).toHaveText(signInEnded);
  expect(requests()).toBe(1);
});

test('when the sign-in ends while Suro changes the objectives, the page says so at once', async ({
  page,
}) => {
  await giveMaterial(page);
  await page.route('**/objectives/change', async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    await route.fulfill({
      response,
      json: { ...view, change: { ...view.change, state: 'running' } },
    });
  });
  const requests = await endSignIn(page, '**/api/materials/*');
  await changeBox(page).fill('Make it shorter.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();

  await expect(page.getByRole('alert')).toHaveText(signInEnded);
  expect(requests()).toBe(1);
});

test('a request that never gets an answer does not hold the reading of a material', async ({
  page,
}) => {
  await page.clock.install();
  await page.goto('/');
  const firstRequest = await loseFirst(page, /\/api\/materials\/\d+$/);
  await give(page, named(newName()));
  await firstRequest();

  await page.clock.fastForward('00:31');

  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});

test('a request that never gets an answer does not hold the wait for a reply', async ({ page }) => {
  await page.clock.install();
  await startTeaching(page);
  await page.route('**/teaching/messages', async (route) => {
    await route.fetch();
    await route.abort();
  });
  const firstRequest = await loseFirst(page, '**/teaching');
  await messageBox(page).fill('Cells make energy.');
  await page.getByRole('button', { name: 'Send' }).click();
  await firstRequest();

  await page.clock.fastForward('00:31');

  await expect(learner(page)).toHaveText(['Cells make energy.']);
  await expect(messageBox(page)).toHaveValue('');
});

test('a request that never gets an answer does not hold the teaching after a refusal', async ({
  page,
}) => {
  await page.clock.install();
  await startTeaching(page);
  await page.route('**/teaching/messages', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Suro is busy.' } }),
  );
  const firstRequest = await loseFirst(page, '**/teaching');
  await messageBox(page).fill('Cells make energy.');
  await page.getByRole('button', { name: 'Send' }).click();
  await firstRequest();

  await page.clock.fastForward('00:31');

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
});

test('requests that never get an answer do not hold the review after a refusal', async ({
  page,
}) => {
  await page.clock.install();
  await giveMaterial(page);
  await page.route('**/objectives/removed', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Suro is busy.' } }),
  );
  const teachingRequest = await loseFirst(page, '**/teaching');
  const materialRequest = await loseFirst(page, /\/api\/materials\/\d+$/);
  await page.getByRole('button', { name: 'Remove' }).first().click();
  await teachingRequest();

  await page.clock.fastForward('00:31');
  await materialRequest();
  await page.clock.fastForward('00:31');

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
});

test('a request that never gets an answer does not hold a refused split', async ({ page }) => {
  await page.clock.install();
  await page.goto('/');
  await give(page, unique('Suro refuses this split. Cells make energy from food.'));
  const tryAgain = page.getByRole('button', { name: 'Try again' });
  await expect(tryAgain).toBeVisible();
  await page.route('**/split-again', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Suro is busy.' } }),
  );
  const firstRequest = await loseFirst(page, /\/api\/materials\/\d+$/);
  await tryAgain.click();
  await firstRequest();

  await page.clock.fastForward('00:31');

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(tryAgain).toBeEnabled();
});
