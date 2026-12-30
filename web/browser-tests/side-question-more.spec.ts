import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerBox,
  apiOf,
  breakAnswers,
  button,
  hold,
  isWriting,
  learner,
  newTry,
  openIdea,
  region,
  sendUntilWriting,
  sessions,
  startTeaching,
  toSessions,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// More on "Ask Suro first": see side-question.spec.ts.

const slow = 'Suro writes this slowly.';
const tryQuestion = 'Try 2: a cell has no food for a day. What happens to its energy?';
const longQuestion =
  'Try 2: a runner eats nothing for a whole day, and then runs for one hour in the evening. ' +
  'Her muscles still work at the start of the run, but after some time they get slower and ' +
  'slower. Say where the energy of her muscles comes from at the start, say what changes in her ' +
  'cells during the run, and explain why a small meal one hour before the run would make a ' +
  'difference to it.';

/** The scripted tutor asks the long question in place of its short one. */
async function askLongQuestion(page: Page) {
  await page.route(/\/api\/materials\/\d+\/(teaching|gap\/.+|quiz\/.+)$/, async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replaceAll(tryQuestion, longQuestion);
    await route.fulfill({ response, body });
  });
}

test('at 390 px, an open question of 370 characters shows in full near the box after a side question', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await askLongQuestion(page);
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

  await openIdea(page);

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

test('a side question that the learner asks again after a broken connection gets one reply, and is not taken as the answer', async ({
  page,
}) => {
  await askWithBrokenConnection(page);

  await button(page, 'Ask Suro first').click();

  await expect(tutor(page).last()).toHaveText(
    `This is only about your question. You asked: ${slow}`,
  );
  await expect(learner(page).filter({ hasText: slow })).toHaveCount(1);
  await expect(answerBox(page)).toHaveValue('');
  await expect(region(page, 'New question on Concept C1')).toContainText('Try 2 of 3');
});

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

  await toSessions(page);
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();

  await expect(learner(page).filter({ hasText: slow })).toHaveCount(1);
  await expect(answerBox(page)).toHaveValue(slow);
});

for (const [width, height] of [
  [844, 390],
  [640, 360],
  [375, 667],
] as const) {
  test(`at ${width} x ${height} px, the learner can reach both buttons and read the reply to a side question above a long open question`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height });
    await askLongQuestion(page);
    await newTry(page);
    await answerBox(page).fill('What does fuel mean?');
    await button(page, 'Ask Suro first').click();
    await expect(tutor(page).last()).toContainText('This is only about your question.');
    await expect(answerBox(page)).toHaveValue('');

    for (const name of ['Send', 'Ask Suro first']) {
      await button(page, name).scrollIntoViewIfNeeded();
      // A scroll can stop at a part of a pixel.
      await expect(button(page, name)).toBeInViewport({ ratio: 0.95 });
    }
    await page.screenshot({ path: test.info().outputPath('buttons.png') });
    await tutor(page).last().scrollIntoViewIfNeeded();
    await expect(tutor(page).last()).toBeInViewport({ ratio: 1 });
    await page.screenshot({ path: test.info().outputPath('reply.png') });
  });
}

test('after Suro refused an answer, the same words as a side question leave the box when Suro replies', async ({
  page,
  context,
}) => {
  await newTry(page);
  const other = await context.newPage();
  await other.goto(page.url());
  const words = 'What does fuel mean?';
  await answerBox(other).fill(words);
  const teaching = await sendUntilWriting(page, answerBox(page), slow, 'Ask Suro first');
  await button(other, 'Send').click();
  await expect(other.getByRole('alert')).toHaveText(refusal);
  await isWriting(page, teaching, false);

  await button(other, 'Ask Suro first').click();

  await expect(tutor(other).last()).toHaveText(
    `This is only about your question. You asked: ${words}`,
  );
  await expect(answerBox(other)).toHaveValue('');
});

test('a side question from the keyboard keeps the focus on its button, during the reply and after it', async ({
  page,
}) => {
  await newTry(page);
  await answerBox(page).fill(slow);
  await page.keyboard.press('Tab');
  await page.keyboard.press('Tab');
  await expect(button(page, 'Ask Suro first')).toBeFocused();

  await page.keyboard.press('Space');

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(button(page, 'Ask Suro first')).toBeFocused();
  await expect(button(page, 'Ask Suro first')).toBeDisabled();
  await expect(tutor(page).last()).toContainText('This is only about your question.');
  await expect(button(page, 'Ask Suro first')).toBeEnabled();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(answerBox(page)).toBeFocused();
});
