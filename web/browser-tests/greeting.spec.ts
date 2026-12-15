import { expect, test } from '@playwright/test';

test('the learner app shows a reply from the server and the database', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Say hello' }).click();

  await expect(page.getByRole('status')).toContainText('Hello from the script.');
  await expect(page.getByRole('status').locator('time')).toHaveAttribute(
    'datetime',
    '2026-01-01T00:00:00Z',
  );
});

test('the learner app says so when the server does not answer', async ({ page }) => {
  await page.route('**/api/greetings', (route) => route.abort());
  await page.goto('/');
  await page.getByRole('button', { name: 'Say hello' }).click();

  await expect(page.getByRole('alert')).toContainText('Suro did not answer. Try again.');
});
