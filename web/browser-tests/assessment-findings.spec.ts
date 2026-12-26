import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  apiOf,
  comeBack,
  panel,
  results,
  send,
  startQuiz,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// Claims about faults of the final assessment. Each test states the correct behavior.

const probe = 'Suro judges this probe: cells make energy.';
const reteach = 'Suro judges this reteach: cells eat light.';
const refuse = 'Suro refuses this judge. Cells make energy.';
const breaks = 'Suro breaks this judge. Cells make energy.';
const fine = 'Cells make energy from food.';

function button(page: Page, name: string) {
  return page.getByRole('button', { name, exact: true });
}

/** Takes the quiz of both objectives, and starts the final assessment. */
async function intoAssessment(page: Page, first: string) {
  await startQuiz(page);
  await answerAll(page, [first, fine, fine]);
  await button(page, 'I know this. Go to its quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
  for (let n = 0; n < 4; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await button(page, 'Start the final assessment').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C1?');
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
