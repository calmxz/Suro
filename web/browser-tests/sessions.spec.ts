import { expect, test } from '@playwright/test';
import type { Page, Response, Route } from '@playwright/test';
import {
  answerBox,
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

/** Waits until the page has handled this answer. */
async function settled(page: Page, answer: Promise<Response>) {
  await (await answer).finished();
  await page.evaluate(
    () =>
      new Promise((resolve) => {
        setTimeout(resolve, 100);
      }),
  );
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
  // Suro has the text, so the form is free for the next one.
  await expect(page.getByLabel('Or paste the text')).toHaveValue('');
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
