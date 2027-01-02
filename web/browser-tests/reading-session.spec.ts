import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { readable } from './photo-support.ts';
import { answerSlowly, box, givePhoto, question, questions } from './reading-support.ts';
import {
  answerAll,
  answerBox,
  button,
  messageBox,
  send,
  sendUntilWriting,
  startTeaching,
  strong,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

const open = (page: Page) => button(page, 'Check readings');
const back = (page: Page) => button(page, 'Back to the session');
const fine = 'Cells make energy from food.';

async function startPhoto(page: Page) {
  await givePhoto(page);
  await button(page, 'Start learning').click();
  await expect(tutor(page)).toHaveCount(1);
  await expect(messageBox(page)).toBeVisible();
}

test('the learner types, confirms, skips, and changes an answer during the session', async ({
  page,
}) => {
  await startPhoto(page);
  await open(page).click();
  await expect(questions(page)).toContainText('from the next objective on');

  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await question(page, 'Milan').getByRole('button', { name: 'It says Milan' }).click();
  await expect(question(page, 'Milan')).toContainText('You confirmed this.');
  await question(page, 'Genoa').getByRole('button', { name: 'Skip' }).click();
  await expect(question(page, 'Genoa')).toContainText('You skipped this.');
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');

  await back(page).click();
  await expect(questions(page)).toHaveCount(0);
  await expect(tutor(page)).toHaveCount(1);
  await page.reload();
  await open(page).click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
});

test('the learner can answer after "Skip all" at the review', async ({ page }) => {
  await givePhoto(page);
  await button(page, 'Skip all').click();
  await expect(page.locator('.readings-closed')).not.toContainText('until you start');
  await button(page, 'Start learning').click();
  await expect(tutor(page)).toHaveCount(1);

  await open(page).click();
  const again = button(page, 'Show them again');
  await expect(again.or(question(page, '1341'))).toBeVisible();
  if (await again.isVisible()) {
    await again.click();
  }
  await question(page, '1341')
    .getByRole('button', { name: /It says|Change/ })
    .first()
    .click();
  await expect(question(page, '1341')).toBeVisible();
});

test('a message that is not sent, and a typed reading that is not saved, both stay', async ({
  page,
}) => {
  await startPhoto(page);
  await messageBox(page).fill('My half message');
  await open(page).click();
  await box(page, '1341').fill('1347');
  await back(page).click();
  await expect(messageBox(page)).toHaveValue('My half message');
  await open(page).click();
  await expect(box(page, '1341')).toHaveValue('1347');
});

test('an answer while Suro writes is saved, and the reply still comes', async ({ page }) => {
  await startPhoto(page);
  await sendUntilWriting(page, messageBox(page), 'Suro writes this slowly.');
  await open(page).click();
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
  await back(page).click();
  await expect(tutor(page).last()).toContainText('You wrote: Suro writes this slowly.');
  await expect(button(page, 'Send')).toBeEnabled();
});

test('an answer during a quiz leaves the quiz and its typed text as they are', async ({ page }) => {
  await startPhoto(page);
  await send(page, strong);
  await send(page, strong);
  await button(page, 'Start the quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
  await answerBox(page).fill('Half an answer');
  await open(page).click();
  await question(page, '25').getByRole('button', { name: 'It says 25' }).click();
  await expect(question(page, '25')).toContainText('You confirmed this.');
  await back(page).click();
  await expect(answerBox(page)).toHaveValue('Half an answer');
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
});

test('on the last objective, the screen does not promise a next one', async ({ page }) => {
  await startPhoto(page);
  await send(page, strong);
  await send(page, strong);
  await button(page, 'Start the quiz').click();
  await answerAll(page, [fine, fine, fine]);
  await button(page, 'I know this. Go to its quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');

  await open(page).click();

  await expect(question(page, '1341')).toBeVisible();
  await expect(questions(page)).not.toContainText('from the next objective on');
});

test('a refused answer says why during the session, and keeps the text', async ({ page }) => {
  await startPhoto(page);
  await open(page).click();
  await page.route(/\/readings\/\d+$/, (route) => route.abort());
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(box(page, '1341')).toHaveValue('1347');
});

test('an answer on its way is saved when the learner goes back at once', async ({ page }) => {
  await startPhoto(page);
  await open(page).click();
  await answerSlowly(page);
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();
  await back(page).click();
  await open(page).click();
  await expect(question(page, '1341')).toContainText('You confirmed this.');
});

test('a session with no question on a reading has no button for it', async ({ page }) => {
  await startTeaching(page);
  await expect(open(page)).toHaveCount(0);
  await givePhoto(page, readable);
  await button(page, 'Start learning').click();
  await expect(tutor(page)).toHaveCount(1);
  await expect(open(page)).toHaveCount(0);
});

test('the review no longer says that the questions close at the start', async ({ page }) => {
  await givePhoto(page);
  await expect(questions(page)).toContainText('You can start learning without');
  await expect(questions(page)).not.toContainText('after you start');
});
