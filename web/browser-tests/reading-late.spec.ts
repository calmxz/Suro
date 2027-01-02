import { expect } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import { box, givePhoto, question } from './reading-support.ts';
import { button, messageBox, sendDeletion, sessions, toSessions } from './support.ts';
import { test } from './worker.ts';

const answers = /\/readings\/\d+$/;
const lost = (page: Page) => page.getByText('Suro may not have all your answers');
const says = (page: Page, read: string) =>
  question(page, read).getByRole('button', { name: `It says ${read}` });

async function openNewest(page: Page) {
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
}

async function openReadings(page: Page) {
  await expect(messageBox(page)).toBeVisible();
  await button(page, 'Check readings').click();
  await expect(question(page, '1341')).toBeVisible();
}

async function startAndOpen(page: Page) {
  await givePhoto(page);
  await button(page, 'Start learning').click();
  await openReadings(page);
}

/** Holds only the next answer. The result waits for its request, and gives it. */
async function holdNext(page: Page): Promise<() => Promise<Route>> {
  let held: Route | undefined;
  await page.route(
    answers,
    (route) => {
      held = route;
    },
    { times: 1 },
  );
  return async () => {
    await expect.poll(() => held).toBeDefined();
    if (held === undefined) {
      throw new Error('The page sent no answer to hold.');
    }
    return held;
  };
}

/** Types 1347 and saves it, and holds the request. */
async function holdTyped(page: Page) {
  const held = await holdNext(page);
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  return held();
}

async function leave(page: Page) {
  await button(page, 'Back to the session').click();
  await toSessions(page);
}

test('an answer that arrives after its time limit does not replace a newer one', async ({
  page,
}) => {
  await startAndOpen(page);
  await page.clock.install();
  const late = await holdTyped(page);
  await page.clock.fastForward('00:31');
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await says(page, '1341').click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');

  expect((await late.fetch()).status()).toBe(409);

  await button(page, 'Back to the session').click();
  await openReadings(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
});

test('at the review, an answer from before the learner left does not replace a newer one', async ({
  page,
}) => {
  await givePhoto(page);
  const late = await holdTyped(page);
  await toSessions(page);
  await openNewest(page);
  await says(page, '1341').click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');

  expect((await late.fetch()).status()).toBe(409);
});

test('an answer that waited in turn since before the learner left does not replace a newer one', async ({
  page,
}) => {
  await startAndOpen(page);
  const first = await holdTyped(page);
  await says(page, '25').click();
  await leave(page);
  await openNewest(page);
  await openReadings(page);
  await box(page, '25').fill('26');
  await question(page, '25').getByRole('button', { name: 'Save' }).click();
  await expect(question(page, '25')).toContainText('You typed 26.');

  const waiting = page.waitForResponse(answers);
  await first.fulfill({ response: await first.fetch() });
  await waiting;
  await expect(page.getByRole('dialog').getByRole('alert')).toContainText('newer answer');

  await button(page, 'Back to the session').click();
  await openReadings(page);
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await expect(question(page, '25')).toContainText('You typed 26.');
});

test('a second click on the same reading, and one right after "Skip all", both count', async ({
  page,
}) => {
  await startAndOpen(page);
  const held = await holdNext(page);
  await says(page, '1341').click();
  const first = await held();
  await question(page, '1341').getByRole('button', { name: 'Skip' }).click();
  await button(page, 'Skip all').click();
  await says(page, '25').click();
  await first.continue();

  await button(page, 'Show them again').click();
  await expect(question(page, '25')).toContainText('You confirmed this.');
  await expect(question(page, '1341')).toContainText('You skipped this.');
  await expect(question(page, 'Milan')).toContainText('You skipped this.');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('an answer that fails while the learner is at the readings again is told there', async ({
  page,
}) => {
  await startAndOpen(page);
  const late = await holdTyped(page);
  await leave(page);
  await openNewest(page);
  await openReadings(page);
  await late.abort();
  const told = page.getByRole('dialog').getByRole('alert');
  await expect(told).toContainText('Suro may not have all your answers on the readings of “');

  await says(page, '1341').click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(lost(page)).toHaveCount(0);
});

test('a deleted session leaves no message about a lost answer', async ({ page }) => {
  await startAndOpen(page);
  const late = await holdTyped(page);
  await leave(page);
  await late.abort();
  await expect(lost(page)).toBeVisible();

  const newest = sessions(page).getByRole('listitem').first();
  await newest.getByRole('button', { name: 'Rename' }).click();
  const own = `Plague ${crypto.randomUUID().slice(0, 8)}`;
  await page.getByLabel('New name').fill(own);
  await button(page, 'Save the name').click();
  await sendDeletion(page, own);

  await expect(sessions(page).getByRole('listitem', { name: own })).toHaveCount(0);
  await expect(lost(page)).toHaveCount(0);
});
