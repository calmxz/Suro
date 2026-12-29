import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  choices,
  comeBack,
  learner,
  messageBox,
  panel,
  region,
  results,
  send,
  startQuiz,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// The judge of the browser server reads the words of the answer, and the tutor writes the
// question of each try: see server/tests/browser_server.py.
const close = 'Suro judges this probe, and Suro hints. Cells make energy.';
const wrong = 'Suro judges this reteach, and Suro hints. Cells eat light.';
const hidden = 'Suro judges this probe, and Suro hints with a hidden word. Cells make energy.';
const fine = 'Cells make energy from food.';
const firstHint = 'Your answer leaves out where the energy comes from.';
const laterHint = 'Your answer must name what cells take in to make their energy.';
const explained = 'Think of food as the fuel of a cell.';
const tryQuestion = (number: number) =>
  `Try ${number}: a cell has no food for a day. What happens to its energy?`;

function idea(page: Page) {
  return page.getByRole('region', { name: 'Concept C1', exact: true });
}

function unclearBox(page: Page) {
  return page.getByLabel('What is unclear to you');
}

/** Ends the quiz of the default material with this answer on C1. C2 is explained. */
async function quizWith(page: Page, answer: string) {
  await startQuiz(page);
  await answerAll(page, [answer, fine, fine]);
  await expect(results(page)).toBeVisible();
}

test('after a quiz with an open idea, Suro names it with its reason, suggests it because the answer was close, and offers three choices', async ({
  page,
}) => {
  await quizWith(page, close);

  await expect(results(page).locator('li')).toHaveText([
    `Concept C1 Not yet${firstHint}`,
    'Concept C2 Explained',
  ]);
  await expect(choices(page)).toContainText(
    'Suro suggests: work on Concept C1 now, because your answer was already close.',
  );
  for (const name of ['Work on Concept C1 now', 'Go on', 'Take a break']) {
    await expect(choices(page).getByRole('button', { name })).toBeVisible();
  }
  await expect(comeBack(page).locator('li')).toHaveText(`Concept C1${firstHint}Work on this now`);
  await expect(messageBox(page)).toHaveCount(0);
});

test('work on an open idea shows what was missing, sends what is unclear, and a move on for the new question makes it explained', async ({
  page,
}) => {
  await quizWith(page, close);

  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();

  await expect(idea(page)).toContainText(`What was missing: ${firstHint}`);
  await expect(idea(page)).toContainText(
    'What is unclear to you, or how do you want Suro to explain it?',
  );
  await expect(idea(page).getByRole('button', { name: 'Skip this' })).toBeVisible();
  await expect(comeBack(page)).toHaveCount(0);
  await send(page, 'Why food?', unclearBox(page));
  await expect(learner(page).last()).toHaveText('Why food?');
  await expect(tutor(page).last()).toHaveText(
    `${explained} You asked: Why food?\n\n${tryQuestion(2)}`,
  );
  await expect(page.getByRole('heading', { name: 'New question on Concept C1' })).toBeVisible();
  await expect(page.getByText('Try 2 of 3')).toBeVisible();
  await expect(messageBox(page)).toHaveCount(0);

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    'Concept C2 Explained',
  ]);
  await expect(choices(page)).not.toContainText('Suro suggests');
  await expect(comeBack(page)).toHaveCount(0);
});

test('a second try with no move on asks what is unclear with no skip, and a third one keeps the idea open with no blame and teaches it again in full', async ({
  page,
}) => {
  await quizWith(page, wrong);
  await expect(choices(page)).toContainText(
    'Suro suggests: work on Concept C1 now, because it is the first open idea that you can still try.',
  );
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  const learnerTurns = await learner(page).count();

  await idea(page).getByRole('button', { name: 'Skip this' }).click();
  await expect(tutor(page).last()).toHaveText(`${explained}\n\n${tryQuestion(2)}`);
  await expect(learner(page)).toHaveCount(learnerTurns);
  await send(page, close, answerBox(page));

  await expect(idea(page)).toContainText(`What was missing: ${laterHint}`);
  await expect(idea(page)).toContainText('What is unclear to you about Concept C1?');
  await expect(idea(page).getByRole('button', { name: 'Skip this' })).toHaveCount(0);
  await send(page, 'I do not see the link.', unclearBox(page));
  await expect(page.getByText('Try 3 of 3')).toBeVisible();
  await send(page, close, answerBox(page));

  await expect(idea(page)).toContainText(
    'Concept C1 stays open for now. That is no fault of yours.',
  );
  await expect(idea(page)).toContainText(`What was missing: ${laterHint}`);
  await expect(unclearBox(page)).toHaveCount(0);
  await idea(page).getByRole('button', { name: 'Explain it again in full' }).click();

  await expect(tutor(page).last()).toHaveText(
    'Here is the whole idea again: cells make energy from food.',
  );
  await expect(results(page).locator('li').first()).toHaveText(`Concept C1 Not yet${laterHint}`);
  await expect(choices(page)).toContainText(
    'Suro suggests: go on, because each open idea had its three tries.',
  );
  await expect(choices(page).getByRole('button', { name: /^Work on/ })).toHaveCount(0);
  await expect(comeBack(page).locator('li')).toHaveText(
    `Concept C1${laterHint}You have used all three tries on this idea. The final assessment asks about it again.Explain this again`,
  );
});

test('when an earlier open idea has no try left, Suro suggests the next one as the first that the learner can still try', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [wrong, wrong, wrong]);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await idea(page).getByRole('button', { name: 'Skip this' }).click();
  await send(page, close, answerBox(page));
  await send(page, 'I do not see the link.', unclearBox(page));
  await send(page, close, answerBox(page));

  await idea(page).getByRole('button', { name: 'Come back to this later' }).click();

  await expect(results(page).locator('li').first()).toHaveText(`Concept C1 Not yet${laterHint}`);
  await expect(choices(page)).toContainText(
    'Suro suggests: work on Concept C2 now, because it is the first open idea that you can still try.',
  );
});

test('the learner comes back later at any try, the idea waits under "Come back to these", and its open question shows again', async ({
  page,
}) => {
  await quizWith(page, close);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();

  await idea(page).getByRole('button', { name: 'Come back to this later' }).click();

  await expect(choices(page)).toBeVisible();
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await idea(page).getByRole('button', { name: 'Skip this' }).click();
  await expect(tutor(page).last()).toHaveText(`${explained}\n\n${tryQuestion(2)}`);
  await page.getByRole('button', { name: 'Come back to this later' }).click();
  await expect(answerBox(page)).toHaveCount(0);
  await expect(comeBack(page).locator('li')).toHaveText(`Concept C1${firstHint}Work on this now`);

  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();

  await expect(page.getByRole('heading', { name: 'New question on Concept C1' })).toBeVisible();
  await expect(page.getByText('Try 2 of 3')).toBeVisible();
  await expect(tutor(page).last()).toHaveText(tryQuestion(2));
  await expect(answerBox(page)).toBeVisible();
});

test('a break saves the work, and after it the learner can go on or work on the open idea', async ({
  page,
}) => {
  await quizWith(page, close);

  await choices(page).getByRole('button', { name: 'Take a break' }).click();

  const onBreak = page.getByRole('region', { name: 'You are on a break' });
  await expect(onBreak).toContainText('Suro saved your work.');
  await expect(onBreak.getByRole('button', { name: 'Take a break' })).toHaveCount(0);
  await expect(messageBox(page)).toHaveCount(0);
  await page.reload();
  await expect(onBreak.getByRole('button', { name: 'Go on' })).toBeVisible();
  await comeBack(page).getByRole('button', { name: 'Work on this now' }).click();
  await expect(idea(page)).toContainText(`What was missing: ${firstHint}`);
});

test('while Suro reads the answer of a try again, the results and the choices stay', async ({
  page,
}) => {
  // The judge reads this answer for two seconds each time, and its first call breaks.
  const brokenSlowly = 'Suro judges this slowly, and Suro breaks this judge. Cells make energy.';
  await quizWith(page, close);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await idea(page).getByRole('button', { name: 'Skip this' }).click();
  await send(page, brokenSlowly, answerBox(page));
  const question = page.getByRole('region', { name: 'New question on Concept C1' });
  await expect(question).toContainText('Suro could not check your answer.');
  await question.getByRole('button', { name: 'Come back to this later' }).click();
  await expect(results(page)).toContainText('Suro could not read 1 of your answers.');

  await results(page).getByRole('button', { name: 'Read again' }).click();

  await expect(results(page)).toContainText('Suro is reading one of your answers.');
  await expect(results(page).locator('li')).toHaveText([
    `Concept C1 Not yet${firstHint}`,
    'Concept C2 Explained',
  ]);
  await expect(choices(page).getByRole('button', { name: 'Go on' })).toBeVisible();
  await expect(page.getByText('Suro is reading your answers.')).toHaveCount(0);
  await expect(results(page)).not.toContainText('Suro is reading one of your answers.');
  await expect(page.getByRole('button', { name: 'Read again' })).toHaveCount(0);
});

test('on a break, an answer that Suro could not read keeps "Read again", and its result shows after it', async ({
  page,
}) => {
  // The judge reads this answer for two seconds each time, and its first call breaks.
  const brokenSlowly = 'Suro judges this slowly, and Suro breaks this judge. Cells make energy.';
  await startQuiz(page);
  await answerAll(page, [close, fine, brokenSlowly]);
  await expect(results(page)).toContainText('Suro could not read 1 of your answers.');

  await choices(page).getByRole('button', { name: 'Take a break' }).click();

  await expect(page.getByRole('region', { name: 'You are on a break' })).toBeVisible();
  await results(page).getByRole('button', { name: 'Read again' }).click();
  await expect(results(page).locator('li')).toHaveText(
    [`Concept C1 Not yet${firstHint}`, 'Concept C2 Explained'],
    { timeout: 10_000 },
  );
  await expect(page.getByRole('button', { name: 'Read again' })).toHaveCount(0);
});

test('a hint of the judge with a hidden word never shows: a fixed sentence takes its place', async ({
  page,
}) => {
  const fixed = 'Your answer did not show the whole idea yet.';
  await quizWith(page, hidden);

  await expect(results(page).locator('li').first()).toHaveText(`Concept C1 Not yet${fixed}`);
  await expect(page.locator('body')).not.toContainText(/\bgaps?\b|master/i);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await expect(idea(page)).toContainText(`What was missing: ${fixed}`);
  await expect(page.locator('body')).not.toContainText(/\bgaps?\b|master/i);
});

test('a try whose answer Suro cannot read offers no "Read again" for the answer to another question', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, fine, 'Suro breaks this judge. Cells make energy.']);
  await expect(results(page)).toContainText('Suro could not read 1 of your answers.');
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await idea(page).getByRole('button', { name: 'Skip this' }).click();

  await send(page, 'Suro refuses this judge. Cells make energy.', answerBox(page));

  const question = page.getByRole('region', { name: 'New question on Concept C1' });
  await expect(question).toContainText('Suro could not check your answer.');
  await expect(question.getByRole('button', { name: 'Read again' })).toHaveCount(0);
  await question.getByRole('button', { name: 'Come back to this later' }).click();
  await expect(results(page).getByRole('button', { name: 'Read again' })).toBeVisible();
});

test('what is unclear about one idea does not go to another idea that a second tab opened', async ({
  page,
  context,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, wrong, fine]);
  await choices(page).getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await unclearBox(page).fill('Where does it come from?');
  const other = await context.newPage();
  await other.goto(page.url());
  await other.getByRole('button', { name: 'Come back to this later' }).click();
  await comeBack(other).locator('li', { hasText: 'Concept C2' }).getByRole('button').click();
  await expect(other.getByRole('region', { name: 'Concept C2', exact: true })).toBeVisible();
  await page.route('**/gap/explain', (route) => route.abort());

  await page.getByRole('button', { name: 'Send' }).click();

  await expect(page.getByRole('region', { name: 'Concept C2', exact: true })).toBeVisible();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(unclearBox(page)).toHaveValue('');
});

test('a right answer to the one new question closes both open questions of a concept', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, wrong, close]);
  await choices(page).getByRole('button', { name: 'Work on Concept C2 now' }).click();
  await region(page, 'Concept C2').getByRole('button', { name: 'Skip this' }).click();

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').last()).toHaveText('Concept C2 Explained');
  await expect(comeBack(page)).toHaveCount(0);
});

// The questions of the default material: see support.ts.
const right =
  'Your latest answer was right. One question on this concept is still open: \u201cQuestion 2 on C2?\u201d';
const aboutEarlier = 'This hint is about your earlier answer to it:';

test('after a right answer in place of one that Suro could not check, Suro shows the question that is still open, with the hint on the earlier answer to it', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, 'Suro refuses this judge. Cells make energy.', close]);
  await choices(page).getByRole('button', { name: 'Get a new question on Concept C2' }).click();
  const c2 = region(page, 'Concept C2');

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').last()).toHaveText(
    `Concept C2 Not yet${right}${aboutEarlier}${firstHint}`,
  );
  await expect(choices(page)).toContainText(
    'Suro suggests: work on Concept C2 now, because your earlier answer was already close.',
  );
  // The panel stays as it was.
  await expect(panel(page).locator('.objectives li li').nth(1)).toHaveText(
    `Concept C2 Not yet · 1 of 2 answers${firstHint}`,
  );
  await expect(comeBack(page).locator('li')).toHaveText(`Concept C2${firstHint}Work on this now`);
  await expect(page.locator('body')).not.toContainText(/\bgaps?\b|master/i);
  await choices(page).getByRole('button', { name: 'Work on Concept C2 now' }).click();
  await expect(c2).toContainText(`What was missing in your earlier answer: ${firstHint}`);
  await c2.getByRole('button', { name: 'Skip this' }).click();

  // The latest answer is then not right.
  await send(page, close, answerBox(page));

  await expect(c2).toContainText(`What was missing: ${laterHint}`);
  await c2.getByRole('button', { name: 'Come back to this later' }).click();
  await expect(results(page).locator('li').last()).toHaveText(`Concept C2 Not yet${laterHint}`);
});

test('after a right answer to a new try, Suro names no hint when the open question has none', async ({
  page,
}) => {
  const refused = 'Suro refuses this judge. Cells make energy.';
  await startQuiz(page);
  await answerAll(page, [fine, refused, refused]);
  await choices(page).getByRole('button', { name: 'Get a new question on Concept C2' }).click();

  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li').last()).toHaveText(
    `Concept C2 Not yet${right}Suro could not check one of your answers on this concept.`,
  );
  await expect(choices(page)).toContainText(
    'Suro suggests: work on Concept C2 now, because Suro could not check your earlier answer on it.',
  );
});
