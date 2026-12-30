import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  apiOf,
  breakAnswers,
  button,
  comeBack,
  isWriting,
  learner,
  quizAll,
  region,
  results,
  send,
  startAssessment,
  startQuiz,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// "Ask Suro first": a question of the learner while the question of a new try is open. The tutor
// of the browser server repeats it: see server/tests/browser_server.py.

const wrong = 'Suro judges this reteach. Cells eat light.';
const fine = 'Cells make energy from food.';
const side = 'What does fuel mean?';
const replyTo = (text: string) => `This is only about your question. You asked: ${text}`;
const tryQuestion = 'Try 2: a cell has no food for a day. What happens to its energy?';
const everything = 'Everything that you send here counts as your answer.';

function open(page: Page) {
  return region(page, 'New question on Concept C1');
}

/** Gets the question of the second try on C1. */
async function newTry(page: Page) {
  await startQuiz(page);
  await answerAll(page, [wrong, fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText(tryQuestion);
}

async function askFirst(page: Page, text: string) {
  await answerBox(page).fill(text);
  await button(page, 'Ask Suro first').click();
}

/** Asks, and waits until the server writes. It gives the teaching's URL. */
async function askUntilWriting(page: Page, text: string): Promise<string> {
  const request = page.waitForRequest('**/gap/ask');
  await askFirst(page, text);
  const teaching = (await request).url().replace(/\/gap\/ask$/, '/teaching');
  await isWriting(page, teaching, true);
  return teaching;
}

for (const width of [390, 1280]) {
  test(`at ${width} px, side questions get replies, the open question stays readable near the box, and Enter then sends the answer to the same try`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 844 });
    await newTry(page);
    await expect(page.getByText('“Send” counts as your answer.')).toBeVisible();

    for (const text of [side, 'And what is energy?']) {
      await askFirst(page, text);
      await expect(tutor(page).last()).toHaveText(replyTo(text));
      await expect(learner(page).last()).toHaveText(text);
      await expect(answerBox(page)).toHaveValue('');
      await expect(open(page)).toContainText('Try 2 of 3');
      await expect(open(page).getByText(tryQuestion)).toBeInViewport({ ratio: 1 });
      await expect(tutor(page).last()).toBeInViewport();
    }
    await answerBox(page).fill(fine);
    await answerBox(page).press('Enter');

    await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
  });
}

test('the open question shows near the box only when it is not the last message', async ({
  page,
}) => {
  await newTry(page);
  await expect(open(page).getByText(tryQuestion)).toHaveCount(0);

  await askFirst(page, side);
  await expect(open(page).getByText(tryQuestion)).toBeVisible();
  await page.reload();

  await expect(open(page).getByText(tryQuestion)).toBeVisible();
  await expect(tutor(page).last()).toHaveText(replyTo(side));
  await button(page, 'Come back to this later').click();
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await expect(tutor(page).last()).toHaveText(tryQuestion);
  await expect(open(page).getByText(tryQuestion)).toHaveCount(0);
  await expect(tutor(page).filter({ hasText: replyTo(side) })).toHaveCount(1);
});

test('after a failed reply to a side question, the screen says so, the question stays open, and the text stays in the box', async ({
  page,
}) => {
  const breaks = 'Suro breaks this reply.';
  await newTry(page);

  await askFirst(page, breaks);

  await expect(page.getByRole('alert')).toHaveText(
    "Suro's reply broke off. Ask it again with “Ask Suro first”.",
  );
  await expect(open(page)).toContainText('Try 2 of 3');
  await expect(answerBox(page)).toHaveValue(breaks);
  // The same after a reload, which loses the text of the page.
  await page.reload();
  await expect(page.getByRole('alert')).toContainText("Suro's reply broke off.");
  await expect(answerBox(page)).toHaveValue(breaks);
});

test('a side question shows once after a reload while Suro replies, and the box is then free for the answer', async ({
  page,
}) => {
  const slow = 'Suro writes this slowly.';
  await newTry(page);
  await askUntilWriting(page, slow);

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(open(page).getByText(tryQuestion)).toBeVisible();
  await expect(tutor(page).last()).toHaveText(replyTo(slow));
  await expect(learner(page).filter({ hasText: slow })).toHaveCount(1);
  await expect(answerBox(page)).toHaveValue('');
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
});

test('the words of a side question whose reply failed can still be the answer, after a reload too', async ({
  page,
}) => {
  const both = 'Suro breaks this reply. Cells make energy from food.';
  await newTry(page);
  await askFirst(page, both);
  await expect(page.getByRole('alert')).toBeVisible();
  await page.reload();
  await expect(answerBox(page)).toHaveValue(both);

  await button(page, 'Send').click();

  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
});

test('a side question that the learner asks again after a broken connection gets one reply, and is not taken as the answer', async ({
  page,
}) => {
  const slow = 'Suro writes this slowly.';
  await newTry(page);
  const api = await apiOf(page);
  await expect(answerBox(page)).toBeVisible();
  await breakAnswers(page, '**/gap/ask');
  await page.route('**/teaching', (route) => route.abort());
  await askFirst(page, slow);
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.unroute('**/gap/ask');
  await isWriting(page, `${api}/teaching`, true);

  await button(page, 'Ask Suro first').click();

  await expect(tutor(page).last()).toHaveText(replyTo(slow));
  await expect(learner(page).filter({ hasText: slow })).toHaveCount(1);
  await expect(answerBox(page)).toHaveValue('');
  await expect(open(page)).toContainText('Try 2 of 3');
});

test('an answer from a second tab during a reply is refused with its text kept, and counts after the reply', async ({
  page,
  context,
}) => {
  await newTry(page);
  const other = await context.newPage();
  await other.goto(page.url());
  await answerBox(other).fill(fine);
  const teaching = await askUntilWriting(page, 'Suro writes this slowly.');

  await button(other, 'Send').click();

  await expect(other.getByRole('alert')).toHaveText(
    'Suro is still writing a reply. Wait until it is done, then send your answer.',
  );
  await expect(answerBox(other)).toHaveValue(fine);
  await isWriting(page, teaching, false);
  await expect(tutor(page).last()).toHaveText(replyTo('Suro writes this slowly.'));
  await button(other, 'Send').click();
  await expect(results(other).locator('li').first()).toHaveText('Concept C1 Explained');

  // The first tab still shows the question that has its answer now.
  await askFirst(page, side);
  await expect(page.getByRole('alert')).toHaveText('Suro has no open question of a new try.');
  await expect(learner(page).filter({ hasText: side })).toHaveCount(0);
});

test('the quiz and the final assessment say that everything counts as the answer, and offer no side question', async ({
  page,
}) => {
  await startQuiz(page);
  await expect(page.getByText(everything)).toBeVisible();
  await expect(button(page, 'Ask Suro first')).toHaveCount(0);

  await quizAll(page);
  await expect(page.getByText(everything)).toHaveCount(0);
  await startAssessment(page);

  await expect(page.getByText(everything)).toBeVisible();
  await expect(button(page, 'Ask Suro first')).toHaveCount(0);
});
