import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { give, unique } from './support.ts';
import { test } from './worker.ts';

const slow = 'Suro reads this slowly.';
const receiving = 'Suro is receiving your material.';
const checking = 'Suro is checking the pages.';
const writing = 'Suro is writing the objectives.';
const minutes = 'This can take a few minutes.';

/** Collects what a screen reader hears: each text that is added to the status, or that changes. */
async function listen(page: Page): Promise<Array<string>> {
  const heard: Array<string> = [];
  page.on('console', (message) => {
    if (message.text().startsWith('Heard: ')) {
      heard.push(message.text().slice('Heard: '.length));
    }
  });
  await page.evaluate(`
    new MutationObserver((changes) => {
      for (const { type, target, addedNodes } of changes) {
        for (const node of type === 'characterData' ? [target] : addedNodes) {
          console.log('Heard: ' + node.textContent);
        }
      }
    }).observe(document.querySelector('[role=status]'), {
      childList: true,
      characterData: true,
      subtree: true,
    });
  `);
  return heard;
}

test('a screen reader hears each step of a reading once', async ({ page }) => {
  await page.goto('/');
  const heard = await listen(page);
  await give(page, unique(slow));
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();

  await expect
    .poll(() => heard)
    .toEqual([receiving, checking, writing, 'Suro has read your material.']);
  // Without this, a new step would repeat every other text of the status.
  await expect(page.getByRole('status')).toHaveAttribute('aria-atomic', 'false');
});

test('a reload shows the step that Suro is in', async ({ page }) => {
  await page.goto('/');
  await give(page, unique(slow));
  await expect(page.getByRole('status')).toHaveText(writing);
  await page.reload();

  await expect(page.getByRole('status')).toHaveText(writing);
});

test('only a long material can take a few minutes, and a screen reader hears that once', async ({
  page,
}) => {
  await page.goto('/');
  const heard = await listen(page);
  await give(page, unique(`${slow} ${'Cells make energy. '.repeat(1700)}`));
  await expect(page.getByRole('status')).toHaveText(`${writing}${minutes}`);
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();

  await expect
    .poll(() => heard)
    .toEqual([receiving, checking, minutes, writing, 'Suro has read your material.']);
});

test('a second try of a refused split names the writing of the objectives from the click on', async ({
  page,
}) => {
  await page.goto('/');
  await give(page, unique(`${slow} Suro refuses this split once.`));
  const again = page.getByRole('button', { name: 'Try again' });
  await expect(again).toBeVisible();
  const heard = await listen(page);
  await again.click();
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();

  await expect.poll(() => heard).toEqual([writing, 'Suro has read your material.']);
});
