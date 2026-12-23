import { expect, test } from '@playwright/test';
import type { Route } from '@playwright/test';
import {
  apiOf,
  breakAnswers,
  changeBox,
  giveMaterial,
  hasState,
  hold,
  loseAnswers,
  named,
  newName,
  noConnection,
  openSession,
  session,
  settled,
  toSessions,
  tutor,
} from './support.ts';

// The review of the objectives, after the learner went to the list and came back.
// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

// A return must free the screen soon, and not only at a time limit.
const soon = { timeout: 4000 };

test('a request for a change waits in the box, and leaves it once Suro has made the change', async ({
  page,
}) => {
  const name = newName();
  const box = changeBox(page);
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await box.fill('Suro joins them, please.');
  await toSessions(page);
  await openSession(page, name);
  await expect(box).toHaveValue('Suro joins them, please.');

  // The learner leaves before Suro has the request.
  const heldRequest = await hold(page, '**/objectives/change');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await held.continue();
  await expect
    .poll(async () => (await page.request.get(api)).text())
    .toContain('"state":"changed"');
  await openSession(page, name);

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(box).toHaveValue('');
});

test('a request for a change that Suro refuses while the learner is away waits with the reason', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('Suro joins them, please.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await openSession(page, name);

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
  await expect(changeBox(page)).toHaveValue('Suro joins them, please.');
});

test('the objectives that changed in another tab show when the learner comes back', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await expect(page.getByRole('heading', { name: 'Objective O1' })).toBeVisible();
  await toSessions(page);
  const material = await (await page.request.get(api)).json();
  await page.request.post(`${api}/objectives/removed`, {
    data: { objective_id: material.objectives[0].id, removed: true },
  });

  await openSession(page, name);

  await expect(page.getByRole('heading', { name: 'Objective O2' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Objective O1' })).toHaveCount(0);
});

test('a teaching that started in another tab opens in place of the objectives', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await toSessions(page);
  await page.request.post(`${api}/teaching/start`);

  await openSession(page, name);

  await expect(tutor(page)).toHaveCount(1);
  await expect(changeBox(page)).toHaveCount(0);
});

test('a start that waits for a removal does not take the learner out of the list', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/removed');
  await page.getByRole('button', { name: 'Remove' }).first().click();
  const held = await heldRequest();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await toSessions(page);

  const answered = page.waitForResponse('**/objectives/removed');
  await held.continue();
  await settled(page, answered);

  await expect(session(page, name)).toBeVisible();
  await expect(tutor(page)).toHaveCount(0);
});

test('a removal on a dead connection shows, and holds no click, after a return', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await loseAnswers(page, '**/objectives/removed');
  await page.getByRole('button', { name: 'Remove' }).first().click();
  await expect.poll(async () => (await page.request.get(api)).text()).toContain('"removed":true');
  await toSessions(page);

  await openSession(page, name);

  await expect(page.getByRole('heading', { name: 'Objective O2' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Objective O1' })).toHaveCount(0, soon);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(tutor(page)).toHaveCount(1, soon);
});

test('a quiz whose opening got no answer holds no click after a return', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  await hold(page, '**/objectives/know');
  await page.getByRole('button', { name: 'I know this' }).first().click();
  await expect(page.getByText('Suro is opening the quiz.')).toBeVisible();
  await toSessions(page);

  await openSession(page, name);

  await expect(changeBox(page)).toBeVisible();
  await expect(page.getByText('Suro is opening the quiz.')).toHaveCount(0, soon);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(tutor(page)).toHaveCount(1, soon);
});

for (const [kind, lose] of [
  ['broken', breakAnswers],
  ['dead', loseAnswers],
] as const) {
  test(`a change that Suro made on a ${kind} connection leaves the box`, async ({ page }) => {
    const name = newName();
    await giveMaterial(page, named(name));
    const api = await apiOf(page);
    await lose(page, '**/objectives/change');
    await changeBox(page).fill('Suro joins them, please.');
    await page.getByRole('button', { name: 'Ask for this change' }).click();
    await hasState(page, api, 'changed');
    await toSessions(page);

    await openSession(page, name);

    await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
    await expect(changeBox(page)).toHaveValue('');
    await page.waitForTimeout(500);
    await expect(page.getByRole('alert')).toHaveCount(0);
  });
}

test('a second change on its way when the learner leaves also leaves the box', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('Keep them as they are.');
  await ask.click();
  const held = await heldRequest();
  await toSessions(page);
  const answered = page.waitForResponse('**/objectives/change');
  await held.continue();
  await settled(page, answered);
  await hasState(page, api, 'changed');

  await openSession(page, name);

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('');
});

test('a second change whose answer was lost leaves the box', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  const lastRequest = async () =>
    /"message_ids":[^\]]+/u.exec(await (await page.request.get(api)).text())?.[0];
  const first = await lastRequest();
  await loseAnswers(page, '**/objectives/change');
  await changeBox(page).fill('Keep them as they are.');
  await ask.click();
  await expect.poll(lastRequest).not.toBe(first);
  await hasState(page, api, 'changed');
  await toSessions(page);

  await openSession(page, name);

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('');
  await page.waitForTimeout(500);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a lost request does not take the change of another tab for its own', async ({ page }) => {
  await giveMaterial(page);
  const api = await apiOf(page);
  await expect(changeBox(page)).toBeVisible();
  await page.route('**/objectives/change', async (route) => {
    // The request is lost, and another tab asks for a change in the same moment.
    await page.request.post(`${api}/objectives/change`, { data: { text: 'Suro joins them.' } });
    await hasState(page, api, 'changed');
    await route.abort();
  });
  await changeBox(page).fill('My request.');

  await page.getByRole('button', { name: 'Ask for this change' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('My request.');
});

test('a declined request keeps its text after the change of another tab', async ({ page }) => {
  await giveMaterial(page);
  const api = await apiOf(page);
  await changeBox(page).fill('Suro declines this.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  await expect(page.getByText('Suro did not make this change.')).toBeVisible();
  await page.request.post(`${api}/objectives/change`, {
    headers: { 'Message-Id': crypto.randomUUID() },
    data: { text: 'Suro joins them.' },
  });
  await hasState(page, api, 'changed');

  await page.getByLabel('Compare').click();

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('Suro declines this.');
});

test('a request that the learner wrote after a lost one stays', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await expect(changeBox(page)).toBeVisible();
  await breakAnswers(page, '**/objectives/change');
  await noConnection(page);
  await changeBox(page).fill('Suro joins them, please.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await changeBox(page).fill('My next request.');
  await page.unroute('**/teaching');
  await page.unroute(/\/api\/materials\/\d+$/);
  await hasState(page, api, 'changed');
  await toSessions(page);

  await openSession(page, name);

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('My next request.');
});

test('a half-typed request stays when a change from another tab ends', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await changeBox(page).fill('Half a request');
  await toSessions(page);
  await page.request.post(`${api}/objectives/change`, { data: { text: 'Suro joins them.' } });

  await openSession(page, name);

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('Half a request');
});

test('the late end of an old request leaves the next one alone', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  const held: Array<Route> = [];
  await page.route('**/objectives/change', (route) => {
    held.push(route);
    return held.length === 1 ? undefined : route.continue();
  });
  await changeBox(page).fill('The first request.');
  await ask.click();
  await expect.poll(() => held.length).toBe(1);
  await toSessions(page);
  await openSession(page, name);
  await expect(changeBox(page)).toHaveValue('The first request.');
  await changeBox(page).fill('Suro joins them, please.');
  const taken = page.waitForResponse('**/objectives/change');
  await ask.click();
  await taken;

  await held[0]?.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

for (const place of ['stays', 'goes to the list']) {
  test(`a refused request keeps its text beside a change from another tab, when the learner ${place}`, async ({
    page,
  }) => {
    const name = newName();
    await giveMaterial(page, named(name));
    const api = await apiOf(page);
    await expect(changeBox(page)).toBeVisible();
    await page.request.post(`${api}/objectives/change`, { data: { text: 'Suro joins them.' } });
    await hasState(page, api, 'changed');
    const heldRequest = await hold(page, '**/objectives/change');
    await changeBox(page).fill('My request.');
    await page.getByRole('button', { name: 'Ask for this change' }).click();
    const held = await heldRequest();
    if (place !== 'stays') {
      await toSessions(page);
    }
    await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });
    if (place !== 'stays') {
      await openSession(page, name);
    }

    await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
    await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
    await expect(changeBox(page)).toHaveValue('My request.');
  });
}

test('a refused second request keeps its text, also when the next read fails', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('My second request.');
  await ask.click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await expect(changeBox(page)).toHaveValue('My second request.');

  await noConnection(page);
  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
  await expect(changeBox(page)).toHaveValue('My second request.');
});

test('a change whose connection broke while the learner was away is not asked for again', async ({
  page,
}) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('Suro joins them, please.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await held.fetch();
  await held.abort();

  await openSession(page, name);

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('');
  await page.waitForTimeout(500);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a refused removal does not hide why an older request failed', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const heldRequest = await hold(page, '**/objectives/change');
  await changeBox(page).fill('My request.');
  await page.getByRole('button', { name: 'Ask for this change' }).click();
  const held = await heldRequest();
  await toSessions(page);
  await openSession(page, name);
  await page.route('**/objectives/removed', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Not now.' } }),
  );
  await page.getByRole('button', { name: 'Remove' }).first().click();
  await expect(page.getByRole('alert')).toHaveText('Not now.');
  await toSessions(page);
  await held.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });

  await openSession(page, name);

  await expect(page.getByRole('alert')).toHaveText('Suro is busy.');
  await expect(changeBox(page)).toHaveValue('My request.');
});

test('a change that Suro made leaves the box also after a refused second try', async ({ page }) => {
  const name = newName();
  await giveMaterial(page, named(name));
  const api = await apiOf(page);
  await expect(changeBox(page)).toBeVisible();
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  await breakAnswers(page, '**/objectives/change');
  await noConnection(page);
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await hasState(page, api, 'changed');
  await page.unroute('**/teaching');
  await page.unroute(/\/api\/materials\/\d+$/);
  await page.unroute('**/objectives/change');
  await page.route('**/objectives/change', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Suro is busy.' } }),
  );
  await ask.click();

  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(changeBox(page)).toHaveValue('');
});

test('a double click that repeats a change that Suro made asks for no second one', async ({
  page,
}) => {
  await giveMaterial(page);
  const api = await apiOf(page);
  await expect(changeBox(page)).toBeVisible();
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  await breakAnswers(page, '**/objectives/change');
  await noConnection(page);
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await hasState(page, api, 'changed');
  await page.unroute('**/teaching');
  await page.unroute(/\/api\/materials\/\d+$/);
  await page.unroute('**/objectives/change');

  await ask.dblclick();

  await expect(changeBox(page)).toHaveValue('');
  await page.waitForTimeout(500);
  const material = await (await page.request.get(api)).json();
  expect(material.change.message_ids).toHaveLength(1);
});

test('a lost change that the learner writes again after another one is made once', async ({
  page,
}) => {
  await giveMaterial(page);
  const api = await apiOf(page);
  const ask = page.getByRole('button', { name: 'Ask for this change' });
  const request = page.waitForRequest('**/objectives/change');
  await page.route('**/objectives/change', (route) => route.abort());
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  const lost = await request;
  await page.unroute('**/objectives/change');
  await changeBox(page).fill('Keep them as they are.');
  await ask.click();
  await expect(changeBox(page)).toHaveValue('');

  // The network delivers the lost request now.
  await page.request.post(lost.url(), {
    headers: await lost.allHeaders(),
    data: lost.postData() ?? '',
  });
  await hasState(page, api, 'changed');
  await changeBox(page).fill('Suro joins them, please.');
  await ask.click();
  await expect(changeBox(page)).toHaveValue('');

  const material = await (await page.request.get(api)).json();
  expect(material.change.message_ids).toHaveLength(2);
});
