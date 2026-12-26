import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  comeBack,
  hold,
  isWriting,
  named,
  newName,
  panel,
  results,
  send,
  session,
  startQuiz,
  toSessions,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

test.use({ timezoneId: 'UTC' });

// The judge of the browser server reads the words of the answer: see
// server/tests/browser_server.py. Any other answer is explained.
const probe = 'Suro judges this probe: cells make energy.';
const reteach = 'Suro judges this reteach: cells eat light.';
const refuse = 'Suro refuses this judge. Cells make energy.';
const fine = 'Cells make energy from food.';

function button(page: Page, name: string) {
  return page.getByRole('button', { name, exact: true });
}

function region(page: Page, name: string) {
  return page.getByRole('region', { name, exact: true });
}

/** Takes the quiz of both objectives. The first answer is the one on C1. */
async function quizAll(page: Page, first = fine, material?: string) {
  await startQuiz(page, material);
  await answerAll(page, [first, fine, fine]);
  await button(page, 'I know this. Go to its quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
  for (let n = 0; n < 4; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await expect(region(page, 'The final assessment is next')).toBeVisible();
}

async function startAssessment(page: Page) {
  await button(page, 'Start the final assessment').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C1?');
}

test('the learner takes the final assessment one objective at a time, and the session is complete', async ({
  page,
}) => {
  const name = newName();
  await quizAll(page, probe, named(name));
  const next = region(page, 'The final assessment is next');
  await expect(next).toContainText(
    'You had every quiz. The final assessment asks new questions on each idea, one objective at a time. You choose the day.',
  );
  await expect(next).toContainText(
    'Still open: Concept C1. It is better to work on this first, but you can start now.',
  );

  await startAssessment(page);
  await expect(region(page, 'Final assessment on Concept C1')).toContainText(
    'You can stop here. Suro keeps your answers.',
  );
  await expect(results(page)).toHaveCount(0);
  await send(page, fine, answerBox(page));
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C2?');
  // No verdict shows before the end of the objective.
  await expect(panel(page).locator('ul li').first()).toContainText('Concept C1 Not yet');
  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    'Concept C2 Explained',
  ]);
  await expect(region(page, 'The final assessment goes on')).toContainText(
    'The next questions are on “Objective O2”.',
  );
  await expect(answerBox(page)).toHaveCount(0);

  // The learner goes on another day.
  await page.reload();
  await button(page, 'Go on').click();
  for (const asked of ['use question 1 on Concept C3', 'use question 1 on Concept C4']) {
    await expect(tutor(page).last()).toHaveText(`New ${asked}?`);
    await send(page, fine, answerBox(page));
  }
  await expect(tutor(page).last()).toHaveText('New why question 1 on Concept C4?');
  await send(page, fine, answerBox(page));

  await expect(region(page, 'This session is complete')).toContainText('You explained 4 of 4.');
  await expect(page.locator('main')).not.toContainText(/%|score|\bgaps?\b|master/i);
  await toSessions(page);
  await expect(session(page, name)).toContainText('Complete.');
});

test('a close answer brings one more question, and an open idea shows by its name in the result', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  await send(page, probe, answerBox(page));
  await send(page, reteach, answerBox(page));

  await expect(tutor(page).last()).toHaveText('New use question 2 on Concept C1?');
  await expect(region(page, 'Final assessment on Concept C1')).toContainText(
    'This is one more question on this idea.',
  );
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    'Concept C2 Not yetYour answer said X. That is not correct, because Y.',
  ]);
  await button(page, 'Go on').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C3?');
  for (let n = 0; n < 3; n += 1) {
    await send(page, fine, answerBox(page));
  }

  const over = region(page, 'The final assessment is over');
  await expect(over).toContainText('You explained 3 of 4.');
  await expect(over).toContainText('Still open: Concept C2.');
});

test('while Suro reads the last answer the screen says so, and then shows the results', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  await send(page, fine, answerBox(page));
  await send(page, 'Suro judges this slowly. Cells make energy.', answerBox(page));

  await expect(page.getByText('Suro is reading your answers.')).toBeVisible();
  await expect(answerBox(page)).toHaveCount(0);
  await expect(results(page).locator('li')).toHaveCount(2);
});

test('an answer whose reading broke off shows "Read again", and after it the results', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  await send(page, 'Suro breaks this judge. Cells make energy.', answerBox(page));
  await send(page, fine, answerBox(page));

  await expect(page.getByText('Suro could not read 1 of your answers.')).toBeVisible();
  await button(page, 'Read again').click();

  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('two answers that Suro could not check make the idea unavailable, and "Try again" asks a new question', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  await answerAll(page, [refuse, fine, refuse]);
  await expect(results(page).locator('li').first()).toContainText('Concept C1 Unavailable');

  await comeBack(page).getByRole('button', { name: 'Try again' }).click();

  await expect(tutor(page).last()).toHaveText('New use question 3 on Concept C1?');
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
});

test('when Suro cannot write the questions of an objective, the reason shows and the next one can go on', async ({
  page,
}) => {
  await quizAll(page, fine, 'Suro refuses the final questions. Cells make energy from food.');

  await button(page, 'Start the final assessment').click();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro cannot write new questions on this now. You can try each idea again in the concept panel.',
  );
  await expect(panel(page).locator('ul li').first()).toContainText('Concept C1 Unavailable');
  await expect(region(page, 'The final assessment is next')).toBeVisible();
  await expect(comeBack(page).getByRole('button', { name: 'Try again' })).toHaveCount(2);
});

test('a start whose connection breaks shows the first question once Suro wrote it', async ({
  page,
}) => {
  await quizAll(page, fine, 'Suro writes the final questions slowly. Cells make energy from food.');
  await page.route('**/assessment/start', async (route) => {
    const teaching = route.request().url().replace('/assessment/start', '/teaching');
    void route.fetch().catch(() => null);
    await isWriting(page, teaching, true);
    await route.abort();
  });

  await button(page, 'Start the final assessment').click();

  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C1?');
  await expect(answerBox(page)).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('two quick clicks on the start send one request', async ({ page }) => {
  await quizAll(page);
  let requests = 0;
  page.on('request', (request) => {
    requests += request.url().endsWith('/assessment/start') ? 1 : 0;
  });

  await button(page, 'Start the final assessment').dblclick();

  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C1?');
  expect(requests).toBe(1);
});

test('an answer that Suro refuses stays in the box, and a lost one is sent again and saved once', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  await page.route('**/assessment/answers', (route) => route.abort());
  await send(page, 'My lost answer.', answerBox(page));
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(answerBox(page)).toHaveValue('My lost answer.');
  await page.unroute('**/assessment/answers');

  const held = await hold(page, '**/assessment/answers');
  await button(page, 'Send').click();
  await (await held()).continue();

  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C2?');
  await expect(answerBox(page)).toHaveValue('');
  await expect(page.getByRole('article', { name: 'You' }).last()).toHaveText('My lost answer.');
});
