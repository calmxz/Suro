import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerBox,
  button,
  comeBack,
  named,
  newName,
  panel,
  quizAll,
  results,
  send,
  session,
  startAssessment,
  toSessions,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// The judge of the browser server reads the words of the answer: see
// server/tests/browser_server.py. Any other answer is explained.
const reteach = 'Suro judges this reteach: cells eat light.';
const refuse = 'Suro refuses this judge. Cells make energy.';
const fine = 'Cells make energy from food.';

function region(page: Page, name: string) {
  return page.getByRole('region', { name, exact: true });
}

/** Takes every quiz and the whole final assessment, with this first answer in the assessment. */
async function assessAll(page: Page, first: string, material?: string) {
  await quizAll(page, fine, material);
  await startAssessment(page);
  await send(page, first, answerBox(page));
  await send(page, fine, answerBox(page));
  await button(page, 'Go on').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C3?');
  for (let n = 0; n < 3; n += 1) {
    await send(page, fine, answerBox(page));
  }
}

/** The concept in the list of the objectives, such as C1. */
function line(page: Page, name: string) {
  return panel(page)
    .locator('.objectives li li')
    .filter({ hasText: `Concept ${name}` });
}

test('the learner closes the last open idea of the final assessment, and the session is complete', async ({
  page,
}) => {
  await assessAll(page, reteach);
  await expect(region(page, 'The final assessment is over')).toContainText(
    'Still open: Concept C1.',
  );

  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2: a cell has no food for a day.');
  await send(page, fine, answerBox(page));

  await expect(region(page, 'This session is complete')).toContainText('You explained 4 of 4.');
  await expect(page.locator('main')).not.toContainText(/%|score|\bgaps?\b|master/i);
});

test('in a complete session, a new check that leaves an open idea makes the session in progress again', async ({
  page,
}) => {
  const name = newName();
  await assessAll(page, fine, named(name));
  const complete = region(page, 'This session is complete');
  await expect(complete).toContainText('ask for a new check of an idea in the concept panel');
  await expect(panel(page).getByRole('button', { name: 'Check this again' })).toHaveCount(4);

  await line(page, 'C1').getByRole('button', { name: 'Check this again' }).click();
  await expect(region(page, 'New check on Concept C1')).toBeVisible();
  await expect(tutor(page).last()).toHaveText('New use question 3 on Concept C1?');
  await expect(panel(page).getByRole('button', { name: 'Check this again' })).toHaveCount(0);
  // The check goes on after the learner comes back.
  await page.reload();
  await send(page, reteach, answerBox(page));

  await expect(results(page).locator('li').first()).toContainText('Concept C1 Not yet');
  await expect(region(page, 'The final assessment is over')).toContainText(
    'Still open: Concept C1.',
  );
  await toSessions(page);
  await expect(session(page, name)).not.toContainText('Complete.');
});

test('two quick clicks on a new check send one request', async ({ page }) => {
  await assessAll(page, fine);
  let requests = 0;
  page.on('request', (request) => {
    requests += request.url().endsWith('/assessment/check') ? 1 : 0;
  });

  await line(page, 'C2').getByRole('button', { name: 'Check this again' }).dblclick();

  await expect(tutor(page).last()).toHaveText('New use question 3 on Concept C2?');
  expect(requests).toBe(1);
});

test('a new check whose connection breaks shows its question once Suro wrote it', async ({
  page,
}) => {
  await assessAll(page, fine);
  await page.route('**/assessment/check', async (route) => {
    await route.fetch();
    await route.abort();
  });

  await line(page, 'C1').getByRole('button', { name: 'Check this again' }).click();

  await expect(tutor(page).last()).toHaveText('New use question 3 on Concept C1?');
  await expect(answerBox(page)).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('after the last try, the panel offers the full explanation and a new check', async ({
  page,
}) => {
  await assessAll(page, reteach);
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2');
  await send(page, reteach, answerBox(page));
  const unclear = page.getByLabel('What is unclear to you');
  await expect(unclear).toBeEnabled();
  await send(page, 'All of it.', unclear);
  await expect(tutor(page).last()).toContainText('Try 3');
  await send(page, reteach, answerBox(page));
  await button(page, 'Come back to this later').click();

  await expect(comeBack(page).getByRole('button')).toHaveText([
    'Explain this again',
    'Check this again',
  ]);
  await comeBack(page).getByRole('button', { name: 'Check this again' }).click();
  await expect(tutor(page).last()).toHaveText('New use question 3 on Concept C1?');
  await send(page, fine, answerBox(page));

  await expect(region(page, 'This session is complete')).toBeVisible();
});

test('the results of the final assessment do not say that Suro could not check an answer when it checked each one', async ({
  page,
}) => {
  await quizAll(page, refuse);
  await startAssessment(page);
  await send(page, reteach, answerBox(page));
  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').first()).toContainText('Concept C1 Not yet');
  await expect(results(page)).not.toContainText('Suro could not check');
  await expect(comeBack(page).getByRole('button')).toHaveText(['Work on this now']);
});

test('on a narrow screen, the panel closes when the learner starts something from it', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await assessAll(page, reteach);

  await button(page, 'Concepts').click();
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await expect(panel(page)).toBeHidden();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2: a cell has no food for a day.');
  await send(page, fine, answerBox(page));
  await expect(region(page, 'This session is complete')).toBeVisible();

  await button(page, 'Concepts').click();
  await line(page, 'C1').getByRole('button', { name: 'Check this again' }).click();
  await expect(panel(page)).toBeHidden();
  await expect(region(page, 'New check on Concept C1')).toBeVisible();
  await expect(answerBox(page)).toBeEditable();
});
