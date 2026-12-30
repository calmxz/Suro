import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  apiOf,
  breakAnswers,
  button,
  hold,
  isWriting,
  learner,
  region,
  startQuiz,
  startTeaching,
  tutor,
  unclearBox,
} from './support.ts';
import { test } from './worker.ts';

// More on "Ask Suro first": see side-question.spec.ts.

const wrong = 'Suro judges this reteach. Cells eat light.';
const fine = 'Cells make energy from food.';
const slow = 'Suro writes this slowly.';
const tryQuestion = 'Try 2: a cell has no food for a day. What happens to its energy?';
const longQuestion =
  'Try 2: a runner eats nothing for a whole day, and then runs for one hour in the evening. ' +
  'Her muscles still work at the start of the run, but after some time they get slower and ' +
  'slower. Say where the energy of her muscles comes from at the start, say what changes in her ' +
  'cells during the run, and explain why a small meal one hour before the run would make a ' +
  'difference to it.';

/** Goes to the box for what is unclear about C1. */
async function atUnclear(page: Page) {
  await startQuiz(page);
  await answerAll(page, [wrong, fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  await expect(unclearBox(page)).toBeVisible();
}

/** Gets the question of the second try on C1. */
async function newTry(page: Page) {
  await atUnclear(page);
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2');
}

test('at 390 px, an open question of 370 characters shows in full near the box after a side question', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route(/\/api\/materials\/\d+\/(teaching|gap\/.+|quiz\/.+)$/, async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replaceAll(tryQuestion, longQuestion);
    await route.fulfill({ response, body });
  });
  await newTry(page);
  await answerBox(page).fill('What does fuel mean?');
  await button(page, 'Ask Suro first').click();
  await expect(tutor(page).last()).toContainText('This is only about your question.');
  await expect(answerBox(page)).toHaveValue('');

  const question = region(page, 'New question on Concept C1').getByText(longQuestion);
  await expect(question).toBeVisible();
  // As a string, because the tests have no types of the page.
  const heightOf = (of: string) => page.evaluate<number>(`document.querySelector('.teaching ${of}`);
  const visible = await heightOf(".open-question').clientHeight");
  const full = await heightOf(".open-question').scrollHeight");
  const log = await heightOf(".log').clientHeight");
  // For the report of a failure.
  const sizes = `${longQuestion.length} characters: visible ${visible}, full ${full}, conversation ${log}`;
  await page.screenshot({ path: test.info().outputPath('long-question.png') });
  expect(full, sizes).toBeLessThanOrEqual(visible);
});

test('the normal teaching and the box for what is unclear offer no side question', async ({
  page,
}) => {
  await startTeaching(page);
  await expect(button(page, 'Send')).toBeVisible();
  await expect(button(page, 'Ask Suro first')).toHaveCount(0);

  await atUnclear(page);

  await expect(button(page, 'Send')).toBeVisible();
  await expect(button(page, 'Ask Suro first')).toHaveCount(0);
});

/**
 * Asks a side question whose connection breaks, and waits until the screen gives up on it, while
 * Suro still writes the reply. It gives the address of the teaching.
 */
async function askWithBrokenConnection(page: Page): Promise<string> {
  await newTry(page);
  const teaching = `${await apiOf(page)}/teaching`;
  await expect(answerBox(page)).toBeVisible();
  await breakAnswers(page, '**/gap/ask');
  await page.route('**/teaching', (route) => route.abort());
  await answerBox(page).fill(slow);
  await button(page, 'Ask Suro first').click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.unroute('**/gap/ask');
  await isWriting(page, teaching, true);
  return teaching;
}

const refusal = 'Suro is still writing a reply. Wait until it is done, then send your answer.';

test('an answer with the words of a side question that Suro still replies to keeps its text when Suro refuses it, also when the reply is saved before the next view', async ({
  page,
}) => {
  const teaching = await askWithBrokenConnection(page);
  const view = await hold(page, '**/teaching');

  await button(page, 'Send').click();
  await expect(page.getByRole('alert')).toHaveText(refusal);
  const held = await view();
  await expect(answerBox(page)).toHaveValue(slow);
  await isWriting(page, teaching, false);
  await held.continue();

  await expect(learner(page).filter({ hasText: slow })).toHaveCount(1);
  await expect(page.getByRole('alert')).toHaveText(refusal);
  await expect(answerBox(page)).toHaveValue(slow);
});

test('a refused answer with the words of a side question is still in the box after the learner went to the sessions and back', async ({
  page,
}) => {
  const teaching = await askWithBrokenConnection(page);
  await button(page, 'Send').click();
  await expect(page.getByRole('alert')).toHaveText(refusal);
  await expect(answerBox(page)).toHaveValue(slow);
  await isWriting(page, teaching, false);

  await button(page, 'Your sessions').click();
  await region(page, 'Your sessions').getByRole('button', { name: 'Open' }).first().click();

  await expect(learner(page).filter({ hasText: slow })).toHaveCount(1);
  await expect(answerBox(page)).toHaveValue(slow);
});
