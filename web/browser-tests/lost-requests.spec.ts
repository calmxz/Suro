import { expect, test } from '@playwright/test';
import type { Route } from '@playwright/test';
import {
  answerAll,
  answerBox,
  apiOf,
  breakAnswers,
  fourConcepts,
  giveMaterial,
  hasState,
  hold,
  isWriting,
  leaveWhileSuroWrites,
  loseAnswers,
  messageBox,
  named,
  newName,
  openSession,
  send,
  sessions,
  settled,
  startQuiz,
  startTeaching,
  strong,
  toSessions,
  tutor,
} from './support.ts';

const close = 'Suro judges this probe. Cells make energy.';
const fine = 'Cells make energy from food.';

// Requests of the teaching whose answer was lost or late, mostly while the learner was away.
// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

// A return must free the screen soon, and not only at a time limit.
const soon = { timeout: 4000 };

test('a text that the learner wrote after a lost reply stays when Suro saves that reply', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  // Suro gets the message, and the screen loses the connection.
  await page.route('**/teaching/messages', async (route) => {
    void route.fetch().catch(() => null);
    await route.abort();
  });
  await page.route('**/teaching', (route) => route.abort());
  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await messageBox(page).fill('My next message.');
  await toSessions(page);

  await openSession(page, name);

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('My next message.');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a reply on a dead connection shows when the learner comes back', async ({ page }) => {
  const name = newName();
  await startTeaching(page, named(name));
  await loseAnswers(page, '**/teaching/messages');
  await leaveWhileSuroWrites(page, 'Suro writes this slowly.');

  await openSession(page, name);

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('');
  await expect(messageBox(page)).toBeEditable();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a reply that failed on a dead connection says so when the learner comes back', async ({
  page,
}) => {
  const name = newName();
  const message = 'Suro breaks this reply. Suro writes this slowly.';
  await startTeaching(page, named(name));
  await loseAnswers(page, '**/teaching/messages');
  const teaching = await leaveWhileSuroWrites(page, message);
  await isWriting(page, teaching, false);

  await openSession(page, name);

  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(message);
  await expect(messageBox(page)).toBeEditable();
});

test('a late view does not take the next question away', async ({ page }) => {
  const name = newName();
  await startQuiz(page, named(name));
  const heldRequest = await hold(page, '**/quiz/answers');
  await answerBox(page).fill('My answer.');
  await page.getByRole('button', { name: 'Send' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await expect(answerBox(page)).toHaveValue('My answer.');
  // The first try is refused. The screen reads the server for it, and that view comes late.
  let late: Route | undefined;
  await page.route('**/teaching', (route) => {
    late = route;
  });
  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });
  await expect.poll(() => late).toBeDefined();
  const old = await late?.fetch();
  await page.unroute('**/quiz/answers');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await answerBox(page).fill('Next');
  const answered = page.waitForResponse('**/teaching');
  await late?.fulfill({ response: old });
  await settled(page, answered);

  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await expect(answerBox(page)).toHaveValue('Next');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a saved message leaves the box also after a refused second try', async ({ page }) => {
  const name = newName();
  await startTeaching(page, named(name));
  const api = await apiOf(page);
  await expect(messageBox(page)).toBeVisible();
  await breakAnswers(page, '**/teaching/messages');
  await page.route('**/teaching', (route) => route.abort());
  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.unroute('**/teaching/messages');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toContainText('Suro is still working on a reply');
  await toSessions(page);
  await isWriting(page, `${api}/teaching`, false);

  await openSession(page, name);

  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('');
});

test('a second failure in a row on a dead connection says so', async ({ page }) => {
  const name = newName();
  const message = 'Suro breaks this reply. Suro writes this slowly.';
  await startTeaching(page, named(name));
  await messageBox(page).fill('Suro breaks this reply.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toContainText('broke off');
  await loseAnswers(page, '**/teaching/messages');
  const teaching = await leaveWhileSuroWrites(page, message);
  await isWriting(page, teaching, false);

  await openSession(page, name);

  await expect(page.getByRole('alert')).toContainText('broke off', soon);
  await expect(messageBox(page)).toHaveValue(message);
  await expect(messageBox(page)).toBeEditable(soon);
});

test('a message that never reached Suro leaves the screen free after a return', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  await hold(page, '**/teaching/messages');
  await messageBox(page).fill('What is a cell?');
  await page.getByRole('button', { name: 'Send' }).click();
  await toSessions(page);

  await openSession(page, name);

  await expect(messageBox(page)).toHaveValue('What is a cell?');
  await expect(messageBox(page)).toBeEditable(soon);
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled(soon);
});

test('a first start that never reached Suro can be sent again after a return', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  // Only the first start is lost.
  let starts = 0;
  await page.route('**/teaching/start', (route) => {
    starts += 1;
    return starts === 1 ? undefined : route.continue();
  });
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await toSessions(page);

  await openSession(page, name);

  await page.getByRole('button', { name: 'Start learning' }).click(soon);
  await expect(tutor(page)).toHaveCount(1);
});

test('a click with no text on a dead connection does not hold the screen after a return', async ({
  page,
}) => {
  await startTeaching(page, fourConcepts);
  await send(page, strong);
  await send(page, strong);
  const api = await apiOf(page);
  await loseAnswers(page, '**/teaching/offer');
  await page.getByRole('button', { name: 'Go on learning' }).click();
  await hasState(page, `${api}/teaching`, 'teaching');
  await toSessions(page);

  await sessions(page).getByRole('button', { name: 'Open' }).first().click();

  await expect(messageBox(page)).toBeEditable(soon);
  await expect(page.getByRole('region', { name: 'The quiz' })).toHaveCount(0, soon);
});

test('an old failure is not the end of a start that is on its way', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, `Suro refuses the first start. ${named(name)}`);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(page.getByRole('alert')).toContainText('Suro could not start');
  await page.getByRole('button', { name: 'Back to the objectives' }).click();
  const heldRequest = await hold(page, '**/teaching/start');
  await page.getByRole('button', { name: 'Start learning' }).click();
  await heldRequest();
  await toSessions(page);

  await openSession(page, name);
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
  await page.waitForTimeout(1000);

  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a lost message says nothing on the question that came after it', async ({ page }) => {
  await startTeaching(page);
  await send(page, strong);
  await send(page, strong);
  await expect(page.getByRole('button', { name: 'Start the quiz' })).toBeVisible();
  await page.route('**/teaching/messages', (route) => route.abort());
  await page.route('**/teaching', (route) => route.abort());
  await messageBox(page).fill('One more thing.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(answerBox(page)).toBeVisible();
  await toSessions(page);

  await sessions(page).getByRole('button', { name: 'Open' }).first().click();

  await expect(answerBox(page)).toBeVisible();
  await page.waitForTimeout(500);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a reply that a restart of the server lost says so', async ({ page }) => {
  const name = newName();
  const message = 'Suro breaks this reply. Suro writes this slowly.';
  await startTeaching(page, named(name));
  await loseAnswers(page, '**/teaching/messages');
  const teaching = await leaveWhileSuroWrites(page, message);
  await openSession(page, name);
  await expect(page.getByText('Suro is writing.')).toBeVisible();
  // A new server knows neither the reply nor its failure.
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    await route.fulfill({ response, json: { ...view, writing: false, failure: null } });
  });

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(messageBox(page)).toHaveValue(message);
  // The next test needs the one step of the owner.
  await isWriting(page, teaching, false);
});

test('a reply that starts after the learner came back shows, also when its connection breaks', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  const heldRequest = await hold(page, '**/teaching/messages');
  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await expect(messageBox(page)).toHaveValue('Suro writes this slowly.');

  void held.fetch().catch(() => null);
  await isWriting(
    page,
    held
      .request()
      .url()
      .replace(/\/messages$/, ''),
    true,
  );
  await held.abort();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a start that failed says why, also when an outage hid the end of another wait', async ({
  page,
}) => {
  const brokenSlowly = 'Suro judges this slowly, and Suro breaks this judge. Cells make energy.';
  await startQuiz(page);
  await answerAll(page, [close, fine, fine]);
  await page.getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await page.getByRole('button', { name: 'Skip this' }).click();
  await send(page, brokenSlowly, answerBox(page));
  await expect(page.getByText('Suro could not check your answer.')).toBeVisible();
  await page.getByRole('button', { name: 'Come back to this later' }).click();
  let start: Route | undefined;
  await page.route('**/teaching/start', (route) => {
    start = route;
  });
  await page.getByRole('button', { name: 'Read again' }).click();
  await page.getByRole('button', { name: 'Go on' }).click();
  await expect.poll(() => start).toBeDefined();
  // The wait for the answer that Suro reads again gives up, while the start still runs.
  await page.route('**/teaching', (route) => route.abort());
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    await route.fulfill({ response, json: { ...view, failure: 'The start failed.' } });
  });

  await start?.abort();

  await expect(page.getByRole('alert')).toHaveText('The start failed.');
  await page.unroute('**/teaching');
});
