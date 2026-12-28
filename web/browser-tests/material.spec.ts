import { expect } from '@playwright/test';
import type { Page, Route } from '@playwright/test';
import { unique } from './support.ts';
import { test } from './worker.ts';

/** The contents of a page that writes this text. */
function textPage(text: string): string {
  return `BT /F1 12 Tf 20 100 Td (${text}) Tj ET`;
}

/** The contents of a page that shows only a picture. */
const picturePage = 'q 100 0 0 100 0 0 cm /Im1 Do Q';

/** A PDF of pages of 200 x 200 points, from the contents of each page. */
function pdfOf(pages: Array<string>): Buffer {
  const image = 'PICTURE';
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    `<< /Type /Pages /Kids [${pages.map((_, n) => `${5 + 2 * n} 0 R`).join(' ')}] /Count ${pages.length} >>`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    `<< /Type /XObject /Subtype /Image /Width ${image.length} /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Length ${image.length} >>\nstream\n${image}\nendstream`,
    ...pages.flatMap((contents, n) => [
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents ${6 + 2 * n} 0 R /Resources << /Font << /F1 3 0 R >> /XObject << /Im1 4 0 R >> >> >>`,
      `<< /Length ${contents.length} >>\nstream\n${contents}\nendstream`,
    ]),
  ];
  // The comment makes each PDF a new material.
  let pdf = `%PDF-1.7\n% ${crypto.randomUUID()}\n`;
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

/** A PDF with one page of text. */
function onePagePdf(): Buffer {
  return pdfOf([textPage('Cells make energy from food.')]);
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
  await page.getByLabel('Upload a file or photos').setInputFiles({
    name: 'Notes.PDF',
    mimeType: 'application/pdf',
    buffer: onePagePdf(),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expectTheObjectives(page);
  await expect(page.getByLabel('Upload a file or photos')).toHaveValue('');
  await page.reload();
  await expectTheObjectives(page);
});

test('the owner pastes a text and sees its objectives', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expectTheObjectives(page);
  await expect(page.getByRole('status')).toContainText('Suro has read your material.');
  await expect(page.getByLabel('Or paste the text')).toHaveValue('');
  await expect(page.getByText('0 words')).toBeVisible();
});

test('a file that is not a PDF gets the problem and the fix', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Upload a file or photos').setInputFiles({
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

test('a file of another type is refused before any request', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/materials/**', (route) => {
    requests += 1;
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('Upload a file or photos').setInputFiles({
    name: 'notes.docx',
    mimeType: 'application/pdf',
    buffer: onePagePdf(),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText(
    'Suro cannot open this type of file. Choose a PDF, or JPG, PNG, or WebP photos, or paste the text.',
  );
  expect(requests).toBe(0);
});

test('a failed reading says so in plain words, and the form stays usable', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('Suro fails this reading.');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText(
    "Suro could not finish reading this material. The problem is on Suro's side.",
  );
  await expect(page.getByLabel('Or paste the text')).toHaveValue('Suro fails this reading.');
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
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
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expectTheObjectives(page);
});

test('the learner app says so when the server does not answer', async ({ page }) => {
  await page.route('**/api/materials/**', (route) => route.abort());
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText('Suro did not answer. Try again.');
});

test('typing a text clears the chosen file, and choosing a file clears the text', async ({
  page,
}) => {
  const pdf = { name: 'notes.pdf', mimeType: 'application/pdf', buffer: onePagePdf() };
  await page.goto('/');
  await page.getByLabel('Upload a file or photos').setInputFiles(pdf);
  await page.getByLabel('Or paste the text').fill('Cells make energy.');

  await expect(page.getByLabel('Upload a file or photos')).toHaveValue('');

  await page.getByLabel('Upload a file or photos').setInputFiles(pdf);

  await expect(page.getByLabel('Or paste the text')).toHaveValue('');
  await expect(page.getByText('0 words')).toBeVisible();
});

test('a file or a text over 25 MB is refused before any request', async ({ page }) => {
  // The text of 13 million characters takes more than 30 seconds on a busy CI runner.
  test.slow();
  let requests = 0;
  await page.route('**/api/materials/**', (route) => {
    requests += 1;
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('Upload a file or photos').setInputFiles({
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
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expectTheObjectives(page);
  expect(failed).toBe(true);
});

test('the form stays busy while status requests fail, and Suro says that it did not answer only after several of them', async ({
  page,
}) => {
  // The first status request waits until the test lets it fail, so that the test sees the busy
  // form. The later ones fail at once.
  let failures = 0;
  let held: Route | undefined;
  await page.route('**/api/materials/*', (route) => {
    if (route.request().method() === 'GET') {
      failures += 1;
      if (held === undefined) {
        held = route;
        return;
      }
      return route.abort();
    }
    return route.continue();
  });
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeDisabled();
  await expect(page.getByLabel('Or paste the text')).toBeDisabled();
  await expect(page.getByLabel('Upload a file or photos')).toBeDisabled();
  await expect.poll(() => held).toBeDefined();
  await held?.abort();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByLabel('Or paste the text')).toHaveValue(/^Cells make energy from food\./);
  expect(failures).toBe(3);
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeEnabled();
});

async function givePdf(page: Page, pages: Array<string>) {
  await page.getByLabel('Upload a file or photos').setInputFiles({
    name: 'notes.pdf',
    mimeType: 'application/pdf',
    buffer: pdfOf(pages),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
}

const pictureReason =
  'Page 2: a page with almost no text that Suro can read, such as a diagram or a blurry photo.';

test('Suro lists the pages that it could not read, and the owner continues without them', async ({
  page,
}) => {
  // The continue waits until the test lets it go on, so that the test sees the busy form.
  let held: Route | undefined;
  await page.route('**/api/materials/*/continue', (route) => {
    held = route;
  });
  await page.goto('/');
  await givePdf(page, [textPage('Cells make energy from food.'), picturePage]);

  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);
  await expect(
    page.getByText('give a clearer file, clearer photos, or the text of the whole material'),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeEnabled();
  await page.reload();
  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);

  await page.getByRole('button', { name: 'Continue without these pages' }).click();

  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeDisabled();
  await expect.poll(() => held).toBeDefined();
  await held?.continue();
  await expectTheObjectives(page);
  await expect(
    page.getByText('Suro could not read page 2. It does not teach or check that page.'),
  ).toBeVisible();
  await page.reload();
  await expectTheObjectives(page);
  await expect(page.getByText('Suro could not read page 2.')).toBeVisible();
});

test('a refused continue shows its message and keeps the list of pages', async ({ page }) => {
  await page.route('**/api/materials/*/continue', (route) =>
    route.fulfill({
      status: 409,
      json: { detail: 'Suro is still working on your other material.' },
    }),
  );
  await page.goto('/');
  await givePdf(page, [textPage('Cells make energy from food.'), picturePage]);
  await page.getByRole('button', { name: 'Continue without these pages' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro is still working on your other material.');
  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);
  await expect(page.getByRole('button', { name: 'Continue without these pages' })).toBeEnabled();
});

test('a material of only pictures cannot go on without them, and the form stays usable', async ({
  page,
}) => {
  await page.goto('/');
  await givePdf(page, [picturePage]);

  await expect(page.getByRole('button', { name: 'Use these pages as pictures' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Continue without these pages' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Start learning' })).toHaveCount(0);
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expectTheObjectives(page);
});

test('a pasted text with no page that Suro can read asks for a clearer text', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Or paste the text').fill('\ue000\ue001 '.repeat(20));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();

  await expect(page.getByRole('alert')).toContainText(
    'Suro could not read any page of this material, so it cannot teach it. It can have broken characters or empty pages.',
  );
  await expect(page.getByRole('button', { name: 'Give Suro this material' })).toBeEnabled();
});

test('the list of pages stays when a continue gets no answer, and a lost answer finds the material', async ({
  page,
}) => {
  // The server takes the first continue, and its answer is lost.
  let lost = false;
  await page.route('**/api/materials/*/continue', async (route) => {
    if (lost) {
      return route.continue();
    }
    lost = true;
    await route.fetch();
    return route.abort();
  });
  await page.goto('/');
  await givePdf(page, [textPage('Cells make energy from food.'), picturePage]);
  await page.getByRole('button', { name: 'Continue without these pages' }).click();

  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);
  await page.getByRole('button', { name: 'Continue without these pages' }).click();
  await expectTheObjectives(page);
});

test('the list of pages stays when a new material is refused or gets no answer', async ({
  page,
}) => {
  await page.goto('/');
  await givePdf(page, [textPage('Cells make energy from food.'), picturePage]);
  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);

  // The browser's own check.
  await page.getByLabel('Upload a file or photos').setInputFiles({
    name: 'notes.docx',
    mimeType: 'application/pdf',
    buffer: onePagePdf(),
  });
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expect(page.getByRole('alert')).toContainText('Suro cannot open this type of file.');
  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);

  // The server's check.
  await page.getByLabel('Or paste the text').fill('   ');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expect(page.getByRole('alert')).toHaveText(
    'The text is empty. Paste the text of your material.',
  );
  await expect(page.getByRole('listitem')).toHaveText([pictureReason]);

  // No answer.
  await page.route('**/api/materials/text', (route) => route.abort());
  await page.getByLabel('Or paste the text').fill(unique('Cells make energy from food.'));
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expect(page.getByRole('alert')).toHaveText('Suro did not answer. Try again.');
  await expect(page.getByRole('button', { name: 'Continue without these pages' })).toBeEnabled();

  // A material that the server takes replaces the list.
  await page.unroute('**/api/materials/text');
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
  await expectTheObjectives(page);
  await expect(page.getByText(pictureReason)).toHaveCount(0);
});
