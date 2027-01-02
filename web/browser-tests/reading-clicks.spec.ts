import { expect } from '@playwright/test';
import { answerSlowly, box, confirm, givePhoto, question, questions } from './reading-support.ts';
import { button, changeBox, sessions, toSessions, tutor } from './support.ts';
import { test } from './worker.ts';

test('"Skip all" right after the answer to the last question closes the list', async ({ page }) => {
  await givePhoto(page);
  await confirm(page, ['1341', '25', 'Milan', 'Genoa', 'Siena']);
  await button(page, 'Next').click();
  await confirm(page, ['fleas']);
  await answerSlowly(page);
  await question(page, 'rats').getByRole('button', { name: 'It says' }).click();
  await button(page, 'Skip all').click();
  await expect(questions(page)).toHaveCount(0);
});

test('"Skip all" does not take the focus from a box that the learner went to', async ({ page }) => {
  await givePhoto(page);
  await answerSlowly(page);
  await button(page, 'Skip all').click();
  await page.locator('.ask textarea').click();
  await page.keyboard.type('Leave ');
  await expect(questions(page)).toHaveCount(0);
  await page.keyboard.type('out the rats.');
  await expect(page.locator('.ask textarea')).toHaveValue('Leave out the rats.');
});

for (const width of [1280, 360]) {
  test(`a click on an answer does not move the page at ${width} pixels`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 });
    await givePhoto(page);
    await expect
      .poll(async () => page.evaluate<boolean>('[...document.images].every((i) => i.complete)'))
      .toBe(true);
    const top = async () =>
      page.evaluate<number>(
        `[...document.querySelectorAll('.reading')][2].getBoundingClientRect().top`,
      );
    const confirm = question(page, 'Milan').getByRole('button', { name: 'It says Milan' });
    await confirm.scrollIntoViewIfNeeded();
    await page.evaluate('window.scrollBy(0, 150)');
    const before = await top();
    await confirm.click();
    await expect(question(page, 'Milan')).toContainText('You confirmed this.');
    expect(Math.abs((await top()) - before)).toBeLessThan(60);
  });
}

test('typed text stays when a start fails and the learner comes back', async ({ page }) => {
  await givePhoto(page);
  await box(page, '1341').fill('1347');
  await page.route('**/teaching/start', (route) => route.abort());
  await button(page, 'Start learning').click();
  // The first click says that the text is not saved.
  await button(page, 'Start learning').click();
  await expect(page.getByRole('alert')).toBeVisible();
  await toSessions(page);
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
  await expect(button(page, 'Start learning')).toBeVisible();
  await expect(box(page, '1341')).toHaveValue('1347');
});

test('an answer that waits for a change of the objectives says that Suro did not take it', async ({
  page,
}) => {
  await givePhoto(page);
  await page.route('**/objectives/change', async (route) => {
    await new Promise((resolve) => {
      setTimeout(resolve, 500);
    });
    await route.continue();
  });
  await changeBox(page).fill('Leave out the rats.');
  await button(page, 'Ask for this change').click();
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).click();

  await expect(page.getByRole('alert')).toHaveText(
    'Suro did not take your last click, because it changes the objectives now. Click again after that.',
  );
});

test('the learner can go on typing after "Save", and the box stays open', async ({ page }) => {
  await givePhoto(page);
  await answerSlowly(page);
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await box(page, '1341').click();
  await page.keyboard.press('End');
  await page.keyboard.type(' or maybe 1348', { delay: 80 });

  await expect(question(page, '1341')).toContainText('You typed 1347.');
  await expect(box(page, '1341')).toHaveValue('1347 or maybe 1348');
});

test('the second reply of a double click leaves the box of "Change" open', async ({ page }) => {
  await givePhoto(page);
  await answerSlowly(page);
  let answers = 0;
  page.on('requestfinished', (request) => {
    answers += /\/readings\/\d+$/.test(request.url()) ? 1 : 0;
  });
  await question(page, '1341').getByRole('button', { name: 'It says 1341' }).dblclick();
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();

  await expect.poll(() => answers).toBe(2);
  await expect(box(page, '1341')).toBeVisible();
});

const notSaved =
  'You typed an answer that is not saved. Save it, or click again to go on without it.';

test('"Skip all" says what it did, and the learner can open the list again', async ({ page }) => {
  await givePhoto(page);
  await confirm(page, ['1341']);

  await button(page, 'Skip all').click();

  const note = page.locator('.readings-closed');
  await expect(note).toContainText('You skipped 6 readings.');
  await expect(note).toContainText('Suro keeps what it read, and some of it may be wrong.');
  await page.reload();
  await expect(note).toContainText('You skipped 6 readings.');
  await button(page, 'Show them again').focus();
  await page.keyboard.press('Enter');
  await expect(note).toHaveCount(0);
  await expect(questions(page).getByRole('heading')).toBeFocused();
  // The skipped ones are open again, and the answered one can change.
  await confirm(page, ['25']);
  await question(page, '1341').getByRole('button', { name: 'Change' }).click();
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await expect(question(page, '1341')).toContainText('You typed 1347.');
});

test('"Skip all" after an answer to each question does not speak of skipped ones', async ({
  page,
}) => {
  await givePhoto(page);
  await confirm(page, ['1341', '25', 'Milan', 'Genoa', 'Siena']);
  await button(page, 'Next').click();
  await confirm(page, ['fleas']);
  await answerSlowly(page);
  await question(page, 'rats').getByRole('button', { name: 'It says' }).click();
  await button(page, 'Skip all').click();

  const note = page.locator('.readings-closed');
  await expect(note).toContainText('You checked each reading that Suro was not sure of.');
  await expect(note).not.toContainText('skipped');
});

for (const name of ['Skip all', 'Start learning', 'I know this. Go to its quiz']) {
  test(`"${name}" stops once when a typed answer is not saved`, async ({ page }) => {
    await givePhoto(page);
    await box(page, '1341').fill('1347');

    await button(page, name).first().click();

    await expect(page.getByRole('alert')).toHaveText(notSaved);
    await expect(box(page, '1341')).toHaveValue('1347');
    await button(page, name).first().click();
    await expect(questions(page)).toHaveCount(0);
  });
}

test('a saved answer does not stop the start', async ({ page }) => {
  await givePhoto(page);
  await answerSlowly(page);
  await box(page, '1341').fill('1347');
  await question(page, '1341').getByRole('button', { name: 'Save' }).click();
  await button(page, 'Start learning').click();
  await expect(tutor(page)).toHaveCount(1);
});
