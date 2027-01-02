import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { giveButton, photo, readable, upload } from './photo-support.ts';
import { button, tutor } from './support.ts';
import { test } from './worker.ts';

// The scripted model reads 7 items on a cyan photo, and the scripted OCR finds none of them.
const doubted = { paper: '#90ffff' };

const questions = (page: Page) => page.getByRole('region', { name: /^Suro is not sure of/ });
const asked = (page: Page) => questions(page).getByRole('group');
const question = (page: Page, read: string) => questions(page).getByRole('group', { name: read });

async function givePhoto(page: Page, look = doubted) {
  await page.goto('/');
  await upload(page).setInputFiles(await photo(page, 'page.jpg', look));
  await giveButton(page).click();
  await expect(button(page, 'Start learning')).toBeVisible();
}

test('the review shows what Suro read, why it asks, and the part of the page', async ({ page }) => {
  await givePhoto(page);

  await expect(questions(page).getByRole('heading').first()).toHaveText(
    'Suro is not sure of 7 readings',
  );
  const first = asked(page).first();
  await expect(first).toContainText('Page 1');
  await expect(first).toContainText(/1341|25/);
  await expect(first).toContainText('did not find it');
  const picture = first.getByRole('img');
  await expect(picture).toBeVisible();
  // As a text, because these tests have no types of the browser.
  const width = () => page.evaluate<number>('document.images[0].naturalWidth');
  await expect.poll(width).toBeGreaterThan(0);
  // Nothing waits, and the learner knows when the questions end.
  await expect(questions(page)).toContainText('You can start learning without');
  await expect(questions(page)).toContainText('after you start');
});

test('five questions show at a time, with the dates and numbers first', async ({ page }) => {
  await givePhoto(page);

  await expect(asked(page)).toHaveCount(5);
  await expect(question(page, '1341')).toBeVisible();
  await expect(question(page, '25')).toBeVisible();
  await expect(questions(page)).toContainText('1 to 5 of 7');
  await button(page, 'Next').click();
  await expect(asked(page)).toHaveCount(2);
  await expect(question(page, 'fleas')).toBeVisible();
  await expect(questions(page)).toContainText('6 to 7 of 7');
  await button(page, 'Previous').click();
  await expect(question(page, '1341')).toBeVisible();
});

test('the learner confirms, types, skips, and changes an answer, also after a reload', async ({
  page,
}) => {
  await givePhoto(page);

  await question(page, '1341').getByLabel('Or type what it says').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await question(page, 'Milan').getByRole('button', { name: 'It says Milan' }).click();
  await expect(question(page, 'Milan')).toContainText('You confirmed this.');
  await question(page, 'Genoa').getByRole('button', { name: 'Skip' }).click();
  await expect(question(page, 'Genoa')).toContainText('You skipped this.');
  // Each one stays in its place.
  await expect(asked(page)).toHaveCount(5);

  await page.reload();
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
});

test('a refused answer keeps the typed text, and says why', async ({ page }) => {
  await givePhoto(page);
  await page.route(/\/readings\/\d+$/, (route) => route.abort());

  await question(page, '1341').getByLabel('Or type what it says').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(question(page, '1341').getByLabel('Or type what it says')).toHaveValue('1347');
});

test('two quick answers both count, and typed text in another question stays', async ({ page }) => {
  await givePhoto(page);

  await question(page, 'Siena').getByLabel('Or type what it says').fill('Sienna');
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await question(page, '25').getByRole('button', { name: 'It says 25' }).click();

  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await expect(question(page, '25')).toContainText('You confirmed this.');
  await expect(question(page, 'Siena').getByLabel('Or type what it says')).toHaveValue('Sienna');
});

test('"Skip all" closes the list, also after a reload, and the learner starts', async ({
  page,
}) => {
  await givePhoto(page);

  await button(page, 'Skip all').click();

  await expect(questions(page)).toHaveCount(0);
  await page.reload();
  await expect(button(page, 'Start learning')).toBeVisible();
  await expect(questions(page)).toHaveCount(0);
  await button(page, 'Start learning').click();
  await expect(tutor(page)).toHaveCount(1);
});

test('a photo with no doubt brings no list, and a start works with open questions', async ({
  page,
}) => {
  await givePhoto(page, readable);
  await expect(questions(page)).toHaveCount(0);

  await givePhoto(page);
  await button(page, 'Start learning').click();
  await expect(tutor(page)).toHaveCount(1);
});
