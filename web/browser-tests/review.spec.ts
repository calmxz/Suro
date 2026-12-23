import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import {
  answerBox,
  giveMaterial,
  ignoreLastPoll,
  panel,
  results,
  send,
  startWriting,
  tutor,
} from './support.ts';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

// A material whose second objective builds on the first one.
const buildsOn = 'Suro builds the second on the first. Cells make energy from food.';

function titles(page: Page) {
  return page.getByRole('heading', { level: 3 });
}

/** The buttons of an objective. */
function actions(page: Page, title: string) {
  return page.getByRole('group', { name: title });
}

/** Delays each request of the review to this path, as a slow connection does. */
async function slow(page: Page, path: string) {
  await page.route(`**/objectives/${path}`, async (route) => {
    await new Promise((resolve) => {
      setTimeout(resolve, 500);
    });
    await route.continue();
  });
}

async function ask(page: Page, text: string) {
  await page.getByLabel('Ask Suro for a change').fill(text);
  await page.getByRole('button', { name: 'Ask for this change' }).click();
}

test.afterEach(({ page }) => ignoreLastPoll(page));

test('the learner puts an objective first, reads that it builds on the other, and starts with it', async ({
  page,
}) => {
  await giveMaterial(page, buildsOn);
  const notice = page.getByText('This objective builds on “Objective O1”, which comes later');
  await expect(titles(page)).toHaveText(['Objective O1', 'Objective O2']);
  await expect(notice).toHaveCount(0);
  await expect(
    actions(page, 'Objective O1').getByRole('button', { name: 'Move up' }),
  ).toBeDisabled();

  await actions(page, 'Objective O2').getByRole('button', { name: 'Move up' }).click();

  await expect(titles(page)).toHaveText(['Objective O2', 'Objective O1']);
  await expect(notice).toBeVisible();
  await page.reload();
  await expect(titles(page)).toHaveText(['Objective O2', 'Objective O1']);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(tutor(page)).toHaveCount(1);
  await expect(panel(page).getByRole('heading', { level: 3 })).toHaveText([
    'Objective O2',
    'Objective O1',
  ]);
});

test('the learner removes an objective, puts it back, and sees its concepts as skipped', async ({
  page,
}) => {
  await giveMaterial(page, buildsOn);

  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();

  await expect(titles(page)).toHaveText(['Objective O2']);
  await expect(
    page.getByText('This objective builds on “Objective O1”, which you removed.'),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Put back' }).click();
  await expect(titles(page)).toHaveText(['Objective O1', 'Objective O2']);
  await actions(page, 'Objective O2').getByRole('button', { name: 'Remove' }).click();
  await expect(titles(page)).toHaveText(['Objective O1']);
  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByRole('alert')).toHaveText(
    'This is the last objective that Suro can teach, so it cannot be removed.',
  );
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(tutor(page)).toHaveCount(1);
  await expect(panel(page).getByText('Skipped')).toHaveCount(2);
  await expect(panel(page).getByText('explained', { exact: false })).toHaveText([
    '0 of 2 explained',
  ]);
});

test('Suro changes the objectives on request, and the screen waits for it', async ({ page }) => {
  await giveMaterial(page);

  await ask(page, 'Suro joins them, please.');

  await expect(page.getByText('Suro is changing the objectives.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeDisabled();
  await expect(page.getByText('Suro changed the objectives.')).toBeVisible();
  await expect(titles(page)).toHaveText(['Everything about cells']);
  await expect(page.locator('section ol ol li')).toHaveText([
    'A broader idea',
    'Concept C2',
    'Concept C3',
    'Concept C4',
  ]);
  await expect(page.getByLabel('Ask Suro for a change')).toHaveValue('');
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeEnabled();
});

test('a request beyond the material is declined with the reason, and a broken one can go again', async ({
  page,
}) => {
  await giveMaterial(page);

  await ask(page, 'Suro declines this: add nuclear fusion.');
  await expect(
    page.getByText(
      'Suro did not make this change. The material says nothing about nuclear fusion.',
    ),
  ).toBeVisible();
  await expect(titles(page)).toHaveText(['Objective O1', 'Objective O2']);
  await expect(page.getByLabel('Ask Suro for a change')).toHaveValue(
    'Suro declines this: add nuclear fusion.',
  );

  await ask(page, 'Suro breaks this change.');
  await expect(page.getByText('Suro could not make this change.')).toBeVisible();
  await expect(titles(page)).toHaveText(['Objective O1', 'Objective O2']);
  await ask(page, 'Suro joins them, please.');
  await expect(titles(page)).toHaveText(['Everything about cells']);
});

test('a reload during a change waits for it too', async ({ page }) => {
  await giveMaterial(page);

  await ask(page, 'Suro joins them, please.');
  await expect(page.getByText('Suro is changing the objectives.')).toBeVisible();
  await page.reload();

  await expect(titles(page)).toHaveText(['Everything about cells']);
});

test('the preferred question types stay after a reload', async ({ page }) => {
  await giveMaterial(page);
  const type = (name: string) => page.getByRole('checkbox', { name });

  await type('Multiple choice').click();
  await expect(type('Multiple choice')).toBeChecked();
  await type('Identification').click();
  await expect(type('Identification')).toBeChecked();
  await type('Multiple choice').click();
  await expect(type('Multiple choice')).not.toBeChecked();
  await page.reload();

  await expect(type('Identification')).toBeChecked();
  await expect(page.getByRole('checkbox', { checked: true })).toHaveCount(1);
});

test('I know this opens the quiz of a later objective, also after a reload', async ({ page }) => {
  await giveMaterial(page);

  await actions(page, 'Objective O2').getByRole('button', { name: 'I know this' }).click();

  await expect(tutor(page)).toHaveText(['Question 1 on C3?']);
  await expect(panel(page).getByText('Not asked yet')).toHaveCount(4);
  await page.reload();
  for (const text of ['One.', 'Two.', 'Three.', 'Four.']) {
    await send(page, text, answerBox(page));
  }
  await expect(results(page).getByText('Explained')).toHaveCount(2);
  await expect(panel(page).getByText('Not asked yet')).toHaveCount(2);
});

test('a review that another tab ended opens the teaching', async ({ page, context }) => {
  await giveMaterial(page);
  const other = await context.newPage();
  await other.goto(page.url());
  await actions(other, 'Objective O2').getByRole('button', { name: 'I know this' }).click();
  await expect(tutor(other)).toHaveCount(1);

  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();

  await expect(tutor(page)).toHaveText(['Question 1 on C3?']);
});

test('after a start that failed, the learner goes back to the objectives and changes them', async ({
  page,
}) => {
  await giveMaterial(page, 'Suro refuses the first start. Cells make energy from food.');
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not start the teaching of this objective.',
  );

  await page.getByRole('button', { name: 'Back to the objectives' }).click();

  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();
  await expect(titles(page)).toHaveText(['Objective O2']);
});

test('a reload during a start that then fails says why nothing started', async ({ page }) => {
  await giveMaterial(page, 'Suro refuses the first start slowly. Cells make energy from food.');
  await startWriting(page, page.getByRole('button', { name: 'Start learning' }));

  await page.reload();

  await expect(page.getByText('Suro is writing.')).toBeVisible();
  await expect(page.getByRole('alert')).toHaveText(
    'Suro could not start the teaching of this objective.',
  );
  await expect(page.getByRole('button', { name: 'Back to the objectives' })).toBeVisible();
});

test('a start right after a removal waits for it', async ({ page }) => {
  await giveMaterial(page);
  await slow(page, 'removed');

  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();
  await page.getByRole('button', { name: 'Start learning' }).click();

  await expect(tutor(page)).toHaveCount(1);
  await expect(panel(page).getByText('Skipped')).toHaveCount(2);
});

test('a start right after a refused removal shows the refusal and starts nothing', async ({
  page,
}) => {
  await giveMaterial(page);
  await actions(page, 'Objective O2').getByRole('button', { name: 'Remove' }).click();
  await expect(titles(page)).toHaveText(['Objective O1']);
  await slow(page, 'removed');

  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();
  await page.getByRole('button', { name: 'Start learning' }).click();

  await expect(page.getByRole('alert')).toContainText('This is the last objective');
  await expect(titles(page)).toHaveText(['Objective O1']);
  await expect(tutor(page)).toHaveCount(0);
});

test('a start after the learner reads a refusal is not lost', async ({ page }) => {
  await giveMaterial(page);
  await actions(page, 'Objective O2').getByRole('button', { name: 'Remove' }).click();
  await expect(titles(page)).toHaveText(['Objective O1']);
  await page.route('**/teaching', async (route) => {
    await new Promise((resolve) => {
      setTimeout(resolve, 500);
    });
    await route.continue();
  });

  await actions(page, 'Objective O1').getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByRole('alert')).toContainText('This is the last objective');
  await page.getByRole('button', { name: 'Start learning' }).click();

  await expect(tutor(page)).toHaveCount(1);
});

test('two quick clicks on a slow connection both count', async ({ page }) => {
  await giveMaterial(page);
  await slow(page, 'question-types');

  // Not check(): it fails when the box is not ticked at once.
  await page.getByRole('checkbox', { name: 'Explain' }).click();
  await page.getByRole('checkbox', { name: 'Compare' }).click();

  await expect(page.getByRole('checkbox', { checked: true })).toHaveCount(2);
  await page.reload();
  await expect(page.getByRole('checkbox', { checked: true })).toHaveCount(2);
});

test('the screen says that the quiz opens while the learner waits for it', async ({ page }) => {
  await giveMaterial(page);
  await slow(page, 'know');

  await actions(page, 'Objective O2').getByRole('button', { name: 'I know this' }).click();

  await expect(page.getByText('Suro is opening the quiz.')).toBeVisible();
  await expect(tutor(page)).toHaveText(['Question 1 on C3?']);
});

test('a late answer about a change does not erase the next request', async ({ page }) => {
  await giveMaterial(page);
  const held: Array<() => void> = [];
  await page.route(/\/api\/materials\/\d+$/, async (route) => {
    const response = await route.fetch();
    if (held.length === 0 && (await response.text()).includes('"state":"changed"')) {
      // The first answer with the new objectives arrives after the second one.
      await new Promise<void>((resolve) => {
        held.push(resolve);
      });
    }
    await route.fulfill({ response });
  });
  await ask(page, 'Suro joins them, please.');
  await expect(titles(page)).toHaveText(['Everything about cells']);
  await page.getByLabel('Ask Suro for a change').fill('Another request.');

  const arrived = page.waitForResponse(/\/api\/materials\/\d+$/);
  held.forEach((release) => release());
  await (await arrived).finished();

  await page.evaluate('new Promise(requestAnimationFrame)');
  await expect(page.getByLabel('Ask Suro for a change')).toHaveValue('Another request.');
});

test('a new material that is refused keeps the review as the learner left it', async ({ page }) => {
  await giveMaterial(page);
  await actions(page, 'Objective O2').getByRole('button', { name: 'Move up' }).click();
  await expect(titles(page)).toHaveText(['Objective O2', 'Objective O1']);
  await page.getByLabel('Ask Suro for a change').fill('Join them.');

  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toBeVisible();
  await expect(titles(page)).toHaveText(['Objective O2', 'Objective O1']);
  await expect(page.getByLabel('Ask Suro for a change')).toHaveValue('Join them.');
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeEnabled();
});
