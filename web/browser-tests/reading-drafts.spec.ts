import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { box, confirm, givePhoto, question } from './reading-support.ts';
import { button, sessions, toSessions, tutor } from './support.ts';
import { test } from './worker.ts';

const notSaved =
  'You typed an answer that is not saved. Save it, or click again to go on without it.';

/** Clicks "Start learning" once, and expects the teaching and not the warning. */
async function startsAtOnce(page: Page) {
  await button(page, 'Start learning').click();
  await expect(page.getByText(notSaved).or(tutor(page))).toBeVisible();
  await expect(page.getByText(notSaved)).toHaveCount(0);
}

test('the warning about an unsaved answer comes with a box that shows it, after coming back', async ({
  page,
}) => {
  await givePhoto(page);
  await confirm(page, ['1341']);
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await box(page, '1341').fill('1347');
  await toSessions(page);
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await button(page, 'Start learning').click();
  await expect(page.getByRole('alert')).toHaveText(notSaved);

  await expect(box(page, '1341')).toHaveValue('1347');
});

test('a stored answer whose reply was lost does not stop the start', async ({ page }) => {
  await givePhoto(page);
  await page.route(/\/readings\/\d+$/, async (route) => {
    // The server stores the answer, and then the connection breaks.
    expect((await route.fetch()).ok()).toBe(true);
    await route.abort();
  });
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await expect(page.getByRole('alert')).toBeVisible();

  await startsAtOnce(page);
});

test('the same text as the saved answer does not stop the start', async ({ page }) => {
  await givePhoto(page);
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await expect(box(page, '1341')).toHaveValue('1347');
  await box(page, '1341').fill('1348');
  await box(page, '1341').fill('1347');

  await startsAtOnce(page);
});
