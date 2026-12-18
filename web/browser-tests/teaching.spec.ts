import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

// The scripted tutor of the browser server: see server/tests/browser_server.py.
const firstMessage = 'Cells make energy from food.\nWhat do cells make?';
const strong = 'Suro rates this strong: cells make energy.';
// A material whose first objective has four concepts, so that two strong answers bring the offer.
const fourConcepts = 'Suro splits this in four. Cells make energy from food.';
const quizIsNext =
  'The teaching of this objective is done. The quiz is the next step, but Suro cannot give the quiz yet.';

function tutor(page: Page) {
  return page.getByRole('article', { name: 'Suro' });
}

function learner(page: Page) {
  return page.getByRole('article', { name: 'You' });
}

function messageBox(page: Page) {
  return page.getByLabel('Your message');
}

function panel(page: Page) {
  return page.getByRole('complementary', { name: 'Concepts' });
}

/** Gives a material, starts the teaching, and waits for the tutor's first message. */
async function startTeaching(page: Page, material = 'Cells make energy from food.') {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill(material);
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(tutor(page)).toHaveCount(1);
  await expect(messageBox(page)).toBeVisible();
}

/** Sends a message and waits until Suro's reply has ended. The box is gone when teaching ends. */
async function send(page: Page, text: string) {
  await messageBox(page).fill(text);
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('button', { name: 'Send', disabled: true })).toHaveCount(0);
}

test('the learner starts the teaching, sends a message, and sees the whole conversation after a reload', async ({
  page,
}) => {
  await startTeaching(page);

  await send(page, 'Cells make energy.');

  const conversation = [
    'Cells make energy from food. What do cells make?',
    'Cells make energy.',
    'You wrote: Cells make energy. What do cells make from food?',
  ];
  const articles = page.getByRole('log').getByRole('article');
  await expect(articles).toHaveText(conversation);
  await expect(messageBox(page)).toHaveValue('');
  await page.reload();
  await expect(articles).toHaveText(conversation);
});

test("the tutor's text shows as plain text, with its line breaks", async ({ page }) => {
  await startTeaching(page);

  expect(await tutor(page).innerText()).toBe(firstMessage);
  await send(page, '<b>Cells</b>');
  await expect(tutor(page).last()).toHaveText(
    'You wrote: <b>Cells</b> What do cells make from food?',
  );
  await expect(page.locator('article b')).toHaveCount(0);
});

test('an empty message or a message over 5,000 characters is not sent', async ({ page }) => {
  await startTeaching(page);
  let requests = 0;
  await page.route('**/teaching/messages', (route) => {
    requests += 1;
    return route.continue();
  });

  await send(page, '   ');
  await expect(page.getByRole('alert')).toHaveText('The message is empty. Write a message first.');
  await send(page, 'a'.repeat(5001));
  await expect(page.getByRole('alert')).toHaveText(
    'This message is longer than 5,000 characters. Write a shorter message.',
  );
  expect(requests).toBe(0);
  await expect(learner(page)).toHaveCount(0);
});

test("a failed reply removes its text, shows the message, and keeps the learner's text in the box", async ({
  page,
}) => {
  await startTeaching(page);

  await send(page, 'Suro breaks this reply.');

  await expect(page.getByRole('alert')).toHaveText(
    "Suro's reply broke off. Send your message again.",
  );
  await expect(page.getByText('Suro starts a reply that breaks')).toHaveCount(0);
  await expect(learner(page)).toHaveCount(0);
  await expect(messageBox(page)).toHaveValue('Suro breaks this reply.');
  await send(page, 'Cells make energy.');
  await expect(tutor(page)).toHaveCount(2);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('the reply appears as it streams, and the learner cannot send a second message meanwhile', async ({
  page,
}) => {
  await startTeaching(page);

  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(tutor(page).nth(1)).toContainText('You wrote');
  await expect(tutor(page).nth(1)).not.toContainText('What do cells make from food?');
  await expect(page.getByRole('button', { name: 'Send' })).toBeDisabled();
  await expect(messageBox(page)).not.toBeEditable();
  await expect(tutor(page).nth(1)).toHaveText(
    'You wrote: Suro writes this slowly. What do cells make from food?',
  );
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
});

test("a refused message shows the server's message, and keeps the learner's text in the box", async ({
  page,
}) => {
  await startTeaching(page);
  await page.route('**/teaching/messages', (route) =>
    route.fulfill({ status: 409, json: { detail: 'Suro is still working on a reply.' } }),
  );

  await send(page, 'Cells make energy.');

  await expect(page.getByRole('alert')).toHaveText('Suro is still working on a reply.');
  await expect(messageBox(page)).toHaveValue('Cells make energy.');
  await expect(learner(page)).toHaveCount(0);
});

test('a reply whose answer is lost on the way shows once Suro has saved it', async ({ page }) => {
  await startTeaching(page);
  await page.route('**/teaching/messages', async (route) => {
    await route.fetch();
    return route.abort();
  });

  await send(page, 'Cells make energy.');

  await expect(tutor(page)).toHaveCount(2);
  await expect(learner(page)).toHaveText(['Cells make energy.']);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test("a failed reply whose answer is lost shows the server's message, and keeps the learner's text in the box", async ({
  page,
}) => {
  await startTeaching(page);
  await page.route('**/teaching/messages', async (route) => {
    await route.fetch();
    return route.abort();
  });

  await send(page, 'Suro breaks this reply.');

  await expect(page.getByRole('alert')).toHaveText(
    "Suro's reply broke off. Send your message again.",
  );
  await expect(learner(page)).toHaveCount(0);
  await expect(messageBox(page)).toHaveValue('Suro breaks this reply.');
});

test('a server that cannot be reached during a reply shows that Suro did not answer', async ({
  page,
}) => {
  await startTeaching(page);
  await page.route('**/teaching/messages', (route) => route.abort());
  await page.route('**/teaching', (route) => route.abort());

  await messageBox(page).fill('Cells make energy.');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Reload the page later.', {
    timeout: 10_000,
  });
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
});

test('a connection that breaks while Suro writes shows the reply when Suro is done', async ({
  page,
}) => {
  await startTeaching(page);
  let requests = 0;
  await page.route('**/teaching/messages', async (route) => {
    requests += 1;
    // The server gets the message, and the browser gets none of the reply.
    const sent = route.fetch().catch(() => null);
    const teaching = route
      .request()
      .url()
      .replace(/\/messages$/, '');
    await expect
      .poll(async () => (await page.request.get(teaching)).text())
      .toContain('"writing":true');
    await route.abort();
    await sent;
  });

  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(tutor(page).nth(1)).toHaveText(
    'You wrote: Suro writes this slowly. What do cells make from food?',
  );
  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(messageBox(page)).toHaveValue('');
  await expect(page.getByRole('alert')).toHaveCount(0);
  expect(requests).toBe(1);
});

test('a reload while Suro writes shows the reply when Suro is done', async ({ page }) => {
  await startTeaching(page);
  await messageBox(page).fill('Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(tutor(page).nth(1)).toContainText('You wrote');

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Send' })).toBeDisabled();
  await expect(tutor(page).nth(1)).toHaveText(
    'You wrote: Suro writes this slowly. What do cells make from food?',
  );
  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a reload while Suro writes a reply that then breaks shows no alert', async ({ page }) => {
  await startTeaching(page);
  await messageBox(page).fill('Suro breaks this reply. Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Suro starts a reply that breaks')).toBeVisible();

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(learner(page)).toHaveCount(0);
  await expect(tutor(page)).toHaveCount(1);
});

test('two strong answers bring the offer of the quiz, and going on learning removes it', async ({
  page,
}) => {
  await startTeaching(page, fourConcepts);
  await send(page, strong);
  await expect(page.getByRole('region', { name: 'The quiz' })).toHaveCount(0);

  await send(page, strong);
  await expect(page.getByRole('region', { name: 'The quiz' })).toBeVisible();
  await page.getByRole('button', { name: 'Go on learning' }).click();

  await expect(page.getByRole('region', { name: 'The quiz' })).toHaveCount(0);
  await send(page, 'Cells make energy.');
  await expect(tutor(page)).toHaveCount(4);
  // Two more strong answers teach the last two concepts, and no second offer comes.
  await send(page, strong);
  await expect(page.getByRole('region', { name: 'The quiz' })).toHaveCount(0);
  await send(page, strong);
  await expect(page.getByText(quizIsNext)).toBeVisible();
  await expect(messageBox(page)).toHaveCount(0);
});

test('taking the quiz now ends the teaching, and the notice says that the quiz is next', async ({
  page,
}) => {
  await startTeaching(page, fourConcepts);
  await send(page, strong);
  await send(page, strong);

  await page.getByRole('button', { name: 'Take the quiz now' }).click();

  await expect(page.getByText(quizIsNext)).toBeVisible();
  await expect(messageBox(page)).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'The quiz' })).toHaveCount(0);
  await page.reload();
  await expect(page.getByText(quizIsNext)).toBeVisible();
  await expect(messageBox(page)).toHaveCount(0);
});

test('the panel shows each objective with its count, and each concept as not asked yet', async ({
  page,
}) => {
  await startTeaching(page);

  await expect(panel(page).getByRole('heading', { level: 3 })).toHaveText([
    'Objective O1',
    'Objective O2',
  ]);
  await expect(panel(page).getByText(/explained$/)).toHaveText([
    '0 of 2 explained',
    '0 of 2 explained',
  ]);
  await expect(panel(page).locator('ul li')).toHaveText([
    'Concept C1 Not asked yet',
    'Concept C2 Not asked yet',
    'Concept C3 Not asked yet',
    'Concept C4 Not asked yet',
  ]);
});

test('at a computer width the panel is open beside the conversation', async ({ page }) => {
  await startTeaching(page);

  await expect(panel(page)).toBeVisible();
  const panelBox = await panel(page).boundingBox();
  const logBox = await page.getByRole('log').boundingBox();
  expect(panelBox !== null && logBox !== null && panelBox.x >= logBox.x + logBox.width).toBe(true);
});

test('at a phone width the panel is closed, opens over the conversation, and closes again', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await startTeaching(page);
  const toggle = page.getByRole('button', { name: 'Concepts' });

  await expect(panel(page)).toBeHidden();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await toggle.focus();
  await page.keyboard.press('Enter');

  await expect(panel(page)).toBeVisible();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  const panelBox = await panel(page).boundingBox();
  const logBox = await page.getByRole('log').boundingBox();
  expect(panelBox !== null && logBox !== null && panelBox.x < logBox.x + logBox.width).toBe(true);
  await page.keyboard.press('Enter');
  await expect(panel(page)).toBeHidden();

  // The panel follows the width: open when the screen grows wide, closed when it grows narrow.
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(panel(page)).toBeVisible();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await page.setViewportSize({ width: 390, height: 800 });
  await expect(panel(page)).toBeHidden();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(messageBox(page)).toBeEditable();
});
