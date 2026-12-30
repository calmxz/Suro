import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerAll,
  answerBox,
  endTeaching,
  isWriting,
  learner,
  messageBox,
  named,
  newName,
  openSession,
  send,
  sendUntilWriting,
  startQuiz,
  startTeaching,
  toSessions,
  tutor,
  unclearBox,
} from './support.ts';
import { test } from './worker.ts';

// A reload of the page while Suro answers a message, or after its reply failed.

const slow = 'Suro writes this slowly.';
const breaks = 'Suro breaks this reply. Suro writes this slowly.';
const breaksAtOnce = 'Suro breaks this reply.';
const wrong = 'Suro judges this reteach. Cells eat light.';
const fine = 'Cells make energy from food.';

/** Works on the open idea C1, where Suro asks what is unclear. */
async function openIdea(page: Page) {
  await startQuiz(page);
  await answerAll(page, [wrong, fine, fine]);
  await page.getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await expect(unclearBox(page)).toBeVisible();
}

/** Sends a message, and waits until its reply has ended. It gives the ID of the request. */
async function sendForId(page: Page, text: string) {
  const request = page.waitForRequest('**/teaching/messages');
  await send(page, text);
  return (await request).headers()['message-id'];
}

test('what is unclear shows once after a reload, while Suro writes and after it', async ({
  page,
}) => {
  await openIdea(page);
  await sendUntilWriting(page, unclearBox(page), slow);

  await page.reload();

  const mine = learner(page).filter({ hasText: slow });
  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(mine).toHaveCount(1);
  // The message was there before the end of the reply.
  await expect(page.getByText('Suro is writing.')).toBeVisible({ timeout: 1 });
  await expect(tutor(page).last()).toContainText('Try 2');
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
  await expect(mine).toHaveCount(1);
  await expect(answerBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('what is unclear is back in its box with the reason when the reply fails after a reload', async ({
  page,
}) => {
  await openIdea(page);
  await sendUntilWriting(page, unclearBox(page), breaks);

  await page.reload();

  const mine = learner(page).filter({ hasText: breaks });
  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(mine).toHaveCount(1);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(unclearBox(page)).toHaveValue(breaks);
  await expect(mine).toHaveCount(0);
});

test('a reply to "Skip this" that fails after a reload shows the reason and no message', async ({
  page,
}) => {
  await openIdea(page);
  const before = await learner(page).count();
  const reason = 'Suro cannot reply to this. Write what is unclear to you instead.';
  let isWritingNow = true;
  // The scripted server fails no request without a text.
  await page.route('**/teaching', async (route) => {
    const answer = await route.fetch();
    const view = await answer.json();
    const failed = { failure: reason, failed_message_id: crypto.randomUUID() };
    const json = { ...view, ...(isWritingNow ? { writing: true } : failed) };
    await route.fulfill({ response: answer, json });
  });

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  isWritingNow = false;
  await expect(page.getByRole('alert')).toHaveText(reason);
  await expect(learner(page)).toHaveCount(before);
  await expect(unclearBox(page)).toHaveValue('');
});

test('a message whose reply failed before the reload is back in the box, and is a new request', async ({
  page,
}) => {
  await startTeaching(page);
  const first = await sendForId(page, breaksAtOnce);
  await expect(page.getByRole('alert')).toContainText('broke off');

  await page.reload();

  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(breaksAtOnce);
  await expect(learner(page)).toHaveCount(0);
  const second = await sendForId(page, breaksAtOnce);
  expect(second).not.toBe(first);
});

test('a message whose reply fails after a reload and a visit to the list is back in the box', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  const teaching = await sendUntilWriting(page, messageBox(page), breaks);
  await page.reload();
  await expect(learner(page)).toHaveText([breaks]);
  await toSessions(page);
  await isWriting(page, teaching, false);

  await openSession(page, name);

  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(breaks);
});

test('a failed message that the learner deleted stays deleted after a visit to the list', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  await send(page, breaksAtOnce);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await messageBox(page).fill('');
  await toSessions(page);

  await openSession(page, name);

  await expect(tutor(page)).toHaveCount(1);
  await expect(messageBox(page)).toHaveValue('');
});

test('a message that Suro saved shows once while the view still says that Suro writes', async ({
  page,
}) => {
  await startTeaching(page);
  const id = await sendForId(page, fine);
  await expect(tutor(page)).toHaveCount(2);
  let isEnding = true;
  // The server saves the turns shortly before the reply counts as ended.
  await page.route('**/teaching', async (route) => {
    const answer = await route.fetch();
    const view = await answer.json();
    const ending = { writing: true, writing_message: fine, writing_message_id: id };
    await route.fulfill({ response: answer, json: isEnding ? { ...view, ...ending } : view });
  });

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(learner(page)).toHaveText([fine]);
  isEnding = false;
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
  await expect(learner(page)).toHaveText([fine]);
  await expect(messageBox(page)).toHaveValue('');
});

test('a failed message to the tutor is not in the box of the quiz after a reload', async ({
  page,
}) => {
  await endTeaching(page);
  await send(page, breaksAtOnce);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(answerBox(page)).toBeVisible();

  await page.reload();

  await expect(answerBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a message that fails in another tab is in the empty box of a session that was open before', async ({
  page,
  context,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  await toSessions(page);
  const other = await context.newPage();
  await other.goto('/');
  await openSession(other, name);
  await sendUntilWriting(other, messageBox(other), breaks);

  await openSession(page, name);

  await expect(learner(page)).toHaveText([breaks]);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(breaks);
});

test('a message that failed in another tab is in the empty box when the session opens again', async ({
  page,
  context,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  await toSessions(page);
  const other = await context.newPage();
  await other.goto('/');
  await openSession(other, name);
  await send(other, breaksAtOnce);
  await expect(other.getByRole('alert')).toContainText('broke off');

  await openSession(page, name);

  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(breaksAtOnce);
});
