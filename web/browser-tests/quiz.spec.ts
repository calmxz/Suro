import { expect, test } from '@playwright/test';
import {
  answerAll,
  answerBox,
  endTeaching,
  ignoreLastPoll,
  learner,
  messageBox,
  panel,
  results,
  send,
  startQuiz,
  tutor,
} from './support.ts';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });
// The scripted clock of the server is 1 January 2026 at midnight UTC.
test.use({ timezoneId: 'UTC' });

// The judge of the browser server reads the words of the answer: see
// server/tests/browser_server.py. Any other answer is explained.
const probe = 'Suro judges this probe: cells make energy.';
const probeReason = 'Your answer said what cells make. It did not say from what.';
const fine = 'Cells make energy from food.';
const refuse = 'Suro refuses this judge. Cells make energy.';
const uncheckedOne = 'Suro could not check your answer on this concept.';

test.afterEach(({ page }) => ignoreLastPoll(page));

test('after the teaching ends, the learner starts the quiz and sees the first saved question word for word', async ({
  page,
}) => {
  await endTeaching(page);
  await expect(page.getByRole('region', { name: 'The quiz is next' })).toBeVisible();

  await page.getByRole('button', { name: 'Start the quiz' }).click();

  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
  await expect(page.getByRole('heading', { name: 'Quiz on Concept C1' })).toBeVisible();
  await expect(answerBox(page)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start the quiz' })).toHaveCount(0);
});

test('the learner asks more first, gets a reply, and can still start the quiz', async ({
  page,
}) => {
  await endTeaching(page);

  await send(page, 'Cells make energy.');

  await expect(tutor(page).last()).toHaveText(
    'You wrote: Cells make energy. What do cells make from food?',
  );
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
});

test('a concept with two questions says why, and the next question comes at once after an answer', async ({
  page,
}) => {
  await startQuiz(page);
  await expect(page.getByText(/questions:/)).toHaveCount(0);

  // The judge reads this answer for two seconds.
  await answerBox(page).fill('Suro judges this slowly. Cells make energy.');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(tutor(page).last()).toHaveText('Question 1 on C2?', {
    timeout: 1500,
  });
  await expect(page.getByRole('heading', { name: 'Quiz on Concept C2' })).toBeVisible();
  await expect(page.getByText('Question 1 of 2. 2 questions: explain, then apply.')).toBeVisible();
  await send(page, fine, answerBox(page));
  await expect(tutor(page).last()).toHaveText('Question 2 on C2?');
  await expect(page.getByText('Question 2 of 2. 2 questions: explain, then apply.')).toBeVisible();
});

test('the results come only after the last answer, with each concept, the reason of a concept that is not explained, and the states in the panel', async ({
  page,
}) => {
  await startQuiz(page);

  await send(page, fine, answerBox(page));
  await send(page, probe, answerBox(page));
  await expect(results(page)).toHaveCount(0);
  await expect(
    panel(page)
      .getByText(/explained$/)
      .first(),
  ).toHaveText('0 of 2 explained');
  await expect(panel(page).locator('ul li').first()).toHaveText('Concept C1 Not asked yet');
  await send(page, fine, answerBox(page));

  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    `Concept C2 Not yet${probeReason}`,
  ]);
  await expect(results(page).locator('ul')).not.toContainText(/answers|score|%/);
  await expect(panel(page).locator('ul li').first()).toHaveText(
    'Concept C1 Explained · 1 January 2026',
  );
  await expect(panel(page).locator('ul li').nth(1)).toHaveText(
    `Concept C2 Not yet · 1 of 2 answers${probeReason}`,
  );
  await expect(
    panel(page)
      .getByText(/explained$/)
      .first(),
  ).toHaveText('1 of 2 explained');
  await expect(answerBox(page)).toHaveCount(0);
  await expect(messageBox(page)).toHaveCount(0);
});

test('a reload while Suro reads the last answer shows when to read again, and the results when Suro is done', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, 'Suro judges this slowly. Cells make energy.']);

  await page.reload();

  // The text shows for a short time. If this fails on a slow machine, hold a request here.
  await expect(page.getByText('Suro is reading your answers.')).toBeVisible();
  // The judge call started at midnight, and a lost call can be read again 25 minutes later.
  await expect(
    page.getByText('If Suro is not done by 00:25, you can ask it to read again then.'),
  ).toBeVisible();
  await expect(results(page).locator('li')).toHaveText([
    'Concept C1 Explained',
    'Concept C2 Explained',
  ]);
});

test('an answer whose reading broke off shows "Read again", and after it the result', async ({
  page,
}) => {
  await startQuiz(page);

  await answerAll(page, ['Suro breaks this judge. Cells make energy.', fine, fine]);

  await expect(results(page)).toContainText('Suro could not read 1 of your answers.');
  await expect(results(page).locator('li').first()).toHaveText(
    `Concept C1 Not asked yet${uncheckedOne}`,
  );
  await results(page).getByRole('button', { name: 'Read again' }).click();
  await expect(results(page).locator('li').first()).toHaveText('Concept C1 Explained');
  await expect(page.getByRole('button', { name: 'Read again' })).toHaveCount(0);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a concept with an answer that Suro could not check says so in the results and the panel, with no "Read again"', async ({
  page,
}) => {
  await startQuiz(page);

  await answerAll(page, [refuse, fine, refuse]);

  await expect(results(page).locator('li')).toHaveText([
    `Concept C1 Not asked yet${uncheckedOne}`,
    'Concept C2 Not yetSuro could not check one of your answers on this concept.',
  ]);
  await expect(panel(page).locator('ul li').first()).toHaveText(
    `Concept C1 Not asked yet${uncheckedOne}`,
  );
  await expect(panel(page).locator('ul li').nth(1)).toHaveText(
    'Concept C2 Not yet · 1 of 2 answersSuro could not check one of your answers on this concept.',
  );
  await expect(page.getByRole('button', { name: 'Read again' })).toHaveCount(0);
});

test('a reload in the middle of the quiz shows the same open question', async ({ page }) => {
  await startQuiz(page);
  await send(page, fine, answerBox(page));
  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');

  await page.reload();

  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await expect(page.getByText('Question 1 of 2. 2 questions: explain, then apply.')).toBeVisible();
  await expect(answerBox(page)).toBeVisible();
});

test('an empty answer shows the problem and sends nothing', async ({ page }) => {
  await startQuiz(page);
  let requests = 0;
  await page.route('**/quiz/answers', (route) => {
    requests += 1;
    return route.continue();
  });

  await send(page, '   ', answerBox(page));

  await expect(page.getByRole('alert')).toHaveText('The message is empty. Write a message first.');
  expect(requests).toBe(0);
  await expect(learner(page)).toHaveCount(2);
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
});

test('an answer that a short outage lost stays in the box, and the screen says so', async ({
  page,
}) => {
  await startQuiz(page);
  // The screen does not see that Suro is done with this answer: it does not ask during a quiz.
  await send(page, 'Cells make energy from food.', answerBox(page));
  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await page.route('**/quiz/answers', (route) => route.abort());
  let looks = 0;
  await page.route('**/teaching', (route) => {
    looks += 1;
    return looks === 1 ? route.abort() : route.continue();
  });

  await send(page, 'My lost answer.', answerBox(page));

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(answerBox(page)).toHaveValue('My lost answer.');
});

test('an answer that was lost while a second tab answered says so', async ({ page, context }) => {
  await startQuiz(page);
  const other = await context.newPage();
  await other.goto(page.url());
  await send(other, 'The answer of the other tab.', answerBox(other));
  await page.route('**/quiz/answers', (route) => route.abort());

  await send(page, 'The answer that was lost.', answerBox(page));

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await expect(answerBox(page)).toHaveValue('');
});

test('a view that breaks off on its way does not clear the screen: the saved answer shows', async ({
  page,
}) => {
  await startQuiz(page);
  await page.route('**/quiz/answers', async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).slice(0, 40);
    await route.fulfill({ status: 200, contentType: 'application/json', body });
  });

  await send(page, fine, answerBox(page));

  await expect(learner(page).last()).toHaveText(fine);
  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('an answer that was lost does not show why the work of a second tab failed', async ({
  page,
}) => {
  await startQuiz(page);
  await page.route('**/quiz/answers', (route) => route.abort());
  let looks = 0;
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    looks += 1;
    const other =
      looks === 1 ? { writing: true } : { failure: 'Suro could not open this quiz. Try again.' };
    await route.fulfill({ response, json: { ...(await response.json()), ...other } });
  });

  await send(page, fine, answerBox(page));

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(answerBox(page)).toHaveValue(fine);
});
