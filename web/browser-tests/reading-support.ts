import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { giveButton, photo, upload } from './photo-support.ts';
import type { Look } from './photo-support.ts';
import { button, messageBox } from './support.ts';

/** The scripted model reads 7 items on this photo, and the scripted OCR finds none of them. */
const doubted: Look = { paper: '#90ffff' };

export const questions = (page: Page) => page.locator('.readings');
export const question = (page: Page, read: string) =>
  questions(page).getByRole('group', { name: read });
export const box = (page: Page, read: string) =>
  question(page, read).getByLabel('Or type what it says');

/** Gives a photo, and waits for the review of its objectives. */
export async function givePhoto(page: Page, look = doubted) {
  await page.goto('/');
  await upload(page).setInputFiles(await photo(page, 'page.jpg', look));
  await giveButton(page).click();
  await expect(button(page, 'Start learning')).toBeVisible();
}

/** Confirms each of these readings. */
export async function confirm(page: Page, reads: Array<string>) {
  for (const read of reads) {
    await question(page, read).getByRole('button', { name: 'It says' }).click();
    await expect(question(page, read)).toContainText('You confirmed this.');
  }
}

/** Sends each answer to the server half a second late. */
export async function answerSlowly(page: Page) {
  await page.route(/\/readings\/(\d+|skip-all)$/, async (route) => {
    await new Promise((resolve) => {
      setTimeout(resolve, 500);
    });
    await route.continue();
  });
}

/** Opens the questions during the session. */
export async function openReadings(page: Page) {
  await expect(messageBox(page)).toBeVisible();
  await button(page, 'Check readings').click();
  await expect(question(page, '1341')).toBeVisible();
}

/** Gives a photo, starts the teaching, and opens the questions. */
export async function startAndOpen(page: Page) {
  await givePhoto(page);
  await button(page, 'Start learning').click();
  await openReadings(page);
}
