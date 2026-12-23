import { expect, test } from '@playwright/test';
import {
  answerBox,
  apiOf,
  breakAnswers,
  fourConcepts,
  giveMaterial,
  hold,
  isWriting,
  learner,
  leaveWhileSuroWrites,
  messageBox,
  named,
  newName,
  openSession,
  send,
  sessions,
  startQuiz,
  startTeaching,
  startWriting,
  strong,
  toSessions,
  tutor,
} from './support.ts';

// What the learner typed or sent in the teaching, after they went to the list and came back.
// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

test('a message whose reply fails while the learner is in the list waits in the box', async ({
  page,
}) => {
  const name = newName();
  const message = 'Suro breaks this reply. Suro writes this slowly.';
  await startTeaching(page, named(name));
  const teaching = await leaveWhileSuroWrites(page, message);
  await isWriting(page, teaching, false);

  await openSession(page, name);

  await expect(messageBox(page)).toHaveValue(message);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(learner(page)).toHaveCount(0);
});

test('a message whose reply fails after the learner came back waits in the box', async ({
  page,
}) => {
  const name = newName();
  const message = 'Suro breaks this reply. Suro writes this slowly.';
  await startTeaching(page, named(name));
  await leaveWhileSuroWrites(page, message);

  await openSession(page, name);

  await expect(learner(page)).toHaveText([message]);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(message);
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
});

test('a message that Suro saved while the learner was in the list is not in the box', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  const teaching = await leaveWhileSuroWrites(page, 'Suro writes this slowly.');
  await isWriting(page, teaching, false);

  await openSession(page, name);

  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a message that Suro saves after the learner came back leaves the box', async ({ page }) => {
  const name = newName();
  await startTeaching(page, named(name));
  await leaveWhileSuroWrites(page, 'Suro writes this slowly.');

  await openSession(page, name);

  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(messageBox(page)).not.toBeEditable();
  await expect(tutor(page).nth(1)).toContainText('What do cells make from food?');
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a message that the server gets only after the learner came back shows its reply', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  const heldRequest = await hold(page, '**/teaching/messages');
  await messageBox(page).fill('What is a cell?');
  await page.getByRole('button', { name: 'Send' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await expect(messageBox(page)).toHaveValue('What is a cell?');
  await expect(page.getByRole('alert')).toHaveCount(0);

  await held.continue();

  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a half-typed answer waits in its session', async ({ page }) => {
  const [name, other] = [newName(), newName()];
  await startTeaching(page, named(other));
  await startQuiz(page, named(name));
  await answerBox(page).fill('Half an ans');
  await toSessions(page);

  await openSession(page, other);
  await expect(messageBox(page)).toHaveValue('');
  await toSessions(page);
  await openSession(page, name);

  await expect(answerBox(page)).toHaveValue('Half an ans');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a half-typed answer does not become the answer of the next question', async ({ page }) => {
  const name = newName();
  await startQuiz(page, named(name));
  const api = await apiOf(page);
  await answerBox(page).fill('Half an ans');
  await toSessions(page);
  // The learner answers the question in another tab.
  const view = await (await page.request.get(`${api}/teaching`)).json();
  const answered = await page.request.post(`${api}/quiz/answers`, {
    data: { question_id: view.quiz.question.id, text: 'A whole answer.' },
  });
  expect(answered.ok()).toBe(true);

  await openSession(page, name);

  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await expect(answerBox(page)).toHaveValue('');
});

test('an answer that Suro refuses after the learner came back waits in the box with the reason', async ({
  page,
}) => {
  const name = newName();
  await startQuiz(page, named(name));
  const heldRequest = await hold(page, '**/quiz/answers');
  await answerBox(page).fill('My answer.');
  await page.getByRole('button', { name: 'Send' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await expect(answerBox(page)).toHaveValue('My answer.');
  await expect(page.getByRole('alert')).toHaveCount(0);

  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
  await expect(answerBox(page)).toHaveValue('My answer.');
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
});

test('a first start that fails while the learner is in the list says so when they come back', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, `Suro refuses the first start slowly. ${named(name)}`);
  const api = await apiOf(page);
  await startWriting(page, page.getByRole('button', { name: 'Start learning' }));
  await toSessions(page);
  await isWriting(page, `${api}/teaching`, false);

  await openSession(page, name);

  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not start the teaching of this objective.',
  );
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});

test('an answer that was saved leaves no alert after a return', async ({ page }) => {
  const name = newName();
  await startQuiz(page, named(name));
  await breakAnswers(page, '**/quiz/answers');
  await page.route('**/teaching', (route) => route.abort());
  await answerBox(page).fill('My answer.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await page.unroute('**/teaching');
  await toSessions(page);

  await openSession(page, name);

  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
  await expect(answerBox(page)).toHaveValue('');
  await page.waitForTimeout(500);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a reply that ends after the learner came back shows the message once', async ({ page }) => {
  const name = newName();
  await startTeaching(page, named(name));
  await leaveWhileSuroWrites(page, 'Suro writes this slowly.');
  await openSession(page, name);
  await expect(page.getByText('Suro is writing.')).toBeVisible();
  // The next poll of the screen hangs, so only the end of the reply can bring the view.
  let polls = 0;
  await page.route('**/teaching', (route) => {
    polls += 1;
    return polls === 1 ? undefined : route.continue();
  });

  await expect(tutor(page)).toHaveCount(2);
  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
});

test('an older failure goes when the message after it gets its reply', async ({ page }) => {
  const name = newName();
  await startTeaching(page, named(name));
  await send(page, 'Suro breaks this reply.');
  await expect(page.getByRole('alert')).toContainText('broke off');
  const heldRequest = await hold(page, '**/teaching/messages');
  await messageBox(page).fill('What is a cell?');
  await page.getByRole('button', { name: 'Send' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await expect(messageBox(page)).toHaveValue('What is a cell?');

  await held.continue();

  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a refused click does not hide why an older message failed', async ({ page }) => {
  await startTeaching(page, fourConcepts);
  await send(page, strong);
  await send(page, strong);
  const openFirst = () => sessions(page).getByRole('button', { name: 'Open' }).first().click();
  const heldRequest = await hold(page, '**/teaching/messages');
  await messageBox(page).fill('My message.');
  await page.getByRole('button', { name: 'Send' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openFirst();
  await page.route('**/teaching/offer', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Not now.' } }),
  );
  await page.getByRole('button', { name: 'Go on learning' }).click();
  await expect(page.getByRole('alert')).toHaveText('Not now.');
  await toSessions(page);
  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await openFirst();

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
  await expect(messageBox(page)).toHaveValue('My message.');
});
