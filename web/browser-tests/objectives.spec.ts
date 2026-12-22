import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  choices,
  firstMessage,
  learner,
  messageBox,
  panel,
  results,
  send,
  startQuiz,
  startTeaching,
  giveMaterial,
  strong,
  tutor,
} from './support.ts';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

const close = 'Suro judges this probe. Cells make energy.';
const fine = 'Cells make energy from food.';
const buildsOn = 'Suro builds the second on the first. Cells make energy from food.';
const stop = 'You can stop here. Suro keeps your answers.';

function button(page: Page, name: string) {
  return page.getByRole('button', { name, exact: true });
}

/** The words of the whole conversation, in order. */
async function conversation(page: Page) {
  return page.getByRole('log').getByRole('article').allInnerTexts();
}

/** A promise that the test ends with fire(). */
function signal() {
  const ends: Array<() => void> = [];
  const fired = new Promise<void>((resolve) => {
    ends.push(resolve);
  });
  return { fired, fire: () => ends.forEach((end) => end()) };
}

/** Closes the page, as a learner who closes the app, and opens the same address in a new one. */
async function reopen(page: Page): Promise<Page> {
  const address = page.url();
  const context = page.context();
  await page.close();
  const opened = await context.newPage();
  await opened.goto(address);
  return opened;
}

test('the learner closes the app in a teaching, in a quiz, and between two objectives, and goes on with nothing lost', async ({
  page: first,
}) => {
  await startTeaching(first);
  await send(first, strong);
  const taught = await conversation(first);

  // In the teaching, with an open practice question.
  let page = await reopen(first);
  await expect.poll(() => conversation(page)).toEqual(taught);
  await send(page, strong);
  await button(page, 'Start the quiz').click();
  await expect(page.getByText(stop)).toBeVisible();
  await send(page, close, answerBox(page));
  await expect(page.getByRole('heading', { name: 'Quiz on Concept C2' })).toBeVisible();
  await expect(page.getByText(stop)).toBeVisible();
  const quizzed = await conversation(page);

  // Between two concepts of the quiz.
  page = await reopen(page);
  await expect(page.getByRole('heading', { name: 'Quiz on Concept C2' })).toBeVisible();
  expect(await conversation(page)).toEqual(quizzed);
  await send(page, fine, answerBox(page));
  await expect(page.getByText('Question 2 of 2.')).toBeVisible();
  // Not between the two questions of one concept.
  await expect(page.getByText(stop)).toHaveCount(0);
  await send(page, fine, answerBox(page));
  await expect(results(page).locator('li').first()).toContainText('Concept C1 Not yet');
  const over = await conversation(page);

  // Between two objectives.
  page = await reopen(page);
  await expect(results(page).locator('li').first()).toContainText('Concept C1 Not yet');
  await button(page, 'Go on').click();
  await expect(messageBox(page)).toBeVisible();
  expect(await conversation(page)).toEqual([...over, firstMessage]);
  await expect(results(page)).toHaveCount(0);
  await expect(panel(page).locator('.count')).toHaveText(['1 of 2 explained', '0 of 2 explained']);

  // In the second objective.
  page = await reopen(page);
  await expect.poll(() => conversation(page)).toEqual([...over, firstMessage]);
  await send(page, strong);
  await expect(learner(page).last()).toHaveText(strong);
});

test('the choice to go on names the next objective, and says when it builds on an open idea', async ({
  page,
}) => {
  await startQuiz(page, buildsOn);
  await answerAll(page, [close, fine, fine]);

  await expect(choices(page)).toContainText(
    'The next objective is “Objective O2”. It builds on Concept C1, which is still an open idea.',
  );
  await expect(page.locator('body')).not.toContainText(/\bgaps?\b|master/i);
});

test('"I know this" goes to the quiz of the next objective, and after the last quiz an earlier open idea can still be worked on', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await expect(choices(page)).toContainText('The next objective is “Objective O2”.');
  await expect(choices(page)).not.toContainText('It builds on');

  await button(page, 'I know this. Go to its quiz').click();

  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
  await expect(panel(page).getByRole('button', { name: 'Work on this now' })).toHaveCount(0);
  for (let n = 0; n < 4; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await expect(choices(page)).toContainText('You went through every objective.');
  await expect(choices(page)).toContainText('The open ideas wait under “Come back to these”');
  await expect(choices(page).getByRole('button')).toHaveCount(0);
  await panel(page).getByRole('button', { name: 'Work on this now' }).click();
  await expect(page.getByRole('region', { name: 'Concept C1', exact: true })).toBeVisible();
  await button(page, 'Come back to this later').click();
  await expect(choices(page)).toContainText('You went through every objective.');
});

test('when the next objective does not open, the reason shows, and the choices stay', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await page.route('**/teaching/start', (route) =>
    route.fulfill({
      contentType: 'application/jsonl',
      body: '{"type":"failed","detail":"Suro could not start the teaching of this objective."}\n',
    }),
  );

  await button(page, 'Go on').click();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not start the teaching of this objective.',
  );
  await expect(results(page)).toBeVisible();
  await page.unroute('**/teaching/start');
  await button(page, 'Go on').click();
  await expect(messageBox(page)).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a late poll from before "Go on" does not bring the old results back', async ({ page }) => {
  const brokenSlowly = 'Suro judges this slowly, and Suro breaks this judge. Cells make energy.';
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  await button(page, 'Skip this').click();
  await send(page, brokenSlowly, answerBox(page));
  await expect(page.getByText('Suro could not check your answer.')).toBeVisible();
  await button(page, 'Come back to this later').click();
  // The poll that says that Suro is done waits until the next objective is open.
  const isCaught = signal();
  const isReleased = signal();
  let held = false;
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    if (!held && (await response.text()).includes('"reading":false')) {
      held = true;
      isCaught.fire();
      await isReleased.fired;
    }
    await route.fulfill({ response });
  });
  await button(page, 'Read again').click();
  await isCaught.fired;

  await button(page, 'Go on').click();
  await expect(messageBox(page)).toBeVisible();
  const late = page.waitForResponse('**/teaching');
  isReleased.fire();
  await late;

  // Time for the screen to draw the late view, if it takes it.
  await page.waitForTimeout(300);
  await expect(messageBox(page)).toBeVisible();
  await expect(results(page)).toHaveCount(0);
});

test('a double click on "Go on" starts the next objective once, and a tab from before it shows where the learner is', async ({
  page,
  context,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await expect(choices(page)).toBeVisible();
  const behind = await context.newPage();
  await behind.goto(page.url());
  await expect(choices(behind)).toBeVisible();
  let starts = 0;
  await page.route('**/teaching/start', (route) => {
    starts += 1;
    return route.continue();
  });

  await button(page, 'Go on').dblclick();
  await expect(messageBox(page)).toBeVisible();
  await button(behind, 'Go on').click();

  await expect(behind.getByRole('alert')).toContainText('The next one opens after its quiz.');
  await expect(messageBox(behind)).toBeVisible();
  expect(await conversation(behind)).toEqual(await conversation(page));
  expect(starts).toBe(1);
});

test('a reload while the next objective opens and then fails says why', async ({ page }) => {
  await giveMaterial(page, 'Suro refuses the first start slowly. Cells make energy from food.');
  await button(page, 'I know this. Go to its quiz').first().click();
  for (let n = 0; n < 3; n += 1) {
    await send(page, fine, answerBox(page));
  }
  await button(page, 'Go on').click();
  await expect(page.getByText('Suro is writing.')).toBeVisible();

  await page.reload();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not start the teaching of this objective.',
  );
  await expect(button(page, 'Go on')).toBeVisible();
});

test('after an objective with no quiz question, the next one is offered and no quiz is', async ({
  page,
}) => {
  await startTeaching(page, 'Suro asks no quiz on the first. Cells make energy from food.');
  await send(page, strong);
  await send(page, strong);

  await expect(choices(page)).toContainText('The next objective is “Objective O2”.');
  await expect(button(page, 'Start the quiz')).toHaveCount(0);
});

test('the last reply of a teaching shows once, also while the screen asks what comes next', async ({
  page,
}) => {
  await startTeaching(page);
  await send(page, strong);
  const isAsked = signal();
  const isReleased = signal();
  await page.route('**/teaching', async (route) => {
    isAsked.fire();
    await isReleased.fired;
    await route.continue();
  });

  await messageBox(page).fill('Suro rates this strong: the last answer.');
  await button(page, 'Send').click();
  await isAsked.fired;

  await expect(page.getByText('You wrote: Suro rates this strong: the last answer.')).toHaveCount(
    1,
  );
  isReleased.fire();
  await expect(button(page, 'Start the quiz')).toBeEnabled();
  await expect(page.getByText('You wrote: Suro rates this strong: the last answer.')).toHaveCount(
    1,
  );
});

test('the last reply of a teaching stays when the screen cannot ask what comes next', async ({
  page,
}) => {
  await startTeaching(page);
  await send(page, strong);
  await page.route('**/teaching', (route) => route.abort());

  await send(page, 'Suro rates this strong: the last answer.');

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await expect(learner(page).last()).toHaveText('Suro rates this strong: the last answer.');
  await expect(tutor(page).last()).toContainText('You wrote: Suro rates this strong');
  await expect(tutor(page)).toHaveCount(3);
  await expect(button(page, 'Start the quiz')).toBeEnabled();
});

test('the first reply on the next objective stays when the screen cannot ask what the server saved', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await expect(choices(page)).toBeVisible();
  await page.route('**/teaching', (route) => route.abort());

  await button(page, 'Go on').click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await expect(tutor(page).last()).toHaveText(firstMessage);
  await expect(messageBox(page)).toBeEditable();
  await expect(choices(page)).toHaveCount(0);
});

test('a new explanation stays when the screen cannot ask what the server saved', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  await expect(button(page, 'Skip this')).toBeVisible();
  const before = await tutor(page).count();
  await page.route('**/teaching', (route) => route.abort());

  await button(page, 'Skip this').click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await expect(tutor(page)).toHaveCount(before + 1);
  await expect(answerBox(page)).toBeEditable();
});

test('after an objective with no quiz question, a message whose refresh fails keeps the next one on offer', async ({
  page,
}) => {
  await startTeaching(page, 'Suro asks no quiz on the first. Cells make energy from food.');
  await send(page, strong);
  await send(page, strong);
  await expect(choices(page)).toContainText('The next objective is “Objective O2”.');
  await page.route('**/teaching', (route) => route.abort());

  await send(page, 'One more question.');

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await expect(learner(page).last()).toHaveText('One more question.');
  await expect(choices(page)).toContainText('The next objective is “Objective O2”.');
  await expect(button(page, 'Start the quiz')).toHaveCount(0);
});

test('after the last explanation, no empty question shows when the screen cannot ask what the server saved', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  await button(page, 'Skip this').click();
  await send(page, close, answerBox(page));
  await send(page, 'Where does it come from?', page.getByLabel('What is unclear to you'));
  await send(page, close, answerBox(page));
  await expect(button(page, 'Explain it again in full')).toBeEnabled();
  await page.route('**/teaching', (route) => route.abort());

  await button(page, 'Explain it again in full').click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await expect(page.getByRole('heading', { name: 'New question on Concept C1' })).toHaveCount(0);
});

test('a verdict on a try shows also when the screen gave up its wait for an older answer', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  // From here on, the server also waits for an answer whose judge call was lost.
  let isDown = true;
  let polls = 0;
  await page.route(/\/(teaching|gap\/answers)$/, async (route) => {
    const isPoll = route.request().method() === 'GET';
    const response = await route.fetch();
    const view = await response.json();
    if (!view.quiz.reading) {
      view.quiz.reading = true;
      view.quiz.read_again_at = '2026-01-01T00:00:00Z';
    }
    // The first view after the explanation arrives, and then the server is down for a while.
    if (isPoll && isDown && polls > 0) {
      await route.abort();
      return;
    }
    polls += isPoll ? 1 : 0;
    await route.fulfill({ response, json: view });
  });
  await button(page, 'Skip this').click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.', {
    timeout: 20_000,
  });
  isDown = false;

  await send(page, close, answerBox(page));

  await expect(page.getByLabel('What is unclear to you')).toBeVisible({ timeout: 10_000 });
  // The page still asks, because the lost answer never ends here.
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('when the connection drops while the quiz of a known objective opens, the screen waits for it', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await expect(choices(page)).toBeVisible();
  let known: { url: string; body: string } | null = null;
  await page.route('**/objectives/know', async (route) => {
    known = { url: route.request().url(), body: route.request().postData() ?? '' };
    await route.abort();
  });
  let looks = 0;
  await page.route('**/teaching', async (route) => {
    looks += 1;
    if (looks === 1) {
      // The network is still down.
      await route.abort();
      return;
    }
    if (looks === 2) {
      // Suro still opens the quiz.
      const response = await route.fetch();
      await route.fulfill({ response, json: { ...(await response.json()), writing: true } });
      return;
    }
    if (known !== null) {
      const { url, body } = known;
      known = null;
      const headers = { 'Content-Type': 'application/json' };
      await page.request.post(url, { data: body, headers });
    }
    await route.continue();
  });

  await button(page, 'I know this. Go to its quiz').click();

  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('when the quiz of a known objective does not open after a lost connection, the reason shows, also when Suro read an answer meanwhile', async ({
  page,
}) => {
  const failure = 'Suro could not open this quiz. Try again.';
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await expect(choices(page)).toBeVisible();
  let looksAfter = -1;
  await page.route('**/objectives/know', async (route) => {
    looksAfter = 0;
    await route.abort();
  });
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    looksAfter += looksAfter < 0 ? 0 : 1;
    const isDone = looksAfter > 4;
    view.writing = looksAfter > 0 && !isDone;
    view.failure = isDone ? failure : null;
    view.quiz.reading = !isDone;
    view.quiz.read_again_at = isDone ? null : '2026-01-01T00:00:00Z';
    await route.fulfill({ response, json: view });
  });
  await page.reload();
  await expect(results(page)).toContainText('Suro is reading one of your answers.');

  await button(page, 'I know this. Go to its quiz').click();

  await expect(page.getByRole('alert')).toHaveText(failure);
  await expect(button(page, 'Go on')).toBeEnabled();
});

test('a late poll from before a lost connection does not hide the quiz that opened', async ({
  page,
}) => {
  await startQuiz(page);
  await answerAll(page, [fine, fine, fine]);
  await expect(choices(page)).toBeVisible();
  const isCaught = signal();
  const isReleased = signal();
  let phase: 'reading' | 'hold' | 'opening' | 'done' = 'reading';
  let old = {};
  await page.route('**/teaching', async (route) => {
    const now = phase;
    if (now === 'hold') {
      phase = 'opening';
    } else if (now === 'opening') {
      phase = 'done';
    }
    const response = await route.fetch();
    let view = await response.json();
    if (now === 'opening') {
      // The first look after the click: Suro still opens the quiz.
      view = { ...old, writing: true };
    }
    if (now === 'reading') {
      view.quiz.reading = true;
      view.quiz.read_again_at = '2026-01-01T00:00:00Z';
    }
    if (now === 'hold') {
      // The poll that says that Suro is done reading.
      old = view;
      isCaught.fire();
      await isReleased.fired;
    }
    await route.fulfill({ response, json: view });
  });
  await page.route('**/objectives/know', async (route) => {
    // Suro opens the quiz, and only its reply is lost.
    await route.fetch();
    await route.abort();
  });
  await page.reload();
  await expect(results(page)).toContainText('Suro is reading one of your answers.');
  phase = 'hold';
  await isCaught.fired;
  await button(page, 'I know this. Go to its quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');

  const late = page.waitForResponse('**/teaching');
  isReleased.fire();
  await late;

  // Time for the screen to draw the late view, if it takes it.
  await page.waitForTimeout(300);
  await expect(answerBox(page)).toBeVisible();
  await expect(choices(page)).toHaveCount(0);
});
