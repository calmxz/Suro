import { expect, test } from '@playwright/test';
import type { Route } from '@playwright/test';
import {
  give,
  giveMaterial,
  messageBox,
  named,
  newName,
  send,
  session,
  sessions,
  startTeaching,
  startWriting,
  toSessions,
  tutor,
  unique,
} from './support.ts';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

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
  // The other session shows that the list has loaded.
  await giveMaterial(page);
  const name = newName('Newton’s x−3');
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
  await box.fill(` ${name.replace('’', "'").replace('−', '-')} `);
  await page.getByRole('button', { name: 'Delete for good' }).click();

  await expect(session(page, name)).toHaveCount(0);
  await page.reload();
  await expect(sessions(page).getByRole('listitem').first()).toBeVisible();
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

test('an act on one session keeps the open form of another one and says what failed apart from it', async ({
  page,
}) => {
  const [first, second] = [newName(), newName()];
  await giveMaterial(page, named(first));
  await toSessions(page);
  await give(page, unique(named(second)));
  await expect(page.getByRole('heading', { name: second })).toBeVisible();
  await toSessions(page);
  await session(page, first).getByRole('button', { name: 'Rename' }).click();
  await page.getByLabel('New name').fill('Half a name');

  await page.route('**/archived', (route) => route.abort());
  await session(page, second).getByRole('button', { name: 'Archive' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(session(page, first).getByRole('alert')).toHaveCount(0);

  await page.unroute('**/archived');
  await session(page, second).getByRole('button', { name: 'Archive' }).click();

  await expect(session(page, second)).toBeHidden();
  await expect(page.getByLabel('New name')).toHaveValue('Half a name');
});

test('the message about a failed session goes with the session, also after a reload', async ({
  page,
}) => {
  await page.goto('/');
  await give(page, unique('Suro fails this split.'));
  await expect(page.getByRole('alert')).toContainText('Suro could not finish reading');
  const failed = sessions(page).getByRole('listitem').first();
  const name = (await failed.getByRole('heading').textContent()) ?? '';
  expect(name).toContain('Suro fails this split.');
  await failed.getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(name);
  await page.getByRole('button', { name: 'Delete for good' }).click();

  await expect(session(page, name)).toHaveCount(0);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await page.reload();
  await expect(sessions(page).getByRole('listitem').first()).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
});
