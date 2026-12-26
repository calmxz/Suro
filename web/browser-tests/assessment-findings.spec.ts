import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerBox,
  button,
  apiOf,
  comeBack,
  giveMaterial,
  messageBox,
  panel,
  quizAll,
  results,
  send,
  startAssessment,
  startQuiz,
  strong,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// Claims about faults of the final assessment. Each test states the correct behavior.

const probe = 'Suro judges this probe: cells make energy.';
const reteach = 'Suro judges this reteach: cells eat light.';
const refuse = 'Suro refuses this judge. Cells make energy.';
const breaks = 'Suro breaks this judge. Cells make energy.';
const fine = 'Cells make energy from food.';

/** Takes the quiz of both objectives, and starts the final assessment. */
async function intoAssessment(page: Page, first: string) {
  await quizAll(page, first);
  await startAssessment(page);
}

test('an answer to a new try that Suro could not read can be read again after the final assessment started', async ({
  page,
}) => {
  await intoAssessment(page, probe);
  await send(page, reteach, answerBox(page));
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toContainText('Concept C1 Not yet');
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2: a cell has no food for a day.');
  await send(page, breaks, answerBox(page));
  await expect(button(page, 'Read again')).toBeVisible();

  await button(page, 'Come back to this later').click();

  await expect(page.getByRole('region', { name: 'The final assessment goes on' })).toBeVisible();
  const url = `${await apiOf(page)}/teaching`;
  expect(await (await page.request.get(url)).text()).toContain('"unread":1');
  await expect(page.getByRole('region', { name: 'The final assessment goes on' })).toBeVisible();
  await expect(comeBack(page)).toContainText('Concept C1');
  // One of the two gives the learner a way to the saved answer.
  await expect(
    button(page, 'Read again').or(comeBack(page).getByRole('button')).first(),
  ).toBeVisible();
});

test('the screen says that Suro could not check an answer of the final assessment', async ({
  page,
}) => {
  await intoAssessment(page, fine);
  const read: Array<string> = [];
  const look = async () => read.push(await page.locator('body').innerText());
  await send(page, refuse, answerBox(page));
  await look();
  await send(page, fine, answerBox(page));
  await expect(tutor(page).last()).toHaveText('New use question 2 on Concept C1?');
  await look();
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
  await expect(panel(page)).toBeVisible();
  await look();

  expect(read.join('\n')).toMatch(/(could not|cannot|can't|couldn't) (check|read)/i);
});

const hint = 'Your answer said what cells make. It did not say from what.';

/** Takes the quiz of both objectives with these answers: three on O1, and then four on O2. */
async function quizBoth(page: Page, answers: Array<string>) {
  await startQuiz(page);
  for (const [n, text] of answers.entries()) {
    if (n === 3) {
      await button(page, 'I know this. Go to its quiz').click();
      await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
    }
    await send(page, text, answerBox(page));
  }
  await expect(page.getByRole('region', { name: 'The final assessment is next' })).toBeVisible();
}

/** Answers the questions of the final assessment on O1, and waits for its results. */
async function assessFirst(page: Page) {
  await startAssessment(page);
  await send(page, fine, answerBox(page));
  await send(page, fine, answerBox(page));
  await expect(page.getByRole('region', { name: 'The final assessment goes on' })).toBeVisible();
}

test('between two objectives of the final assessment, the conversation shows the verdict on a new try', async ({
  page,
}) => {
  await quizBoth(page, [fine, fine, fine, probe, fine, fine, fine]);
  await assessFirst(page);
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2: a cell has no food for a day.');
  await send(page, fine, answerBox(page));

  await expect(panel(page).locator('.objectives')).toContainText('Concept C3 Explained');
  await expect(page.getByRole('main')).toContainText('Concept C3 Explained');
});

test('between two objectives of the final assessment, the conversation shows the hint on a new question', async ({
  page,
}) => {
  await quizBoth(page, [fine, fine, fine, refuse, fine, fine, fine]);
  await assessFirst(page);
  await comeBack(page).getByRole('button', { name: 'Get a new question' }).click();
  await expect(tutor(page).last()).toContainText('In other words');
  await send(page, probe, answerBox(page));

  await expect(panel(page).locator('.objectives')).toContainText(hint);
  await expect(page.getByRole('main')).toContainText(hint);
});

test('between two objectives of the final assessment, the conversation shows the verdicts of the quiz after "Try again"', async ({
  page,
}) => {
  await startQuiz(page, 'Suro refuses to explain C3. Cells make energy from food.');
  for (let n = 0; n < 3; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await button(page, 'Go on').click();
  await expect(messageBox(page)).toBeEnabled();
  await send(page, strong);
  await button(page, 'Start the quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C4?');
  await send(page, fine, answerBox(page));
  await send(page, fine, answerBox(page));
  await assessFirst(page);
  await comeBack(page).getByRole('button', { name: 'Try again' }).click();
  await expect(tutor(page).last()).toContainText('Now Suro can explain it');
  await send(page, strong);
  await button(page, 'Start the quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
  await send(page, probe, answerBox(page));
  await send(page, fine, answerBox(page));

  await expect(panel(page).locator('.objectives')).toContainText(hint);
  await expect(page.getByRole('main')).toContainText(hint);
});

test('before the final assessment, the button for a new question has its reason', async ({
  page,
}) => {
  await giveMaterial(page);
  const second = page.getByRole('listitem').filter({ hasText: 'Objective O2' });
  await second.getByRole('button', { name: 'Remove' }).click();
  await button(page, 'Start learning').click();
  await expect(messageBox(page)).toBeEnabled();
  await send(page, strong);
  await send(page, strong);
  await button(page, 'Start the quiz').click();
  for (const text of [refuse, fine, fine]) {
    await send(page, text, answerBox(page));
  }

  const next = page.getByRole('region', { name: 'The final assessment is next' });
  await expect(
    next.getByRole('button', { name: 'Get a new question on Concept C1' }),
  ).toBeVisible();
  await expect(next).toContainText('Suro could not check your answer');
});

test('before the final assessment, the screen says where each open idea without a button is', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await quizBoth(page, [probe, fine, fine, probe, fine, probe, fine]);

  const next = page.getByRole('region', { name: 'The final assessment is next' });
  await expect(next).toContainText('Still open: Concept C1, Concept C3, and Concept C4.');
  await expect(next.getByRole('button')).toHaveText([
    'Work on Concept C3 now',
    'Start the final assessment',
  ]);
  await expect(next).toContainText('Come back to these');
});
