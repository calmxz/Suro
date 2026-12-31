import { expect } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import {
  answerBox,
  changeBox,
  give,
  giveFailing,
  giveMaterial,
  hasState,
  hold,
  loseFirst,
  messageBox,
  named,
  newName,
  openSession,
  sendDeletion,
  session,
  sessions,
  settled,
  toSessions,
  unique,
} from './support.ts';
import { test } from './worker.ts';

test('a late answer about a session does not take the learner away from the list', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, /\/api\/materials\/\d+$/);
  await toSessions(page);
  await session(page, name).getByRole('button', { name: 'Open' }).click();
  const held = await heldRequest();
  await expect(page.getByRole('status')).toHaveText('Suro is opening your session.');

  await toSessions(page);
  // The last answer of the opening is that of the teaching.
  const answered = page.waitForResponse('**/teaching');
  await held.continue();
  await settled(page, answered);

  await expect(session(page, name)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start learning' })).toHaveCount(0);
});

test('a late quiz of an objective does not take the learner away from the list', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/know');
  await page.getByRole('button', { name: 'I know this' }).first().click();
  const held = await heldRequest();
  await toSessions(page);

  const answered = page.waitForResponse('**/objectives/know');
  await held.continue();
  await settled(page, answered);

  await expect(session(page, name)).toBeVisible();
  await expect(answerBox(page)).toHaveCount(0);
});

test('a late answer about a new material shows it in the list and opens nothing', async ({
  page,
}) => {
  const [first, second] = [newName(), newName()];
  await giveMaterial(page, named(first));
  const heldRequest = await hold(page, '**/api/materials/text');
  await give(page, named(second));
  const held = await heldRequest();
  await page.getByRole('button', { name: 'Start learning' }).click();
  // The reply holds the one step of the owner.
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(session(page, first)).toBeVisible();
  const count = await sessions(page).getByRole('listitem').count();

  const answered = page.waitForResponse('**/api/materials/text');
  await held.continue();
  await settled(page, answered);

  await expect(sessions(page).getByRole('listitem')).toHaveCount(count + 1);
  await expect(session(page, first)).toBeVisible();
  // The form keeps the text until Suro has read it, so a failure needs no new paste.
  const box = page.getByLabel('Or paste the text');
  await expect(box).toHaveValue(new RegExp(second));
  await sessions(page).getByRole('listitem').first().getByRole('button', { name: 'Open' }).click();
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
  await expect(box).toHaveValue('');
});

test('a late answer about a material keeps the text that the learner typed after it', async ({
  page,
}) => {
  await giveMaterial(page);
  const heldRequest = await hold(page, '**/api/materials/text');
  await give(page, unique('Cells make energy from food.'));
  const held = await heldRequest();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(sessions(page).getByRole('listitem').first()).toBeVisible();
  const count = await sessions(page).getByRole('listitem').count();
  const box = page.getByLabel('Or paste the text');
  await box.fill('My next material.');

  const answered = page.waitForResponse('**/api/materials/text');
  await held.continue();
  await settled(page, answered);

  await expect(box).toHaveValue('My next material.');
  // Until the list has the new session, its first one is the old session.
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count + 1);
  await sessions(page).getByRole('listitem').first().getByRole('button', { name: 'Open' }).click();
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
  await expect(box).toHaveValue('My next material.');
});

test('a late answer about one material leaves the screen to the material that the learner gave after it', async ({
  page,
}) => {
  await giveMaterial(page);
  const held: Array<Route> = [];
  await page.route('**/api/materials/text', (route) => {
    held.push(route);
  });
  await give(page, 'The first material.');
  await expect.poll(() => held.length).toBe(1);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await give(page, 'The second material.');
  await expect.poll(() => held.length).toBe(2);

  const first = page.waitForResponse('**/api/materials/text');
  await held[0]?.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });
  await settled(page, first);

  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeDisabled();
  await expect(page.getByLabel('Or paste the text')).toHaveValue('The second material.');

  await held[1]?.fulfill({ status: 409, json: { detail: 'Suro is still busy.' } });

  await expect(page.getByRole('alert')).toHaveText('Suro is still busy.');
  await expect(page.getByLabel('Or paste the text')).toHaveValue('The second material.');
});

test('a new material whose late answer is lost can be in the list', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/api/materials/text');
  await give(page, unique('Suro fails this reading.'));
  const held = await heldRequest();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(session(page, name)).toBeVisible();
  const count = await sessions(page).getByRole('listitem').count();

  // Suro takes the material, and its answer is lost.
  await held.fetch();
  await held.abort();

  await expect(page.getByRole('status')).toHaveText(
    'Suro did not answer about the material that you gave. Look for it in your sessions, or give it again.',
  );
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count + 1);
});

test('a late answer about a deletion does not stop the material that the learner gives', async ({
  page,
}) => {
  const name = await giveFailing(page);
  let deletion: Route | undefined;
  await page.route('**/api/materials/*', (route) => {
    if (route.request().method() !== 'DELETE') {
      return route.fallback();
    }
    deletion = route;
  });
  const givenRequest = await hold(page, '**/api/materials/text');
  await sendDeletion(page, name);
  await expect.poll(() => deletion).toBeDefined();
  await give(page, unique('Cells make energy from food.'));
  const given = await givenRequest();

  await deletion?.continue();
  await expect(session(page, name)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeDisabled();
  await given.continue();

  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});

test('a late answer about a deletion keeps the refusal of the next material', async ({ page }) => {
  const name = await giveFailing(page);
  const deletionRequest = await hold(page, /\/api\/materials\/\d+$/);
  await sendDeletion(page, name);
  const deletion = await deletionRequest();
  await page.getByLabel('Upload a file or photos').setInputFiles({
    name: 'notes.docx',
    mimeType: 'application/pdf',
    buffer: Buffer.from('Notes.'),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expect(page.getByRole('alert')).toContainText('Suro cannot open this type of file.');

  await deletion.continue();

  await expect(session(page, name)).toHaveCount(0);
  await expect(page.getByRole('alert')).toContainText('Suro cannot open this type of file.');
  expect(new URL(page.url()).search).toBe('');
});

test('a late refusal of a new material shows in the list', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/api/materials/text');
  await give(page, 'Another material.');
  const held = await heldRequest();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await toSessions(page);

  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await expect(page.getByRole('status')).toHaveText(
    'Suro did not take the material that you gave. Suro is busy.',
  );
  await expect(session(page, name)).toBeVisible();
});

test('an answer about a session does not take the cursor out of the next material', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  await toSessions(page);
  const heldRequest = await hold(page, '**/archived');
  await session(page, name).getByRole('button', { name: 'Archive' }).click();
  const held = await heldRequest();
  await page.getByLabel('Or paste the text').click();

  await held.continue();

  await expect(session(page, name)).toBeHidden();
  await expect(page.getByLabel('Or paste the text')).toBeFocused();
});

/** Archives a session while Suro takes a new material, and holds both requests. */
async function archiveDuringGive(page: Page) {
  const name = newName();
  await giveMaterial(page, named(name));
  const givenRequest = await hold(page, '**/api/materials/text');
  await give(page, unique('Cells make energy from food.'));
  const given = await givenRequest();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  const heldRequest = await hold(page, '**/archived');
  await session(page, name).getByRole('button', { name: 'Archive' }).click();
  return { name, given, archived: await heldRequest() };
}

test('a late answer about a session does not take a new material out of the list', async ({
  page,
}) => {
  const { name, given, archived } = await archiveDuringGive(page);
  // The server answers before it has the new material, and the answer is slow on its way.
  const old = await archived.fetch();
  const count = await sessions(page).getByRole('listitem').count();
  await given.continue();
  // The new material is in the list, and the archived session is not.
  await expect(session(page, name)).toBeHidden();
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count);

  const answered = page.waitForResponse('**/archived');
  await archived.fulfill({ response: old });
  await settled(page, answered);

  await expect(sessions(page).getByRole('listitem')).toHaveCount(count);
  await expect(session(page, name)).toBeHidden();
});

test('a new material shows when the list was on its way while a late answer came', async ({
  page,
}) => {
  const { name, given, archived } = await archiveDuringGive(page);
  const old = await archived.fetch();
  const count = await sessions(page).getByRole('listitem').count();
  const firstList = await loseFirst(page, '**/api/materials');
  await given.continue();
  await firstList();

  await archived.fulfill({ response: old });

  await expect(session(page, name)).toBeHidden();
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count);
});

test('an archived session leaves the list, also when the list then does not load again', async ({
  page,
}) => {
  const { name, given, archived } = await archiveDuringGive(page);
  const count = await sessions(page).getByRole('listitem').count();
  await given.continue();
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count + 1);
  await page.route('**/api/materials', (route) => route.abort());

  await archived.continue();

  await expect(page.getByRole('alert')).toContainText('Suro could not show your sessions.');
  await expect(session(page, name)).toBeHidden();
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count);
});

test('a list that loads again takes away the message that it could not load', async ({ page }) => {
  const { name, given, archived } = await archiveDuringGive(page);
  const count = await sessions(page).getByRole('listitem').count();
  await page.route('**/api/materials', (route) => route.abort(), { times: 1 });
  await given.continue();
  await expect(page.getByRole('alert')).toContainText('Suro could not show your sessions.');

  await archived.continue();

  await expect(session(page, name)).toBeHidden();
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('an old answer in the same instant as a newer one does not leave the review waiting', async ({
  page,
}) => {
  // The page holds each answer about the material, so that two can arrive in one instant.
  await page.addInitScript(`
    window.held = [];
    const ask = window.fetch;
    window.fetch = async (url, init) => {
      const answer = await ask(url, init);
      if (!window.isHolding || !/materials\\/\\d+$/.test(String(url))) return answer;
      const body = await answer.json();
      await new Promise((release) => window.held.push({ state: body.change.state, release }));
      return { ok: true, status: 200, type: 'cors', json: async () => body };
    };
  `);
  const states = async () => page.evaluate<Array<string>>('held.map(({ state }) => state)');
  const waiting = page.getByText('Suro is changing the objectives.');
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('Suro joins them, please.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  const change = await heldRequest();
  await toSessions(page);
  // Suro takes the request while the learner is away, and works on it until isDone.
  let isDone = false;
  await page.route(/\/api\/materials\/\d+$/, async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replace(/"state":"changed"/, () =>
      isDone ? '"state":"changed"' : '"state":"running"',
    );
    await route.fulfill({ response, body });
  });
  const taken = await change.fetch();
  await openSession(page, name);
  await expect(waiting).toBeVisible();
  await page.evaluate('isHolding = true');
  // The screen polls, and it also asks once when it learns how the earlier request ended.
  await expect.poll(states).toEqual(['running']);
  await change.fulfill({ response: taken });
  await expect.poll(states).toEqual(['running', 'running']);
  // Until the server is done too, its own answer is still "running", and the page would hold that.
  await hasState(page, change.request().url().replace('/objectives/change', ''), 'changed');
  isDone = true;
  // The poll asks again.
  await page.evaluate('held.shift().release()');
  await expect.poll(states).toEqual(['running', 'changed']);

  await page.evaluate('isHolding = false; held[1].release(); held[0].release()');

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(waiting).toHaveCount(0);
});

test('the review takes away the message that Suro did not answer when the change then comes', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('Suro joins them, please.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  const change = await heldRequest();
  await toSessions(page);
  // Suro takes the request while the learner is away, and works on it until isDone.
  let isDone = false;
  let isLost = false;
  await page.route(/\/api\/materials\/\d+$/, async (route) => {
    if (isLost) {
      await route.abort();
      return;
    }
    const response = await route.fetch();
    const body = (await response.text()).replace(/"state":"changed"/, () =>
      isDone ? '"state":"changed"' : '"state":"running"',
    );
    await route.fulfill({ response, body });
  });
  await change.fetch();
  await openSession(page, name);
  await expect(page.getByText('Suro is changing the objectives.')).toBeVisible();
  isLost = true;
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.');
  isLost = false;
  // The screen asks once more when it learns that the earlier request got no answer.
  const answered = page.waitForResponse(/\/api\/materials\/\d+$/);
  await change.abort();
  await answered;
  isDone = true;
  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
});
