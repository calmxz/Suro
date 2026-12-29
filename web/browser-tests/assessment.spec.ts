import { expect } from '@playwright/test';
import {
  answerAll,
  answerBox,
  button,
  comeBack,
  isWriting,
  named,
  newName,
  panel,
  quizAll,
  region,
  results,
  secondQuiz,
  send,
  session,
  startAssessment,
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
const hint = 'Your answer said X. That is not correct, because Y.';
const refuse = 'Suro refuses this judge. Cells make energy.';
const fine = 'Cells make energy from food.';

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

test('the panel hides the hints on the objective in work, and shows the ones on other objectives', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [reteach, fine, fine]);
  await secondQuiz(page, reteach);
  const lines = panel(page).locator('.objectives li li');
  const later = comeBack(page).locator('li');
  await expect(lines.filter({ hasText: hint })).toHaveCount(2);
  await expect(later.filter({ hasText: hint })).toHaveCount(2);

  await startAssessment(page);
  await expect(lines.first()).toHaveText('Concept C1 Not yet');
  await expect(later.first()).toHaveText('Concept C1');
  await expect(lines.filter({ hasText: hint })).toContainText(['Concept C3']);
  await expect(later.filter({ hasText: hint })).toContainText(['Concept C3']);

  await send(page, reteach, answerBox(page));
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C2?');
  await expect(lines.first()).toHaveText('Concept C1 Not yet');
  await send(page, fine, answerBox(page));
  await expect(results(page)).toBeVisible();
  await expect(lines.first()).toContainText(hint);
  await expect(later.first()).toContainText(hint);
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

test('while Suro writes one more question the screen says so, and then shows it', async ({
  page,
}) => {
  await quizAll(page, fine, 'Suro writes the final questions slowly. Cells make energy from food.');
  await startAssessment(page);
  await send(page, fine, answerBox(page));
  await send(page, probe, answerBox(page));

  const waiting = region(page, 'Your answers on Objective O1');
  await expect(waiting).toContainText(
    'Suro is writing another question. This page changes when it is done.',
  );
  await expect(waiting).not.toContainText('Suro is reading your answers.');
  await expect(waiting.getByRole('button')).toHaveCount(0);
  await expect(answerBox(page)).toHaveCount(0);

  await expect(tutor(page).last()).toHaveText('New use question 2 on Concept C2?');
  await expect(region(page, 'Final assessment on Concept C2')).toContainText(
    'This is one more question on this idea.',
  );
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li')).toHaveCount(2);
});

test('while Suro writes a question and also reads an answer, the time is the one from which the learner can go on', async ({
  page,
}) => {
  await quizAll(page, fine, 'Suro writes the final questions slowly. Cells make energy from food.');
  await startAssessment(page);
  await send(page, fine, answerBox(page));
  // Suro started to read the last answer 10 minutes after it started to write.
  await page.route(/\/api\/materials\/\d+\/(teaching|assessment\/answers)$/, async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    Object.assign(view.assessment, {
      question: null,
      reading: true,
      needs_question: false,
      writing_lost_at: '2026-01-01T10:25:00Z',
      read_again_at: '2026-01-01T10:35:00Z',
    });
    await route.fulfill({ response, json: view });
  });
  await send(page, probe, answerBox(page));

  const waiting = region(page, 'Your answers on Objective O1');
  await expect(waiting).toContainText('Suro is writing another question.');
  await expect(waiting).toContainText(
    'If Suro is not done by 10:35, you can ask it to read again then.',
  );
  await expect(waiting).not.toContainText('10:25');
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
  await expect(comeBack(page).getByRole('button', { name: 'Try again' })).toHaveCount(2);
  await button(page, 'Start the final assessment').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C3?');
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

test('an answer that arrived although its reply was lost shows once, and the next question opens', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  await page.route('**/assessment/answers', async (route) => {
    await route.fetch();
    await route.abort();
  });

  await send(page, 'My lost answer.', answerBox(page));

  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C2?');
  await expect(answerBox(page)).toHaveValue('');
  await expect(page.getByRole('article', { name: 'You' }).last()).toHaveText('My lost answer.');
  await expect(page.getByRole('article').filter({ hasText: 'My lost answer.' })).toHaveCount(1);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('after the final assessment, a right answer to one new question closes both questions of a procedure', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  for (let n = 0; n < 2; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await button(page, 'Go on').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C3?');
  // The questions on C3, and then the two on the procedure C4.
  await answerAll(page, [fine, reteach, reteach]);
  await expect(results(page).locator('li').last()).toHaveText(`Concept C4 Not yet${hint}`);
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').last()).toHaveText('Concept C4 Explained');
});

test('after the final assessment, a right answer to a new try says when Suro could not check the answer to the open question', async ({
  page,
}) => {
  await quizAll(page);
  await startAssessment(page);
  for (let n = 0; n < 2; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await button(page, 'Go on').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C3?');
  await answerAll(page, [fine, reteach, refuse]);
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').last()).toHaveText(
    'Concept C4 Not yetYour latest answer was right. One question on this concept is still open: \u201cNew why question 1 on Concept C4?\u201dSuro could not check your answer to it. You can ask for a new check in the concept panel.',
  );
  await expect(comeBack(page).getByRole('button', { name: 'Check this again' })).toBeVisible();
});

test('after a right answer to a new try, Suro does not speak of an answer to a question that it never asked', async ({
  page,
}) => {
  await quizAll(page, fine, 'Suro writes no final why question. Cells make energy from food.');
  await startAssessment(page);
  for (const text of [fine, fine]) {
    await send(page, text, answerBox(page));
  }
  await button(page, 'Go on').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C3?');
  for (const text of [fine, reteach]) {
    await send(page, text, answerBox(page));
  }
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').last()).toHaveText(
    'Concept C4 Not yetYour latest answer was right. One question on this concept is still open.Suro has not asked it yet. You can ask for a new check in the concept panel.',
  );
});
