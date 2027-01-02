import { expect } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import { box, givePhoto, openReadings, question, startAndOpen } from './reading-support.ts';
import {
  button,
  hold,
  newName,
  sendDeletion,
  session,
  sessions,
  settled,
  toSessions,
} from './support.ts';
import { test } from './worker.ts';

const answers = /\/readings\/\d+$/;
const lost = (page: Page) => page.getByText('Suro may not have all your answers');

/** Confirms this reading, and holds the request. */
async function holdAnswer(page: Page, read: string) {
  const held = await hold(page, answers, { times: 1 });
  await question(page, read).getByRole('button', { name: 'It says' }).click();
  return held();
}

async function leave(page: Page) {
  await button(page, 'Back to the session').click();
  await toSessions(page);
}

async function comeBack(page: Page) {
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
  await openReadings(page);
}

test('a lost answer is told also when the sign-in has ended', async ({ page }) => {
  await startAndOpen(page);
  const late = await holdAnswer(page, '1341');
  await leave(page);
  const signIn = { status: 302, headers: { location: 'https://example.com/' } };
  await page.route(/\/api\/materials\/\d+$/, (route) => route.fulfill(signIn));
  await late.fulfill(signIn);
  await expect(lost(page)).toBeVisible();
});

test('an answer that fails after its session was deleted leaves no message', async ({ page }) => {
  await startAndOpen(page);
  const late = await holdAnswer(page, '1341');
  await leave(page);
  const own = newName('Plague');
  await sessions(page).getByRole('button', { name: 'Rename' }).first().click();
  await page.getByLabel('New name').fill(own);
  await button(page, 'Save the name').click();
  await sendDeletion(page, own);
  await expect(session(page, own)).toHaveCount(0);

  const after = page.waitForResponse(/\/api\/materials\/\d+$/);
  await late.abort();
  await settled(page, after);
  await expect(lost(page)).toHaveCount(0);
});

test('a "Skip all" that typed text stops is told after the learner left', async ({ page }) => {
  await startAndOpen(page);
  const late = await holdAnswer(page, '25');
  await box(page, '1341').fill('1347');
  await button(page, 'Skip all').click();
  await leave(page);
  await late.continue();
  // No other screen has a box to save, or a button to click again.
  await expect(lost(page)).toHaveText(/The test material”\. Check them again\.$/);
});

test('in the session, "Skip all" stops once for typed text that is not saved', async ({ page }) => {
  await startAndOpen(page);
  await box(page, '1341').fill('1347');
  await button(page, 'Skip all').click();
  await expect(page.getByRole('alert')).toContainText('You typed an answer that is not saved.');
  await button(page, 'Skip all').click();
  await expect(button(page, 'Show them again')).toBeVisible();
});

test('after a failed start, the message goes when Suro saves an answer at the review', async ({
  page,
}) => {
  await givePhoto(page);
  await page.route('**/teaching/start', (route) => route.abort());
  await button(page, 'Start learning').click();
  await expect(button(page, 'Back to the objectives')).toBeVisible();
  await button(page, 'Check readings').click();
  // The next try of the first objective uses the answer.
  await expect(page.locator('.readings')).toContainText('that it has not started yet');
  const late = await holdAnswer(page, '1341');
  await button(page, 'Back to the session').click();
  await button(page, 'Back to the objectives').click();
  await late.abort();
  await expect(lost(page)).toBeVisible();

  await question(page, '1341').getByRole('button', { name: 'It says' }).click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(lost(page)).toHaveCount(0);
});

test('the message stays when another answer is saved after the dialog closed', async ({ page }) => {
  await startAndOpen(page);
  // One handler for both, because a second one lets the first request go on.
  const held: Array<Route> = [];
  await page.route(answers, (route) => void held.push(route));
  await question(page, '1341').getByRole('button', { name: 'It says' }).click();
  await expect.poll(() => held.length).toBe(1);
  await leave(page);
  await comeBack(page);
  await question(page, '25').getByRole('button', { name: 'It says' }).click();
  await expect.poll(() => held.length).toBe(2);
  await button(page, 'Back to the session').click();
  await held[0]?.abort();
  await expect(lost(page)).toBeVisible();

  const saved = page.waitForResponse(answers);
  await held[1]?.continue();
  await settled(page, saved);
  await expect(lost(page)).toBeVisible();
});

test('a typed text that the learner replaced does not come back', async ({ page }) => {
  await startAndOpen(page);
  await box(page, '1341').fill('1347');
  const late = await holdAnswer(page, '1341');
  await leave(page);
  const saved = page.waitForResponse(answers);
  await late.continue();
  await settled(page, saved);
  await comeBack(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(box(page, '1341')).toHaveCount(0);
});

for (const where of ['session', 'review']) {
  test(`at the ${where}, a refused answer names its reading, and the clicks that it dropped`, async ({
    page,
    context,
  }) => {
    await (where === 'session' ? startAndOpen(page) : givePhoto(page));
    const other = await context.newPage();
    await other.goto(page.url());
    if (where === 'session') {
      await openReadings(other);
    }
    await box(other, '1341').fill('1400');
    await question(other, '1341').getByRole('button', { name: 'Save' }).click();
    await expect(question(other, '1341')).toContainText('You typed 1400.');

    const late = await holdAnswer(page, '1341');
    await question(page, '25').getByRole('button', { name: 'It says' }).click();
    await late.continue();

    const told = page.getByRole('alert');
    await expect(told).toContainText('Suro has another answer on “1341” already.');
    await expect(told).toContainText('Suro did not take what you clicked after that.');
    await expect(question(page, '1341')).toContainText('You typed 1400.');
  });
}
