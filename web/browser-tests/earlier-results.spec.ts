import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  button,
  choices,
  comeBack,
  giveMaterial,
  messageBox,
  region,
  results,
  secondQuiz,
  send,
  startQuiz,
  strong,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

const fine = 'Cells make energy from food.';
const close = 'Suro judges this probe, and Suro hints. Cells make energy.';
const hint = 'Your answer leaves out where the energy comes from.';

/** Gets a new question on an open idea from the concept panel, and answers it right. */
async function rightTry(page: Page, concept: string) {
  await comeBack(page)
    .locator('li')
    .filter({ hasText: concept })
    .getByRole('button', { name: 'Work on this now' })
    .click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2');
  await send(page, fine, answerBox(page));
}

test('between two objectives, a right new try on an earlier objective shows its results, and the button works on an open idea of the newest one', async ({
  page,
}) => {
  await startQuiz(page, 'Suro splits this in three. Cells make energy from food.');
  await answerAll(page, [close, fine, fine]);
  await button(page, 'I know this. Go to its quiz').click();
  for (const text of [close, fine, fine, fine]) {
    await send(page, text, answerBox(page));
  }
  await expect(results(page).locator('li')).toHaveText([
    `Concept C3 Not yet${hint}`,
    'Concept C4 Explained',
  ]);

  await rightTry(page, 'Concept C1');

  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    'Concept C2 Explained',
  ]);
  await expect(choices(page)).toContainText('The next objective is “Objective O3”.');
  await expect(choices(page)).toContainText('Suro suggests: work on Concept C3 now,');
  await choices(page).getByRole('button', { name: 'Work on Concept C3 now' }).click();
  await expect(region(page, 'Concept C3')).toContainText(`What was missing: ${hint}`);
});

test('after the last quiz, a right new try on an earlier objective shows its results with the words and the hint, and Suro suggests its open idea', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, close, close]);
  await secondQuiz(page, close);

  await rightTry(page, 'Concept C2');

  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
  const c2 = results(page).locator('li').last();
  await expect(c2).toContainText('Concept C2 Not yet');
  await expect(c2).toContainText(`This hint is about your earlier answer to it:${hint}`);
  const last = region(page, 'The final assessment is next');
  await expect(last).toContainText('Suro suggests: work on Concept C2 now,');
  await last.getByRole('button', { name: 'Work on Concept C2 now' }).click();
  await expect(region(page, 'Concept C2')).toBeVisible();
});

test('after the last quiz, Suro suggests an open idea of the newest objective when the results have none', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await secondQuiz(page, close);

  await rightTry(page, 'Concept C1');

  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    'Concept C2 Explained',
  ]);
  const last = region(page, 'The final assessment is next');
  await last.getByRole('button', { name: 'Work on Concept C3 now' }).click();
  await expect(region(page, 'Concept C3')).toBeVisible();
});

test('when the newest objective has no quiz question, a new try on an earlier one shows its results', async ({
  page,
}) => {
  await giveMaterial(page, 'Suro asks no quiz on the first. Cells make energy from food.');
  // The learner takes the quiz of the second objective first, so the first one is the newest.
  await button(page, 'I know this. Go to its quiz').click();
  for (const text of [close, fine, fine, fine]) {
    await send(page, text, answerBox(page));
  }
  await button(page, 'Go on').click();
  await expect(messageBox(page)).toBeVisible();
  await expect(results(page)).toHaveCount(0);
  await send(page, strong);
  await send(page, strong);
  await expect(region(page, 'The final assessment is next')).toBeVisible();

  await rightTry(page, 'Concept C3');

  await expect(results(page).locator('li')).toHaveText([
    'Concept C3 Explained',
    'Concept C4 Explained',
  ]);
});
