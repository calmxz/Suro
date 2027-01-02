import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { photo } from './photo-support.ts';
import { answerSlowly, box, confirm, givePhoto, question, questions } from './reading-support.ts';
import { button, sessions, toSessions } from './support.ts';
import { test } from './worker.ts';

const focused = async (page: Page) =>
  page.evaluate<string>(`(() => {
    const now = document.activeElement;
    const group = now?.closest('.reading');
    return now === document.body ? 'nothing' : (group ? 'question: ' + group.querySelector('[id]').textContent : now.textContent);
  })()`);

test('the keyboard stays at the question after an answer', async ({ page }) => {
  await givePhoto(page);
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).focus();
  await page.keyboard.press('Enter');
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  expect(await focused(page)).toContain('1341');
});

test('the keyboard stays at the question after "Change"', async ({ page }) => {
  await givePhoto(page);
  await question(page, '1341').getByRole('button', { name: 'Skip' }).click();
  await question(page, '1341').getByRole('button', { name: 'Change' }).focus();
  await page.keyboard.press('Enter');
  await expect(box(page, '1341')).toBeVisible();
  expect(await focused(page)).toContain('1341');
});

test('the keyboard keeps a place after "Next" and after "Skip all"', async ({ page }) => {
  await givePhoto(page);
  await button(page, 'Next').focus();
  await page.keyboard.press('Enter');
  await expect(question(page, 'fleas')).toBeVisible();
  expect.soft(await focused(page), 'after Next').not.toBe('nothing');
  await button(page, 'Skip all').focus();
  await page.keyboard.press('Enter');
  await expect(questions(page)).toHaveCount(0);
  expect.soft(await focused(page), 'after Skip all').not.toBe('nothing');
});

test('questions that the learner skipped one by one can still change after a reload', async ({
  page,
}) => {
  await givePhoto(page);
  for (const read of ['1341', '25', 'Milan', 'Genoa', 'Siena']) {
    await question(page, read).getByRole('button', { name: 'Skip' }).click();
    await expect(question(page, read)).toContainText('You skipped this.');
  }
  await button(page, 'Next').click();
  for (const read of ['fleas', 'rats']) {
    await question(page, read).getByRole('button', { name: 'It says' }).click();
    await expect(question(page, read)).toContainText('You confirmed this.');
  }
  await page.reload();
  await expect(button(page, 'Start learning')).toBeVisible();
  await expect(questions(page)).toBeVisible();
});

test('"Skip all" is gone when no question is open', async ({ page }) => {
  await givePhoto(page);
  await confirm(page, ['1341', '25', 'Milan', 'Genoa', 'Siena']);
  await button(page, 'Next').click();
  await confirm(page, ['fleas', 'rats']);
  await expect(questions(page).getByRole('heading').first()).toContainText('You checked');
  await expect(button(page, 'Skip all')).toHaveCount(0);
});

test('typed text that is not saved stays when the learner leaves and comes back', async ({
  page,
}) => {
  await givePhoto(page);
  await box(page, '1341').fill('1347');
  await page.locator('.ask textarea').fill('Leave out the rats.');
  await toSessions(page);
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
  await expect(button(page, 'Start learning')).toBeVisible();
  // The text of the other box of the review stays.
  await expect(page.locator('.ask textarea')).toHaveValue('Leave out the rats.');
  await expect(box(page, '1341')).toHaveValue('1347');
});

test('a start right after an answer waits for it', async ({ page }) => {
  await givePhoto(page);
  const order: Array<string> = [];
  page.on('requestfinished', (request) => {
    if (/readings\/\d+$|teaching\/start$/.test(request.url()) && request.method() === 'POST') {
      order.push(request.url().includes('readings') ? 'answer' : 'start');
    }
  });
  await answerSlowly(page);
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await button(page, 'Start learning').click();
  await expect(page.getByRole('article', { name: 'Suro' })).toHaveCount(1);
  expect(order[0]).toBe('answer');
});

test('text typed after "Save" stays in the box of "Change"', async ({ page }) => {
  await givePhoto(page);
  await answerSlowly(page);
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await box(page, '1341').fill('1348');
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await expect(box(page, '1341')).toHaveValue('1348');
});

test('an empty text says what to do', async ({ page }) => {
  await givePhoto(page);
  await box(page, '1341').fill('   ');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('alert')).toHaveText('Type what the page says first.');
});

test('a whole page is wide enough to read', async ({ page }) => {
  await givePhoto(page);
  const whole = await photo(page, 'whole.jpg', { paper: '#ffffff', width: 1500, height: 2000 });
  await page.route('**/picture', async (route) => {
    await route.fulfill({ contentType: 'image/jpeg', body: whole.buffer });
  });
  await page.reload();
  const picture = question(page, '1341').getByRole('img');
  // The card is 666 pixels wide inside, and the page 1500.
  await expect.poll(async () => (await picture.boundingBox())?.width).toBeGreaterThan(600);
});

test('the learner can open the whole page from a question', async ({ page }) => {
  await givePhoto(page);
  const link = question(page, '1341').getByRole('link', { name: 'See the whole page' });
  await expect(link).toHaveAttribute('href', /\/picture\?whole=true$/);
  await expect(link).toHaveAttribute('target', '_blank');
});
