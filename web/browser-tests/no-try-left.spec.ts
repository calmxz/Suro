import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  button,
  comeBack,
  region,
  secondQuiz,
  send,
  startAssessment,
  startQuiz,
  spendTries,
} from './support.ts';
import { test } from './worker.ts';

// The judge of the browser server reads the words of the answer: see
// server/tests/browser_server.py. Any other answer is explained.
const reteach = 'Suro judges this reteach: cells eat light.';
const fine = 'Cells make energy from food.';
const askedAgain =
  'You have used all three tries on this idea. The final assessment asks about it again.';
const hadTries = 'It had its three tries.';

/** The concept under "Come back to these", such as C1. */
function waiting(page: Page, name: string) {
  return comeBack(page)
    .locator('li')
    .filter({ hasText: `Concept ${name}` });
}

/** Ends the quiz of the first objective with these answers, and uses up the tries on C1. */
async function noTryLeftOnC1(page: Page, answers: [string, string, string]) {
  await startQuiz(page);
  await answerAll(page, answers);
  await spendTries(page, 'C1', reteach);
}

test('when no open idea has a try left, Suro does not say that it is better to work on them before the final assessment', async ({
  page,
}) => {
  await noTryLeftOnC1(page, [reteach, fine, fine]);
  await secondQuiz(page);

  const next = region(page, 'The final assessment is next');
  await expect(next).toContainText(
    'Still open: Concept C1. You find it under “Come back to these” in the concept panel.',
  );
  await expect(next).not.toContainText('It is better to work on');
  await expect(waiting(page, 'C1')).toContainText(askedAgain);
  await expect(waiting(page, 'C1')).not.toContainText(hadTries);
});

test('when only some open ideas have a try left, Suro names each open idea, and says that it is better to work on those', async ({
  page,
}) => {
  await noTryLeftOnC1(page, [reteach, reteach, fine]);
  await secondQuiz(page);

  await expect(region(page, 'The final assessment is next')).toContainText(
    'Still open: Concept C1 and Concept C2. It is better to work on Concept C2 first, but you can start now. You find the open ideas under “Come back to these” in the concept panel.',
  );
  await expect(waiting(page, 'C1')).toContainText(askedAgain);
  await expect(waiting(page, 'C2')).not.toContainText(askedAgain);
});

test('an open idea with a try left is still better to work on first when Suro could not read an answer on it', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, reteach, 'Suro breaks this judge. Cells make energy.']);
  await expect(button(page, 'Read again')).toBeVisible();
  await secondQuiz(page);

  await expect(region(page, 'The final assessment is next')).toContainText(
    'Still open: Concept C2. It is better to work on this first, but you can start now.',
  );
});

test('while the final assessment of an objective runs, the panel does not say that it asks about an idea of that objective again', async ({
  page,
}) => {
  await noTryLeftOnC1(page, [reteach, fine, fine]);
  await secondQuiz(page, reteach);
  await spendTries(page, 'C3', reteach);
  await expect(waiting(page, 'C1')).toContainText(askedAgain);
  await startAssessment(page);
  await send(page, fine, answerBox(page));
  await expect(region(page, 'Final assessment on Concept C2')).toBeVisible();

  await expect(waiting(page, 'C1')).toContainText('You have used all three tries on this idea.');
  await expect(waiting(page, 'C1')).not.toContainText('The final assessment asks about it again.');
  await expect(waiting(page, 'C3')).toContainText(askedAgain);
});

test('the panel says that the final assessment asks about an idea again only until the final assessment decided that idea', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await secondQuiz(page, reteach);
  await spendTries(page, 'C3', reteach);
  await startAssessment(page);
  await send(page, reteach, answerBox(page));
  await send(page, fine, answerBox(page));
  await expect(region(page, 'The final assessment goes on')).toBeVisible();

  await spendTries(page, 'C1', reteach);

  await expect(waiting(page, 'C1')).toContainText(hadTries);
  await expect(waiting(page, 'C1')).not.toContainText(askedAgain);
  await expect(waiting(page, 'C3')).toContainText(askedAgain);
  await expect(waiting(page, 'C3')).not.toContainText(hadTries);
});
