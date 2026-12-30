import { expect } from '@playwright/test';
import type { Locator, Page } from '@playwright/test';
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
  startQuiz,
  startTeaching,
  toSessions,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

// A reload of the page while Suro answers a message, or after its reply failed.

const slow = 'Suro writes this slowly.';
const breaks = 'Suro breaks this reply. Suro writes this slowly.';
const wrong = 'Suro judges this reteach. Cells eat light.';
const fine = 'Cells make energy from food.';

function unclearBox(page: Page) {
  return page.getByLabel('What is unclear to you');
}

/** Works on the open idea C1, where Suro asks what is unclear. */
async function openIdea(page: Page) {
  await startQuiz(page);
  await answerAll(page, [wrong, fine, fine]);
  await page.getByRole('button', { name: 'Work on Concept C1 now' }).click();
  await expect(unclearBox(page)).toBeVisible();
}

/** Sends the text, and waits until the server writes. It gives the teaching's URL and the ID. */
async function sendSlow(page: Page, box: Locator, text: string) {
  const request = page.waitForRequest(/\/(teaching\/messages|gap\/explain)$/);
  await box.fill(text);
  await page.getByRole('button', { name: 'Send' }).click();
  const sent = await request;
  const teaching = sent.url().replace(/\/(teaching\/messages|gap\/explain)$/, '/teaching');
  await isWriting(page, teaching, true);
  return { teaching, id: sent.headers()['message-id'] };
}

test('what is unclear shows once after a reload, while Suro writes and after it', async ({
  page,
}) => {
  await openIdea(page);
  await sendSlow(page, unclearBox(page), slow);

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
  await sendSlow(page, unclearBox(page), breaks);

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
  const first = await sendSlow(page, messageBox(page), breaks);
  await expect(page.getByRole('alert')).toContainText('broke off');

  await page.reload();

  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue(breaks);
  await expect(learner(page)).toHaveCount(0);
  const second = await sendSlow(page, messageBox(page), breaks);
  expect(second.id).not.toBe(first.id);
});

test('a message whose reply fails after a reload and a visit to the list is back in the box', async ({
  page,
}) => {
  const name = newName();
  await startTeaching(page, named(name));
  const { teaching } = await sendSlow(page, messageBox(page), breaks);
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
  await sendSlow(page, messageBox(page), breaks);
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
  const { teaching, id } = await sendSlow(page, messageBox(page), slow);
  await isWriting(page, teaching, false);
  let isEnding = true;
  // The server saves the turns shortly before the reply counts as ended.
  await page.route('**/teaching', async (route) => {
    const answer = await route.fetch();
    const view = await answer.json();
    const ending = { writing: true, writing_message: slow, writing_message_id: id };
    await route.fulfill({ response: answer, json: isEnding ? { ...view, ...ending } : view });
  });

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(learner(page)).toHaveText([slow]);
  isEnding = false;
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
  await expect(learner(page)).toHaveText([slow]);
  await expect(messageBox(page)).toHaveValue('');
});

test('a failed message to the tutor is not in the box of the quiz after a reload', async ({
  page,
}) => {
  await endTeaching(page);
  await sendSlow(page, messageBox(page), breaks);
  await expect(page.getByRole('alert')).toContainText('broke off');
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(answerBox(page)).toBeVisible();

  await page.reload();

  await expect(answerBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});
