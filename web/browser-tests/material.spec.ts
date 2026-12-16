import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

// The tests share one server and one owner, who can have one step at a time, so they run in order.
test.describe.configure({ mode: 'serial' });

/** A PDF with one blank page. */
function onePagePdf(): Buffer {
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>',
  ];
  let pdf = '%PDF-1.7\n';
  const offsets = objects.map((body, index) => {
    const offset = pdf.length;
    pdf += `${index + 1} 0 obj\n${body}\nendobj\n`;
    return offset;
  });
  const xref = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  pdf += offsets.map((offset) => `${String(offset).padStart(10, '0')} 00000 n \n`).join('');
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf);
}

async function expectTheObjectives(page: Page) {
  await expect(page.getByRole('heading', { level: 2 })).toHaveText('The test material');
  await expect(page.getByRole('heading', { level: 3 })).toHaveText([
    'Objective O1',
    'Objective O2',
  ]);
  await expect(page.locator('section ol ol li')).toHaveText([
    'Concept C1',
    'Concept C2',
    'Concept C3',
    'Concept C4',
  ]);
}

test('the owner gives a PDF and sees its objectives, also after a reload', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('PDF file').setInputFiles({
    name: 'Notes.PDF',
    mimeType: 'application/pdf',
    buffer: onePagePdf(),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expectTheObjectives(page);
  await expect(page.getByLabel('PDF file')).toHaveValue('');
  await page.reload();
  await expectTheObjectives(page);
});

test('the owner pastes a text and sees its objectives', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expectTheObjectives(page);
  await expect(page.getByRole('status')).toContainText('Suro has read your material.');
  await expect(page.getByLabel('Or paste the text')).toHaveValue('');
  await expect(page.getByText('0 words')).toBeVisible();
});

test('a file that is not a PDF gets the problem and the fix', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('PDF file').setInputFiles({
    name: 'notes.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('Plain words, not a PDF.'),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText(
    'This file is not a PDF that Suro can open. Choose a PDF file, or paste the text.',
  );
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeEnabled();
});

test('the page counts the words of the pasted text as the owner types', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');

  await expect(page.getByText('5 words')).toBeVisible();
  await expect(page.getByRole('status')).not.toContainText('words');
});

test('a file whose name does not end in .pdf is refused before any request', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/materials/**', (route) => {
    requests += 1;
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('PDF file').setInputFiles({
    name: 'notes.docx',
    mimeType: 'application/pdf',
    buffer: onePagePdf(),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText(
    'The name of this file does not end in .pdf. Choose a PDF file, or paste the text.',
  );
  expect(requests).toBe(0);
});

test('a failed split says so in plain words, and the form stays usable', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Suro fails this split.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText(
    "Suro could not finish reading this material. The problem is on Suro's side.",
  );
  await expect(page.getByLabel('Or paste the text')).toHaveValue('Suro fails this split.');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expectTheObjectives(page);
});

test('a material too long for the model says so, and the form stays usable', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Suro finds this too long.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toHaveText(
    'This material is too long for Suro. Give a shorter part of it.',
  );
  await expect(page.getByLabel('Or paste the text')).toHaveValue('Suro finds this too long.');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expectTheObjectives(page);
});

test('the learner app says so when the server does not answer', async ({ page }) => {
  await page.route('**/api/materials/**', (route) => route.abort());
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText('Suro did not answer. Try again.');
});

test('typing a text clears the chosen file, and choosing a file clears the text', async ({
  page,
}) => {
  const pdf = { name: 'notes.pdf', mimeType: 'application/pdf', buffer: onePagePdf() };
  await page.goto('/');
  await page.getByLabel('PDF file').setInputFiles(pdf);
  await page.getByLabel('Or paste the text').fill('Cells make energy.');

  await expect(page.getByLabel('PDF file')).toHaveValue('');

  await page.getByLabel('PDF file').setInputFiles(pdf);

  await expect(page.getByLabel('Or paste the text')).toHaveValue('');
  await expect(page.getByText('0 words')).toBeVisible();
});

test('a file or a text over 25 MB is refused before any request', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/materials/**', (route) => {
    requests += 1;
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('PDF file').setInputFiles({
    name: 'notes.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.alloc(25 * 1024 * 1024 + 1),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toHaveText(
    'This file is larger than 25 MB. Choose a file of 25 MB or less.',
  );

  await page.getByLabel('Or paste the text').fill('\u00e9'.repeat(13 * 1024 * 1024));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toHaveText(
    'This text is larger than 25 MB. Paste a shorter text.',
  );
  expect(requests).toBe(0);
});

test('Suro keeps asking about a material after one status request fails', async ({ page }) => {
  let failed = false;
  await page.route('**/api/materials/*', (route) => {
    if (route.request().method() === 'GET' && !failed) {
      failed = true;
      return route.abort();
    }
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expectTheObjectives(page);
  expect(failed).toBe(true);
});

test('Suro says that it did not answer only after several failed status requests', async ({
  page,
}) => {
  let failures = 0;
  await page.route('**/api/materials/*', (route) => {
    if (route.request().method() === 'GET') {
      failures += 1;
      return route.abort();
    }
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Cells make energy from food.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeDisabled();
  await expect(page.getByLabel('Or paste the text')).toBeDisabled();
  await expect(page.getByLabel('PDF file')).toBeDisabled();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByLabel('Or paste the text')).toHaveValue('Cells make energy from food.');
  expect(failures).toBe(3);
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeEnabled();
});
