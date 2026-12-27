import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  choices,
  comeBack,
  firstMessage,
  give,
  giveMaterial,
  messageBox,
  panel,
  results,
  send,
  session,
  sessions,
  startQuiz,
  strong,
  tutor,
  unique,
} from './support.ts';
import { test } from './worker.ts';

// See server/tests/browser_server.py for the words that make the scripted model refuse.
const refused = 'Suro refuses this judge.';
const fine = 'Cells make energy from food.';
const waits =
  'What Suro could not explain or check waits under “Come back to these” in the concept panel.';

function notice(name: string): string {
  return `Suro cannot explain “Concept ${name}” now, so it goes on without that. You can ask for it again after the teaching.`;
}

/** Teaches an objective whose C1 was refused. When says how often Suro refuses it. */
async function teachAllButC1(page: Page, when = '') {
  await giveMaterial(page, `Suro refuses to explain C1${when}. Cells make energy from food.`);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeEnabled();
  await send(page, strong);
}

test('a refused split says so with no blame, and "Try again" prepares the material', async ({
  page,
}) => {
  await page.goto('/');
  await give(page, unique('Suro refuses this split once. Cells make energy from food.'));

  const waiting = page.getByRole('region', { name: 'Suro could not prepare this material' });
  await expect(waiting).toContainText('That is no fault of yours');
  await expect(page.locator('main')).not.toContainText('cyber');
  // It also waits after a reload.
  await page.reload();
  await waiting.getByRole('button', { name: 'Try again' }).click();

  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});

test('a split that is refused again still waits for the learner', async ({ page }) => {
  await page.goto('/');
  await give(page, unique('Suro refuses this split. Cells make energy from food.'));
  const tryAgain = page.getByRole('button', { name: 'Try again' });
  await expect(tryAgain).toBeVisible();

  const asked = page.waitForResponse('**/split-again');
  await tryAgain.click();
  expect((await asked).status()).toBe(202);

  await expect(tryAgain).toBeVisible();
});

test('a "Try again" whose answer is lost says so, and the material still waits', async ({
  page,
}) => {
  await page.goto('/');
  await give(page, unique('Suro refuses this split. Cells make energy from food.'));
  await page.route('**/split-again', (route) => route.abort());

  await page.getByRole('button', { name: 'Try again' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByRole('button', { name: 'Try again' })).toBeEnabled();
});

test('a refused split still waits after the learner sends an empty form', async ({ page }) => {
  await page.goto('/');
  await give(page, unique('Suro refuses this split. Cells make energy from food.'));
  await expect(page.getByRole('button', { name: 'Try again' })).toBeVisible();

  await give(page, '');

  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Try again' })).toBeVisible();
});

test('the learner can try a broken split again, also after they give the material again', async ({
  page,
}) => {
  const text = unique('Suro fails this split once. Cells make energy from food.');
  await page.goto('/');
  await give(page, text);
  const waiting = page.getByRole('region', { name: 'Suro could not prepare this material' });
  await expect(waiting).toBeVisible();

  await give(page, text);
  await expect(page.getByRole('status')).toContainText('You gave Suro this material before.');
  await waiting.getByRole('button', { name: 'Try again' }).click();

  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});

test('"Delete" after a refused split asks for the name of the session', async ({ page }) => {
  const text = unique('Suro refuses this split.');
  await page.goto('/');
  await give(page, text);
  const waiting = page.getByRole('region', { name: 'Suro could not prepare this material' });

  await waiting.getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByLabel('Name of the session')).toBeFocused();
  // A cancel keeps the session, and the button asks again.
  await page.getByRole('button', { name: 'Cancel' }).click();
  await expect(page.getByLabel('Name of the session')).toHaveCount(0);
  await waiting.getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(text);
  await page.getByRole('button', { name: 'Delete for good' }).click();

  await expect(session(page, text)).toHaveCount(0);
  await expect(waiting).toHaveCount(0);
  await expect(sessions(page)).toBeVisible();
});

test('a canceled "Delete" after a refused split does not open again with the next refusal', async ({
  page,
}) => {
  await page.goto('/');
  await give(page, unique('Suro refuses this split. Cells make energy from food.'));
  const waiting = page.getByRole('region', { name: 'Suro could not prepare this material' });
  await waiting.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('button', { name: 'Cancel' }).click();

  await give(page, '');

  await expect(waiting.getByRole('alert')).toBeVisible();
  await expect(page.getByLabel('Name of the session')).toHaveCount(0);
});

test('the text of a refused explanation goes, and the next concept comes in the same reply', async ({
  page,
}) => {
  await giveMaterial(page, 'Suro refuses to explain C1. Cells make energy from food.');

  await page.getByRole('button', { name: 'Start learning' }).click();

  await expect(tutor(page)).toHaveText([notice('C1'), firstMessage]);
  await expect(page.locator('.log')).not.toContainText('Suro starts a reply that breaks');
  await expect(panel(page).locator('.objectives li li').first()).toHaveText(
    'Concept C1 UnavailableSuro cannot explain or check this concept now.',
  );
  // A practice question is open, so there is no button yet.
  await expect(comeBack(page)).toContainText('You can try it again after what you work on now.');
  await expect(comeBack(page).getByRole('button')).toHaveCount(0);
});

test('"Try again" before the quiz teaches the concept, and the quiz then asks about it', async ({
  page,
}) => {
  await teachAllButC1(page);
  await expect(page.getByRole('button', { name: 'Start the quiz' })).toBeVisible();
  await expect(page.getByText(waits)).toBeVisible();

  await comeBack(page).getByRole('button', { name: 'Try again' }).click();

  await expect(tutor(page).last()).toHaveText(
    'Now Suro can explain it: cells make energy. From what?',
  );
  await expect(comeBack(page)).toHaveCount(0);
  await send(page, strong);
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
});

test('the learner leaves a concept of "Try again" for later, and comes back to its quiz', async ({
  page,
}) => {
  await teachAllButC1(page);
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await send(page, fine, answerBox(page));
  await send(page, fine, answerBox(page));
  await expect(choices(page)).toBeVisible();
  await comeBack(page).getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByRole('region', { name: 'You try Concept C1 again' })).toBeVisible();
  await expect(choices(page)).toHaveCount(0);

  await page.getByRole('button', { name: 'Come back to this later' }).click();

  await expect(choices(page).getByRole('button', { name: 'Go on' })).toBeEnabled();
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
  await expect(page.getByRole('button', { name: 'Come back to this later' })).toHaveCount(0);
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
});

test('a "Try again" that is refused says so, and the concept keeps its button', async ({
  page,
}) => {
  await teachAllButC1(page, ' at each try');

  await comeBack(page).getByRole('button', { name: 'Try again' }).click();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro cannot explain this concept now. You can try again later.',
  );
  await expect(comeBack(page).getByRole('button', { name: 'Try again' })).toBeEnabled();
});

test('after a refused verdict, the learner answers a new question', async ({ page }) => {
  await startQuiz(page);
  await answerAll(page, [refused, fine, fine]);

  await expect(choices(page)).toContainText(
    'Suro suggests: work on Concept C1 now, because Suro could not check your answer on it.',
  );
  await choices(page).getByRole('button', { name: 'Get a new question on Concept C1' }).click();

  await expect(tutor(page).last()).toHaveText(
    'Suro could not check your answer, and that is no fault of yours. In other words: what does a cell need?',
  );
  await expect(page.getByText('Try 1 of 3')).toBeVisible();
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
  await expect(comeBack(page)).toHaveCount(0);
});

test('after a second refused verdict, the concept is unavailable and the learner can go on', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [refused, fine, fine]);
  await comeBack(page).getByRole('button', { name: 'Get a new question' }).click();
  await expect(answerBox(page)).toBeVisible();

  await send(page, refused, answerBox(page));

  await expect(results(page).locator('li').first()).toHaveText(
    'Concept C1 UnavailableSuro cannot explain or check this concept now.',
  );
  await expect(choices(page)).toContainText(waits);
  await expect(choices(page).getByRole('button', { name: 'Go on' })).toBeEnabled();
  await expect(panel(page)).toContainText('1 of 1 explained');
  // No refusal lasts: the learner can ask again at once.
  await comeBack(page).getByRole('button', { name: 'Try again' }).click();
  await expect(tutor(page).last()).toContainText('In other words');
});

test('a refused verdict on a new try offers a new question from there', async ({ page }) => {
  await startQuiz(page);
  await answerAll(page, ['Suro judges this probe.', fine, fine]);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await page.getByRole('button', { name: 'Skip this' }).click();
  await expect(answerBox(page)).toBeVisible();
  await send(page, refused, answerBox(page));

  await page.getByRole('main').getByRole('button', { name: 'Get a new question' }).click();

  await expect(tutor(page).last()).toContainText('In other words');
  await expect(page.getByText('Try 2 of 3')).toBeVisible();
  await expect(answerBox(page)).toBeEnabled();
});

test('after a refused new question, the learner is back at the results and can go on', async ({
  page,
}) => {
  await startQuiz(page, 'Suro refuses each new question. Cells make energy from food.');
  await answerAll(page, ['Suro judges this probe.', fine, fine]);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await page.getByRole('button', { name: 'Skip this' }).click();
  await expect(answerBox(page)).toBeVisible();
  await send(page, refused, answerBox(page));

  await page.getByRole('main').getByRole('button', { name: 'Get a new question' }).click();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro cannot ask a new question on this concept now. You can try again later.',
  );
  await expect(results(page).locator('li').first()).toHaveText(
    'Concept C1 UnavailableSuro cannot explain or check this concept now.',
  );
  await expect(choices(page).getByRole('button', { name: 'Go on' })).toBeEnabled();
});

test('a lost "Try again" on one concept is not taken for the next act', async ({ page }) => {
  await startQuiz(page);
  await answerAll(page, [refused, refused, fine]);
  const ids: Array<string | undefined> = [];
  await page.route('**/gap/again', (route) => {
    ids.push(route.request().headers()['message-id']);
    return route.abort();
  });
  const buttons = comeBack(page).getByRole('button', { name: 'Get a new question' });

  await buttons.first().click();
  await expect(page.getByRole('alert')).toBeVisible();
  await buttons.last().click();
  await expect.poll(() => ids.length).toBe(2);
  await expect(buttons.first()).toBeEnabled();
  await buttons.first().click();
  await expect.poll(() => ids.length).toBe(3);

  // The same concept again has the same ID.
  expect(ids[2]).toBe(ids[0]);
  expect(ids[1]).not.toBe(ids[0]);
});
