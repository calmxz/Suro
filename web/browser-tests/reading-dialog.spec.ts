import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { answerSlowly, box, givePhoto, question, questions } from './reading-support.ts';
import { button, hold, messageBox, sessions, toSessions } from './support.ts';
import { test } from './worker.ts';

const title = (page: Page) => page.getByRole('heading', { name: 'Readings of your pages' });

async function openReadings(page: Page) {
  await givePhoto(page);
  await button(page, 'Start learning').click();
  await expect(messageBox(page)).toBeVisible();
  await button(page, 'Check readings').click();
  await expect(question(page, '1341')).toBeVisible();
}

test('the keyboard starts at the title, and goes back to the button on Escape', async ({
  page,
}) => {
  await openReadings(page);
  await expect(title(page)).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(title(page)).toHaveCount(0);
  await expect(button(page, 'Check readings')).toBeFocused();
});

test('an answer that fails after the learner went back says so', async ({ page }) => {
  await openReadings(page);
  await page.route(/\/readings\/\d+$/, async (route) => {
    await expect(title(page)).toHaveCount(0);
    await route.abort();
  });
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await button(page, 'Back to the session').click();
  await expect(page.getByRole('alert')).toContainText('Suro did not answer.');
});

test('a late answer keeps what the learner typed after they opened the list again', async ({
  page,
}) => {
  await openReadings(page);
  await answerSlowly(page);
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await button(page, 'Back to the session').click();
  await button(page, 'Check readings').click();
  await box(page, '1341').fill('1348');
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await expect(box(page, '1341')).toHaveValue('1348');
});

test('an answer that gets no reply ends with a reason, and the next one is saved', async ({
  page,
}) => {
  await openReadings(page);
  await page.route(/\/readings\/\d+$/, () => undefined, { times: 1 });
  await page.clock.install();
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await page.clock.fastForward('00:31');
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await question(page, '25').getByRole('button', { name: 'It says 25' }).click();
  await expect(question(page, '25')).toContainText('You confirmed this.');
});

test('an answer that fails after the learner left the session is told on each screen', async ({
  page,
}) => {
  await openReadings(page);
  const held = await hold(page, /\/readings\/\d+$/);
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  const route = await held();
  await button(page, 'Back to the session').click();
  await toSessions(page);
  await route.abort();
  const told = page.getByRole('alert');
  await expect(told).toContainText('Suro may not have all your answers on the readings of “');
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
  await expect(messageBox(page)).toBeVisible();
  await expect(told).toBeVisible();
  // The learner sees there what Suro has.
  await button(page, 'Check readings').click();
  await expect(question(page, '1341')).toBeVisible();
  await expect(told).toHaveCount(0);
});

test('with a removed objective, the text does not say that Suro started each one', async ({
  page,
}) => {
  await givePhoto(page);
  await button(page, 'Remove').last().click();
  await expect(button(page, 'Put back')).toBeVisible();
  await button(page, 'Start learning').click();
  await button(page, 'Check readings').click();
  await expect(questions(page)).toContainText('No objective of this material is left to start.');
});
