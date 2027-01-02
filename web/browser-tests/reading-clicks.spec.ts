import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { giveButton, photo, upload } from './photo-support.ts';
import { button, sessions, toSessions } from './support.ts';
import { test } from './worker.ts';

const doubted = { paper: '#90ffff' };
const questions = (page: Page) => page.locator('.readings');
const question = (page: Page, read: string) => questions(page).getByRole('group', { name: read });
const box = (page: Page, read: string) => question(page, read).getByLabel('Or type what it says');
const slowly = async (page: Page, url: RegExp) =>
  page.route(url, async (route) => {
    await new Promise((resolve) => {
      setTimeout(resolve, 500);
    });
    await route.continue();
  });
const reading = /\/readings\/(\d+|skip-all)$/;
const all = ['1341', '25', 'Milan', 'Genoa', 'Siena', 'fleas', 'rats'];

async function givePhoto(page: Page) {
  await page.goto('/');
  await upload(page).setInputFiles(await photo(page, 'page.jpg', doubted));
  await giveButton(page).click();
  await expect(button(page, 'Start learning')).toBeVisible();
  await expect(questions(page)).toBeVisible();
}

test('"Skip all" right after the answer to the last question closes the list', async ({ page }) => {
  await givePhoto(page);
  for (const read of all.slice(0, 5)) {
    await question(page, read).getByRole('button', { name: 'It says' }).click();
  }
  await button(page, 'Next').click();
  await question(page, 'fleas').getByRole('button', { name: 'It says' }).click();
  await expect(question(page, 'fleas')).toContainText('You confirmed this.');
  await slowly(page, reading);
  await question(page, 'rats').getByRole('button', { name: 'It says' }).click();
  await button(page, 'Skip all').click();
  await expect(questions(page)).toHaveCount(0);
});

test('"Skip all" does not take the focus from a box that the learner went to', async ({ page }) => {
  await givePhoto(page);
  await slowly(page, reading);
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
  await expect(page.getByRole('alert')).toBeVisible();
  await toSessions(page);
  await sessions(page).getByRole('button', { name: 'Open' }).first().click();
  await expect(button(page, 'Start learning')).toBeVisible();
  await expect(box(page, '1341')).toHaveValue('1347');
});
