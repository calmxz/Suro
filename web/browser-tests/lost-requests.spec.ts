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
  learner,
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

test('a message that the learner sends again during its reply shows that one reply', async ({
  page,
}) => {
  await startTeaching(page);
  const api = await apiOf(page);
  await expect(messageBox(page)).toBeVisible();
  await breakAnswers(page, '**/teaching/messages');
  await page.route('**/teaching', (route) => route.abort());
  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.unroute('**/teaching/messages');
  await isWriting(page, `${api}/teaching`, true);
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(tutor(page)).toHaveCount(2);
  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a lost message does not show why an older one failed', async ({ page }) => {
  await startTeaching(page);
  await send(page, 'Suro breaks this reply.');
  await expect(page.getByRole('alert')).toContainText('broke off');
  await page.route('**/teaching/messages', (route) => route.abort());

  await send(page, 'What is a cell?');

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(messageBox(page)).toHaveValue('What is a cell?');
});

test('a lost second try does not show why the first try failed', async ({ page }) => {
  await startTeaching(page);
  await send(page, 'Suro breaks this reply.');
  await expect(page.getByRole('alert')).toContainText('broke off');
  await page.route('**/teaching/messages', (route) => route.abort());

  await page.getByRole('button', { name: 'Send' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(messageBox(page)).toHaveValue('Suro breaks this reply.');
});

test('a second try on its way does not show why the first try failed after a return', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  await send(page, 'Suro breaks this reply.');
  await expect(page.getByRole('alert')).toContainText('broke off');
  const heldRequest = await hold(page, '**/teaching/messages');
  await page.getByRole('button', { name: 'Send' }).click();
  await heldRequest();
  await toSessions(page);

  await openSession(page, name);

  await expect(messageBox(page)).toHaveValue('Suro breaks this reply.');
  await page.waitForTimeout(500);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a message that reaches Suro only after the learner sent it again is saved once', async ({
  page,
}) => {
  await startTeaching(page);
  const request = page.waitForRequest('**/teaching/messages');
  await page.route('**/teaching/messages', (route) => route.abort());
  await send(page, 'What is a cell?');
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  const first = await request;
  await page.unroute('**/teaching/messages');
  await page.getByRole('button', { name: 'Send' }).click();
  // The box empties once Suro has saved the reply.
  await expect(messageBox(page)).toHaveValue('');

  // The network delivers the first request now.
  const late = await page.request.post(first.url(), {
    headers: await first.allHeaders(),
    data: first.postData() ?? '',
  });
  expect(late.ok()).toBe(true);
  await page.reload();

  await expect(learner(page)).toHaveText(['What is a cell?']);
  await expect(tutor(page)).toHaveCount(2);
});

test('a second try that arrives late is saved once, also after the failure of the first try', async ({
  page,
}) => {
  await startTeaching(page);
  const request = page.waitForRequest('**/teaching/messages');
  await page.route('**/teaching/messages', (route) => route.abort());
  await page.route('**/teaching', (route) => route.abort());
  await send(page, 'What is a cell?');
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  const id = (await request).headers()['message-id'];
  await page.unroute('**/teaching');
  // The first try failed on the server while the page had no connection.
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    const failed = { failure: 'The first try failed.', failed_message_id: id };
    await route.fulfill({ response, json: { ...view, ...failed } });
  });
  const again = page.waitForRequest('**/teaching/messages');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toHaveText('The first try failed.');
  const second = await again;
  await page.unroute('**/teaching');
  await page.unroute('**/teaching/messages');

  // The network delivers the second try now.
  const late = await page.request.post(second.url(), {
    headers: await second.allHeaders(),
    data: second.postData() ?? '',
  });
  expect(late.ok()).toBe(true);
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(messageBox(page)).toHaveValue('');

  await expect(learner(page)).toHaveText(['What is a cell?']);
  await expect(tutor(page)).toHaveCount(2);
});

test('a lost message that the learner writes again after other words is saved once', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  const request = page.waitForRequest('**/teaching/messages');
  await page.route('**/teaching/messages', (route) => route.abort());
  await send(page, 'What is a cell?');
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  const lost = await request;
  await page.unroute('**/teaching/messages');
  await send(page, 'Go on.');
  await expect(learner(page)).toHaveText(['Go on.']);
  await toSessions(page);
  await openSession(page, name);
  await expect(learner(page)).toHaveText(['Go on.']);

  // The network delivers the lost message now.
  const late = await page.request.post(lost.url(), {
    headers: await lost.allHeaders(),
    data: lost.postData() ?? '',
  });
  expect(late.ok()).toBe(true);
  await send(page, 'What is a cell?');

  await expect(messageBox(page)).toHaveValue('');
  await expect(learner(page)).toHaveText(['Go on.', 'What is a cell?']);
});

test('the same words after a reply are a new message', async ({ page }) => {
  await startTeaching(page);

  await send(page, 'Go on.');
  await send(page, 'Go on.');

  await expect(learner(page)).toHaveText(['Go on.', 'Go on.']);
  await expect(tutor(page)).toHaveCount(3);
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
  await giveMaterial(page, `Suro breaks the first start. ${named(name)}`);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(page.getByRole('alert')).toContainText("Suro's reply broke off");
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
  const messageId = start?.request().headers()['message-id'];
  // The wait for the answer that Suro reads again gives up, while the start still runs.
  await page.route('**/teaching', (route) => route.abort());
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  await page.unroute('**/teaching');
  await page.route('**/teaching', async (route) => {
    const response = await route.fetch();
    const view = await response.json();
    const failed = { failure: 'The start failed.', failed_message_id: messageId };
    await route.fulfill({ response, json: { ...view, ...failed } });
  });

  await start?.abort();

  await expect(page.getByRole('alert')).toHaveText('The start failed.');
  await page.unroute('**/teaching');
});
