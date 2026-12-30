import { expect } from '@playwright/test';
import {
  answerBox,
  firstMessage,
  fourConcepts,
  learner,
  messageBox,
  panel,
  send,
  startTeaching,
  strong,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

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

test("the tutor's text shows as plain text with its line breaks and a bold pair as bold, the learner's as typed, also after a reload", async ({
  page,
}) => {
  await startTeaching(page);

  expect(await tutor(page).innerText()).toBe(firstMessage);
  await send(page, '<b>Cells</b> and **energy**\n2**31 and 2**63');
  for (const reloaded of [false, true]) {
    if (reloaded) {
      await page.reload();
    }
    const reply = tutor(page).nth(1);
    await expect(reply.locator('strong')).toHaveText('energy');
    expect(await reply.innerText()).toBe(
      'You wrote: <b>Cells</b> and energy\n2**31 and 2**63\nWhat do cells make from food?',
    );
    await expect(reply.locator('strong')).toHaveCount(1);
    await expect(page.locator('article b')).toHaveCount(0);
    expect(await learner(page).innerText()).toBe('<b>Cells</b> and **energy**\n2**31 and 2**63');
    await expect(learner(page).locator('strong')).toHaveCount(0);
  }
});

test('the marks that make no bold pair show as typed', async ({ page }) => {
  await startTeaching(page);

  const typed = [
    'cases',
    '2 * 3 = 6',
    '2 ** 3',
    '*important*',
    '***both***',
    '* a line that starts with a mark',
    'an **opening mark with no closing mark',
    'a **pair with',
    'a line break** inside',
  ].join('\n');
  await send(page, typed);

  const reply = tutor(page).nth(1);
  await expect(reply).toContainText('What do cells make from food?');
  expect(await reply.innerText()).toBe(`You wrote: ${typed}\nWhat do cells make from food?`);
  await expect(reply.locator('strong')).toHaveCount(0);
});

test('a bold pair at the start of a line, or right after an emoji, shows as bold, without its marks', async ({
  page,
}) => {
  await startTeaching(page);

  await send(page, 'Next.\n**The equation.** Photosynthesis is\n☀️**Sun.** is the source');

  const reply = tutor(page).nth(1);
  await expect(reply.locator('strong')).toHaveText(['The equation.', 'Sun.']);
  expect(await reply.innerText()).toBe(
    'You wrote: Next.\nThe equation. Photosynthesis is\n☀️Sun. is the source\nWhat do cells make from food?',
  );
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

test('while the reply streams, an opening mark shows as typed until its closing mark arrives, and the bold part stays bold', async ({
  page,
}) => {
  await startTeaching(page);

  // The opening mark arrives in the first piece of the reply, and the closing mark in the third.
  const bold = 'cells turn the sugar of food into energy for every part of the body';
  await messageBox(page).fill(`Suro writes this slowly. Then **${bold}**.`);
  await page.getByRole('button', { name: 'Send' }).click();

  const reply = tutor(page).nth(1);
  await expect(reply).toContainText('**cel');
  await expect(reply.locator('strong')).toHaveCount(0);
  // The reply is bold for about a second before it ends, so the test asks often.
  await expect.poll(() => reply.locator('strong').count(), { intervals: [100] }).toBe(1);
  await expect(page.getByRole('button', { name: 'Send' })).toBeDisabled();
  await expect(reply.locator('strong')).toHaveText(bold);
  await expect(reply).toHaveText(
    `You wrote: Suro writes this slowly. Then ${bold}. What do cells make from food?`,
  );
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
  await expect(reply.locator('strong')).toHaveText(bold);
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

test('a lost message stays in the box, also when another tab wrote meanwhile', async ({
  page,
  context,
}) => {
  await startTeaching(page);
  const other = await context.newPage();
  await other.goto(page.url());
  await send(other, 'Cells make energy.');
  await page.route('**/teaching/messages', (route) => route.abort());

  await send(page, 'Where does it come from?');

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(learner(page)).toHaveText(['Cells make energy.']);
  await expect(messageBox(page)).toHaveValue('Where does it come from?');
});

test('a message does not become the answer when another tab started the quiz', async ({
  page,
  context,
}) => {
  await startTeaching(page, fourConcepts);
  await send(page, strong);
  await send(page, strong);
  const other = await context.newPage();
  await other.goto(page.url());
  await other.getByRole('button', { name: 'Take the quiz now' }).click();
  await expect(answerBox(other)).toBeVisible();

  await send(page, 'Why is that?');

  await expect(page.getByRole('alert')).toContainText('The quiz of this objective has started.');
  await expect(answerBox(page)).toHaveValue('');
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

  // The text shows for a short time. If this fails on a slow machine, hold a request here.
  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(page.getByRole('button', { name: 'Send' })).toBeDisabled();
  await expect(tutor(page).nth(1)).toHaveText(
    'You wrote: Suro writes this slowly. What do cells make from food?',
  );
  await expect(learner(page)).toHaveText(['Suro writes this slowly.']);
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('a reload while Suro writes a reply that then breaks gives the message back with the reason', async ({
  page,
}) => {
  await startTeaching(page);
  await messageBox(page).fill('Suro breaks this reply. Suro writes this slowly.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Suro starts a reply that breaks')).toBeVisible();

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(learner(page)).toHaveText(['Suro breaks this reply. Suro writes this slowly.']);
  await expect(page.getByText('Suro is writing.')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
  await expect(page.getByRole('alert')).toContainText('broke off');
  await expect(messageBox(page)).toHaveValue('Suro breaks this reply. Suro writes this slowly.');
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
  await expect(page.getByRole('region', { name: 'The quiz is next' })).toBeVisible();
});

test('taking the quiz now starts the quiz with its first question', async ({ page }) => {
  await startTeaching(page, fourConcepts);
  await send(page, strong);
  await send(page, strong);

  await page.getByRole('button', { name: 'Take the quiz now' }).click();

  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
  await expect(answerBox(page)).toBeVisible();
  await expect(page.getByRole('region', { name: 'The quiz' })).toHaveCount(0);
  await page.reload();
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
  await expect(answerBox(page)).toBeVisible();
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
