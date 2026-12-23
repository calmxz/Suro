import { expect, test } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import {
  giveMaterial,
  messageBox,
  send,
  startTeaching,
  startWriting,
  tutor,
  unique,
} from './support.ts';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

/** A name that no other session has. */
function newName(start = 'Cells'): string {
  return `${start} ${crypto.randomUUID().slice(0, 8)}`;
}

/** A material whose session gets this name. */
function named(name: string): string {
  return `Suro names this ${name}. Cells make energy from food.`;
}

function sessions(page: Page) {
  return page.getByRole('region', { name: 'Your sessions' });
}

function session(page: Page, name: string) {
  return sessions(page).getByRole('listitem', { name, exact: true });
}

async function toSessions(page: Page) {
  await page.getByRole('button', { name: 'Your sessions' }).click();
  await expect(sessions(page)).toBeVisible();
}

async function give(page: Page, text: string) {
  await page.getByLabel('Or paste the text').fill(text);
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
}

test('the learner leaves a session for another one, and comes back to the same place', async ({
  page,
}) => {
  const [first, second] = [newName(), newName()];
  await startTeaching(page, named(first));
  await send(page, 'What is a cell?');
  await toSessions(page);
  await give(page, unique(named(second)));
  await expect(page.getByRole('heading', { name: second })).toBeVisible();
  await toSessions(page);

  await session(page, first).getByRole('button', { name: 'Open' }).click();

  await expect(tutor(page)).toHaveCount(2);
  await expect(messageBox(page)).toBeVisible();
  // A reload stays in the session that the learner opened.
  await page.reload();
  await expect(tutor(page)).toHaveCount(2);
});

test('the learner renames a session, and a refused name keeps the typed text', async ({ page }) => {
  const [name, other] = [newName(), newName('My cells')];
  await giveMaterial(page, named(name));
  await toSessions(page);
  await session(page, name).getByRole('button', { name: 'Rename' }).click();
  const box = page.getByLabel('New name');
  await expect(box).toHaveValue(name);

  await box.fill(' ');
  await page.getByRole('button', { name: 'Save the name' }).click();

  await expect(page.getByRole('alert')).toHaveText('The name is empty. Write a name first.');
  await expect(box).toHaveValue(' ');

  await box.fill(other);
  await page.getByRole('button', { name: 'Save the name' }).click();

  await expect(session(page, other)).toBeVisible();
  await expect(session(page, name)).toHaveCount(0);
  await expect(box).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Your sessions' })).toBeFocused();
});

test('an archived session waits under "Archived", and the learner brings it back', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  await toSessions(page);

  await session(page, name).getByRole('button', { name: 'Archive' }).click();

  await expect(session(page, name)).toBeHidden();
  await page.getByText('Archived (').click();
  await expect(session(page, name)).toBeVisible();
  await expect(session(page, name).getByRole('button', { name: 'Open' })).toHaveCount(0);

  await session(page, name).getByRole('button', { name: 'Bring back' }).click();

  await expect(session(page, name).getByRole('button', { name: 'Open' })).toBeVisible();
});

test('a session goes only after the learner types its name', async ({ page }) => {
  const name = newName('Newton’s laws');
  let deletions = 0;
  page.on('request', (request) => {
    deletions += request.method() === 'DELETE' ? 1 : 0;
  });
  await giveMaterial(page, named(name));
  await toSessions(page);
  await session(page, name).getByRole('button', { name: 'Delete' }).click();
  const box = page.getByLabel('Name of the session');

  for (const wrong of ['', name.slice(0, -1)]) {
    await box.fill(wrong);
    await page.getByRole('button', { name: 'Delete for good' }).click();
    await expect(page.getByRole('alert')).toHaveText(
      'This is not the name of the session. Suro deleted nothing.',
    );
    await expect(box).toHaveValue(wrong);
  }
  expect(deletions).toBe(0);

  // As a keyboard types it.
  await box.fill(` ${name.replace('’', "'")} `);
  await page.getByRole('button', { name: 'Delete for good' }).click();

  await expect(session(page, name)).toHaveCount(0);
  await page.reload();
  await expect(sessions(page)).toBeVisible();
  await expect(session(page, name)).toHaveCount(0);
  expect(deletions).toBe(1);
});

test('a deletion whose answer is lost can be sent again', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  await toSessions(page);
  // The server deletes the session, and its first answer is lost.
  let lost = false;
  await page.route('**/api/materials/*', async (route: Route) => {
    if (route.request().method() !== 'DELETE' || lost) {
      return route.continue();
    }
    lost = true;
    await route.fetch();
    return route.abort();
  });
  await session(page, name).getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(name);
  await page.getByRole('button', { name: 'Delete for good' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByLabel('Name of the session')).toHaveValue(name);

  await page.getByRole('button', { name: 'Delete for good' }).click();
  await expect(session(page, name)).toHaveCount(0);
});

test('a deletion while Suro writes is refused, and the session stays', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, `Suro refuses the first start slowly. ${named(name)}`);
  await startWriting(page, page.getByRole('button', { name: 'Start learning' }));
  await toSessions(page);
  await session(page, name).getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(name);
  await page.getByRole('button', { name: 'Delete for good' }).click();

  await expect(page.getByRole('alert')).toContainText('Suro is still working on a reply');
  await expect(session(page, name)).toBeVisible();
  // The reply ends, so that the next test can start.
  await expect(async () => {
    await page.getByRole('button', { name: 'Delete for good' }).click();
    await expect(session(page, name)).toHaveCount(0, { timeout: 500 });
  }).toPass();
});

test('a material that the learner gives again opens its session and says so', async ({ page }) => {
  const text = unique(named(newName()));
  const notice = page.getByText('You gave Suro this material before');
  await page.goto('/');
  await give(page, text);
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
  await expect(notice).toHaveCount(0);

  await give(page, text);
  await expect(notice).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();

  // Also when the teaching has started and the session is archived.
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(messageBox(page)).toBeVisible();
  await toSessions(page);
  await expect(notice).toHaveCount(0);
  await sessions(page).getByRole('button', { name: 'Archive' }).first().click();
  await expect(page.getByText('Archived (')).toBeVisible();
  await give(page, text);

  await expect(tutor(page)).toHaveCount(1);
  await expect(notice).toBeVisible();
  // The form is empty again for the next material.
  await toSessions(page);
  await expect(page.getByLabel('Or paste the text')).toHaveValue('');
});

test('a text that the learner has not given yet stays when they open a session', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  await toSessions(page);
  await page.getByLabel('Or paste the text').fill('My next material.');

  await session(page, name).getByRole('button', { name: 'Open' }).click();

  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
  await expect(page.getByLabel('Or paste the text')).toHaveValue('My next material.');
});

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
  const answered = page.waitForResponse(/\/api\/materials\/\d+$/);
  await held?.continue();
  await (await answered).finished();

  await expect(session(page, name)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start learning' })).toHaveCount(0);
});
