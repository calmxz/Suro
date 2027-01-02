import { expect } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import { box, givePhoto, openReadings, question, startAndOpen } from './reading-support.ts';
import { button, sessions, settled, toSessions } from './support.ts';
import { test } from './worker.ts';

const answers = /\/readings\/\d+$/;
const aMaterial = /\/api\/materials\/\d+$/;
const lost = (page: Page) => page.getByText('Suro may not have all your answers');

const says = (page: Page, read: string) =>
  question(page, read)
    .getByRole('button', { name: `It says ${read}` })
    .click();

/** Holds each answer on a reading. One handler, because a second one lets the first requests go on. */
async function holdAnswers(page: Page) {
  const held: Array<Route> = [];
  await page.route(answers, (route) => void held.push(route));

  async function waitFor(place: number): Promise<Route> {
    await expect.poll(() => held.length).toBeGreaterThan(place);
    const route = held[place];
    if (route === undefined) {
      throw new Error('The page sent no such answer.');
    }
    return route;
  }

  return {
    sent: waitFor,
    /** Lets this answer reach the server, and waits until the page has handled the reply. */
    async save(place: number) {
      const route = await waitFor(place);
      const saved = page.waitForResponse(answers);
      await route.continue();
      expect((await saved).status()).toBe(200);
      await settled(page, saved);
    },
  };
}

async function leave(page: Page) {
  await button(page, 'Back to the session').click();
  await toSessions(page);
}

async function openNewest(page: Page) {
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
}

/** Types 1400 for 1341 in another tab, where the questions are open. */
async function typeElsewhere(other: Page) {
  await box(other, '1341').fill('1400');
  await question(other, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(question(other, '1341')).toContainText('You typed 1400.');
}

/** The first start fails, and the learner opens the questions in the session. */
async function failStartAndOpen(page: Page) {
  await givePhoto(page);
  await page.route('**/teaching/start', (route) => route.abort());
  await button(page, 'Start learning').click();
  await expect(button(page, 'Back to the objectives')).toBeVisible();
  await button(page, 'Check readings').click();
  await expect(question(page, '1341')).toBeVisible();
}

async function backToObjectives(page: Page) {
  await button(page, 'Back to the session').click();
  await button(page, 'Back to the objectives').click();
  await expect(button(page, 'Start learning')).toBeVisible();
}

test('two answers saved after the learner left both close their boxes', async ({ page }) => {
  await startAndOpen(page);
  const held = await holdAnswers(page);
  await box(page, '1341').fill('1347');
  await box(page, '25').fill('26');
  await says(page, '1341');
  await says(page, '25');
  await leave(page);
  await held.save(0);
  await held.save(1);

  await openNewest(page);
  await openReadings(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(question(page, '25')).toContainText('You confirmed this.');
  await expect.soft(box(page, '1341')).toHaveCount(0);
  await expect.soft(box(page, '25')).toHaveCount(0);
  await button(page, 'Skip all').click();
  await expect(button(page, 'Show them again')).toBeVisible();
});

test('an answer closes its box also when the learner typed elsewhere before they left', async ({
  page,
}) => {
  await startAndOpen(page);
  const held = await holdAnswers(page);
  await box(page, '1341').fill('1347');
  await says(page, '1341');
  await box(page, '25').fill('26');
  await leave(page);
  await held.save(0);

  await openNewest(page);
  await openReadings(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  // This one is not saved, so it stays.
  await expect(box(page, '25')).toHaveValue('26');
  await expect(box(page, '1341')).toHaveCount(0);
});

test('an answer that is refused after another tab started the teaching is told', async ({
  page,
  context,
}) => {
  await givePhoto(page);
  const other = await context.newPage();
  await other.goto(page.url());
  await typeElsewhere(other);
  await button(other, 'Start learning').click();
  await openReadings(other);

  const refused = page.waitForResponse(answers);
  await says(page, '1341');
  expect((await refused).status()).toBe(409);
  await expect(button(page, 'Check readings')).toBeVisible();
  await expect(page.getByRole('alert')).toBeVisible();
});

test('an answer saved just before the teaching starts closes its box', async ({ page }) => {
  await givePhoto(page);
  const held = await holdAnswers(page);
  await box(page, '1341').fill('1347');
  await says(page, '1341');
  await button(page, 'Start learning').click();
  await held.save(0);

  await openReadings(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(box(page, '1341')).toHaveCount(0);
});

test('an answer saved after the learner left the review closes its box', async ({ page }) => {
  await givePhoto(page);
  const held = await holdAnswers(page);
  await box(page, '1341').fill('1347');
  await says(page, '1341');
  await held.sent(0);
  await toSessions(page);
  await held.save(0);

  await openNewest(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(box(page, '1341')).toHaveCount(0);
});

test('an answer saved after the learner came back closes its box', async ({ page }) => {
  await startAndOpen(page);
  const held = await holdAnswers(page);
  await box(page, '1341').fill('1347');
  await says(page, '1341');
  await held.sent(0);
  await leave(page);
  await openNewest(page);
  await expect(button(page, 'Check readings')).toBeVisible();
  await held.save(0);

  await openReadings(page);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(box(page, '1341')).toHaveCount(0);
});

test('"Skip all" at the review takes the message about a lost answer away', async ({ page }) => {
  await failStartAndOpen(page);
  const held = await holdAnswers(page);
  await says(page, '1341');
  const late = await held.sent(0);
  await backToObjectives(page);
  await late.abort();
  await expect(lost(page)).toBeVisible();

  await button(page, 'Skip all').click();
  await expect(button(page, 'Show them again')).toBeVisible();
  await expect(lost(page)).toHaveCount(0);
});

test('opening the dialog again is no click that Suro did not take', async ({ page }) => {
  await startAndOpen(page);
  const held = await holdAnswers(page);
  await says(page, '1341');
  const late = await held.sent(0);
  await button(page, 'Back to the session').click();
  await button(page, 'Check readings').click();
  await expect(question(page, '1341')).toBeVisible();
  await late.abort();

  const told = page.getByRole('dialog').getByRole('alert');
  await expect(told).toContainText('Suro did not answer.');
  await expect(told).not.toContainText('Suro did not take what you clicked after that.');
});

test('when the readings do not load, the dialog has a button that tries again', async ({
  page,
}) => {
  await givePhoto(page);
  await button(page, 'Start learning').click();
  await expect(page.getByLabel('Your message')).toBeVisible();
  await page.route(aMaterial, (route) => route.abort());
  await button(page, 'Check readings').click();

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('alert')).toContainText('Try again');
  await expect(dialog.getByRole('button', { name: 'Try again' })).toBeVisible();
});

test('an answer replaces the one of another tab that the screen shows', async ({
  page,
  context,
}) => {
  await startAndOpen(page);
  const held = await holdAnswers(page);
  await says(page, '1341');
  await says(page, '25');
  await says(page, 'Milan');
  await held.save(0);
  await held.sent(1);

  const other = await context.newPage();
  await other.goto(page.url());
  await openReadings(other);
  await button(other, 'Change').click();
  await typeElsewhere(other);

  await held.save(1);
  await held.sent(2);
  await expect(question(page, '1341')).toContainText('You typed 1400.');
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await says(page, '1341');
  await held.save(2);

  const last = page.waitForResponse(answers);
  await (await held.sent(3)).continue();
  expect((await last).request().postDataJSON()).toMatchObject({ answer: 'confirmed' });
  expect.soft((await last).status()).toBe(200);
  await expect(question(page, '1341')).toContainText('You confirmed this.');
});

test('an answer saved after the learner left the review keeps the message', async ({ page }) => {
  await failStartAndOpen(page);
  const held = await holdAnswers(page);
  await says(page, '1341');
  const late = await held.sent(0);
  await backToObjectives(page);
  await says(page, '25');
  await held.sent(1);
  await toSessions(page);
  await late.abort();
  await expect(lost(page)).toBeVisible();

  await held.save(1);
  await expect(lost(page)).toBeVisible();
});

test('an answer that fails after the learner left the review is told', async ({ page }) => {
  await givePhoto(page);
  const { sent } = await holdAnswers(page);
  await says(page, '1341');
  const late = await sent(0);
  await toSessions(page);
  await late.abort();
  await expect(lost(page)).toBeVisible();
});

test('a text typed after the learner came back stays when an older answer is saved', async ({
  page,
}) => {
  await startAndOpen(page);
  await box(page, '1341').fill('1347');
  const { save, sent } = await holdAnswers(page);
  await says(page, '1341');
  await sent(0);
  await leave(page);
  await openNewest(page);
  await openReadings(page);
  await box(page, '1341').fill('1349');
  await save(0);
  await expect(box(page, '1341')).toHaveValue('1349');
});
