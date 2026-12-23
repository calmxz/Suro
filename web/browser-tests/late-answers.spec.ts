import { expect, test } from '@playwright/test';
import type { Route } from '@playwright/test';
import {
  answerBox,
  give,
  giveMaterial,
  messageBox,
  named,
  newName,
  session,
  sessions,
  settled,
  toSessions,
  unique,
} from './support.ts';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

test('a late answer about a session does not take the learner away from the list', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  let held: Route | undefined;
  await page.route(/\/api\/materials\/\d+$/, (route) => {
    held = route;
  });
  await toSessions(page);
  await session(page, name).getByRole('button', { name: 'Open' }).click();
  await expect.poll(() => held).toBeDefined();
  await expect(page.getByRole('status')).toHaveText('Suro is opening your session.');

  await toSessions(page);
  // The last answer of the opening is that of the teaching.
  const answered = page.waitForResponse('**/teaching');
  await held?.continue();
  await settled(page, answered);

  await expect(session(page, name)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start learning' })).toHaveCount(0);
});

test('a late quiz of an objective does not take the learner away from the list', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  let held: Route | undefined;
  await page.route('**/objectives/know', (route) => {
    held = route;
  });
  await page.getByRole('button', { name: 'I know this' }).first().click();
  await expect.poll(() => held).toBeDefined();
  await toSessions(page);

  const answered = page.waitForResponse('**/objectives/know');
  await held?.continue();
  await settled(page, answered);

  await expect(session(page, name)).toBeVisible();
  await expect(answerBox(page)).toHaveCount(0);
});

test('a late answer about a new material shows it in the list and opens nothing', async ({
  page,
}) => {
  const [first, second] = [newName(), newName()];
  await giveMaterial(page, named(first));
  let held: Route | undefined;
  await page.route('**/api/materials/text', (route) => {
    held = route;
  });
  await give(page, unique(named(second)));
  await expect.poll(() => held).toBeDefined();
  await page.getByRole('button', { name: 'Start learning' }).click();
  // The reply holds the one step of the owner.
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(session(page, first)).toBeVisible();
  const count = await sessions(page).getByRole('listitem').count();

  const answered = page.waitForResponse('**/api/materials/text');
  await held?.continue();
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
  let held: Route | undefined;
  await page.route('**/api/materials/text', (route) => {
    held = route;
  });
  await give(page, unique('Cells make energy from food.'));
  await expect.poll(() => held).toBeDefined();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  const box = page.getByLabel('Or paste the text');
  await box.fill('My next material.');

  const answered = page.waitForResponse('**/api/materials/text');
  await held?.continue();
  await settled(page, answered);

  await expect(box).toHaveValue('My next material.');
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
  let held: Route | undefined;
  await page.route('**/api/materials/text', (route) => {
    held = route;
  });
  await give(page, unique('Suro fails this split.'));
  await expect.poll(() => held).toBeDefined();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(session(page, name)).toBeVisible();
  const count = await sessions(page).getByRole('listitem').count();

  // Suro takes the material, and its answer is lost.
  await held?.fetch();
  await held?.abort();

  await expect(page.getByRole('status')).toHaveText(
    'Suro did not answer about the material that you gave. Look for it in your sessions, or give it again.',
  );
  await expect(sessions(page).getByRole('listitem')).toHaveCount(count + 1);
});

test('a late answer about a deletion does not stop the material that the learner gives', async ({
  page,
}) => {
  await page.goto('/');
  await give(page, unique('Suro fails this split.'));
  await expect(page.getByRole('alert')).toContainText('Suro could not finish reading');
  const failed = sessions(page).getByRole('listitem').first();
  const name = (await failed.getByRole('heading').textContent()) ?? '';
  let deletion: Route | undefined;
  await page.route('**/api/materials/*', (route) => {
    if (route.request().method() !== 'DELETE') {
      return route.fallback();
    }
    deletion = route;
  });
  let given: Route | undefined;
  await page.route('**/api/materials/text', (route) => {
    given = route;
  });
  await failed.getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(name);
  await page.getByRole('button', { name: 'Delete for good' }).click();
  await expect.poll(() => deletion).toBeDefined();
  await give(page, unique('Cells make energy from food.'));
  await expect.poll(() => given).toBeDefined();

  await deletion?.continue();
  await expect(session(page, name)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeDisabled();
  await given?.continue();

  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});

test('a late answer about a deletion keeps the refusal of the next material', async ({ page }) => {
  await page.goto('/');
  await give(page, unique('Suro fails this split.'));
  await expect(page.getByRole('alert')).toContainText('Suro could not finish reading');
  const failed = sessions(page).getByRole('listitem').first();
  const name = (await failed.getByRole('heading').textContent()) ?? '';
  let deletion: Route | undefined;
  await page.route(/\/api\/materials\/\d+$/, (route) => {
    deletion = route;
  });
  await failed.getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(name);
  await page.getByRole('button', { name: 'Delete for good' }).click();
  await expect.poll(() => deletion).toBeDefined();
  await page.getByLabel('PDF file').setInputFiles({
    name: 'notes.docx',
    mimeType: 'application/pdf',
    buffer: Buffer.from('Notes.'),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expect(page.getByRole('alert')).toContainText('does not end in .pdf');

  await deletion?.continue();

  await expect(session(page, name)).toHaveCount(0);
  await expect(page.getByRole('alert')).toContainText('does not end in .pdf');
  expect(new URL(page.url()).search).toBe('');
});

test('a late refusal of a new material shows in the list', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  let held: Route | undefined;
  await page.route('**/api/materials/text', (route) => {
    held = route;
  });
  await give(page, 'Another material.');
  await expect.poll(() => held).toBeDefined();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await toSessions(page);

  await held?.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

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
  let held: Route | undefined;
  await page.route('**/archived', (route) => {
    held = route;
  });
  await session(page, name).getByRole('button', { name: 'Archive' }).click();
  await expect.poll(() => held).toBeDefined();
  await page.getByLabel('Or paste the text').click();

  await held?.continue();

  await expect(session(page, name)).toBeHidden();
  await expect(page.getByLabel('Or paste the text')).toBeFocused();
});
