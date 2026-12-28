import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { giveButton, names, photo, readable, upload } from './photo-support.ts';
import { test } from './worker.ts';

const textBox = (page: Page) => page.getByLabel('Or paste the text');
const alert = (page: Page) => page.getByRole('alert');
const pdfOrPhotos = 'Choose one PDF, or photos of the pages, but not both.';

const words = (name: string, mimeType: string) => ({
  name,
  mimeType,
  buffer: Buffer.from('Plain words.'),
});
const pdf = words('notes.pdf', 'application/pdf');
const docx = (name: string) => words(name, 'application/octet-stream');

/** A promise, and the function that ends it. */
function gate() {
  let open: (() => void) | undefined;
  const opened = new Promise<void>((resolve) => {
    open = resolve;
  });
  return { open: () => open?.(), opened };
}

for (const wrong of ['four.heic', 'four.gif']) {
  test(`photos with ${wrong} name that file, and no PDF`, async ({ page }) => {
    await page.goto('/');
    const good = await photo(page, 'good.jpg', readable);
    await upload(page).setInputFiles([good, good, good, docx(wrong)]);

    await expect(alert(page)).toBeVisible();
    await expect.soft(alert(page)).not.toHaveText(pdfOrPhotos);
    await expect(alert(page)).toContainText(wrong);
  });
}

test('two Word files are named, and not called a PDF with photos', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles([docx('one.docx'), docx('two.docx')]);

  await expect(alert(page)).toBeVisible();
  await expect(alert(page)).not.toHaveText(pdfOrPhotos);
});

test('a refused PDF with a photo keeps the typed text', async ({ page }) => {
  await page.goto('/');
  const good = await photo(page, 'good.jpg', readable);
  await textBox(page).fill('Cells.');
  await upload(page).setInputFiles([good, pdf]);

  await expect(alert(page)).toBeVisible();
  await expect(textBox(page)).toHaveValue('Cells.');
});

test('a photo that nobody can open keeps the typed text', async ({ page }) => {
  await page.goto('/');
  await textBox(page).fill('Cells.');
  await upload(page).setInputFiles(words('broken.jpg', 'image/jpeg'));

  await expect(alert(page)).toContainText('broken.jpg');
  await expect(names(page)).toHaveCount(0);
  await expect(textBox(page)).toHaveValue('Cells.');
});

test('a file of a wrong type keeps the photos in the list', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles([
    await photo(page, 'one.jpg', readable),
    await photo(page, 'two.jpg', readable),
  ]);
  await expect(names(page)).toHaveCount(2);
  await upload(page).setInputFiles(docx('notes.docx'));

  await expect(names(page)).toHaveText(['Page 1: one.jpg', 'Page 2: two.jpg']);
});

test('the refusal of a choice goes away when Suro gets the photos', async ({ page }) => {
  let letGo: (() => void) | undefined;
  const held = new Promise<void>((resolve) => {
    letGo = resolve;
  });
  await page.route('**/api/materials/*', async (route) => {
    if (route.request().method() === 'GET') {
      await held;
    }
    await route.continue();
  });
  await page.goto('/');
  const good = await photo(page, 'one.jpg', readable);
  await upload(page).setInputFiles([good, await photo(page, 'two.jpg', readable)]);
  await expect(names(page)).toHaveCount(2);
  await upload(page).setInputFiles([good, pdf]);
  await expect(alert(page)).toHaveText(pdfOrPhotos);
  await expect(names(page)).toHaveCount(2);
  const reads = page.waitForRequest(
    (request) => request.method() === 'GET' && /\/api\/materials\/\d+$/.test(request.url()),
  );
  await giveButton(page).click();

  await reads;
  await expect.soft(alert(page), 'while Suro reads').toHaveCount(0);
  letGo?.();
  await expect(page.getByText('Suro has read your material.')).toBeVisible();
  await expect(names(page)).toHaveCount(0);
  await expect(alert(page), 'when the material is ready').toHaveCount(0);
});

test('Suro says that it left out photos, also when one is broken', async ({ page }) => {
  await page.goto('/');
  const small = await photo(page, 'page.jpg', { ...readable, width: 300, height: 400 });
  const files = Array.from({ length: 22 }, () => small);
  files[4] = words('broken.jpg', 'image/jpeg');
  await upload(page).setInputFiles(files);

  await expect(names(page)).toHaveCount(19);
  await expect(alert(page).filter({ hasText: 'broken.jpg' })).toBeVisible();
  await expect(alert(page).filter({ hasText: 'left out' })).toBeVisible();
});

test('the choice says that a page with broken text is left out', async ({ page }) => {
  await page.route('**/api/materials/*', async (route) => {
    if (route.request().method() !== 'GET') {
      await route.continue();
      return;
    }
    const response = await route.fetch();
    const pages = '[{"number":1,"reason":"picture"},{"number":2,"reason":"broken_text"}]';
    const body = await response.text();
    await route.fulfill({
      response,
      body: body.replace(/"unreadable_pages":\[\{[^\]]*\]/, `"unreadable_pages":${pages}`),
    });
  });
  await page.goto('/');
  await upload(page).setInputFiles(await photo(page, 'diagram.jpg', { paper: '#fff' }));
  await giveButton(page).click();

  const choice = page.getByRole('region', { name: 'Suro could not read some pages' });
  await expect(choice.getByRole('listitem')).toHaveCount(2);
  await expect(
    choice.getByRole('button', { name: 'Use the other pages as pictures' }),
  ).toBeVisible();
  await expect(choice).toContainText('Suro still leaves out page 2, because of the broken text.');
});

test('a photo that is ready after the learner typed a text is dropped', async ({ page }) => {
  // As a text, because these tests have no types of the browser.
  await page.addInitScript(`
    const open = window.createImageBitmap.bind(window);
    const held = new Promise((resolve) => { window.letGo = resolve; });
    window.createImageBitmap = async (...all) => { await held; return open(...all); };
    const address = URL.createObjectURL.bind(URL);
    window.made = 0;
    URL.createObjectURL = (data) => { window.made += 1; return address(data); };
  `);
  await page.goto('/');
  await upload(page).setInputFiles(await photo(page, 'late.jpg', readable));
  await expect(page.getByText('Your browser is checking the photos.')).toBeVisible();
  await textBox(page).fill('Cells.');
  await page.evaluate('window.letGo()');
  await expect.poll(() => page.evaluate('window.made')).toBe(1);
  // The photo is ready now. After two frames, the screen would show it.
  await page.evaluate(
    'new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done())))',
  );

  await expect(names(page)).toHaveCount(0);
  await expect(textBox(page)).toHaveValue('Cells.');
  await expect(giveButton(page)).toBeEnabled();
});

test('the alert about a photo that Suro cannot open goes away when Suro gets the others', async ({
  page,
}) => {
  const [taken, read] = [gate(), gate()];
  await page.route('**/api/materials/photos', async (route) => {
    await taken.opened;
    await route.continue();
  });
  await page.route(/\/api\/materials\/\d+$/, async (route) => {
    await read.opened;
    const response = await route.fetch();
    // The reading fails on the side of Suro.
    const body = (await response.text()).replace('"state":"ready"', '"state":"failed"');
    await route.fulfill({ response, body });
  });
  await page.goto('/');
  await upload(page).setInputFiles([
    await photo(page, 'one.jpg', readable),
    { name: 'broken.jpg', mimeType: 'image/jpeg', buffer: Buffer.from('Plain words.') },
    await photo(page, 'two.jpg', readable),
  ]);
  const old = page.getByRole('alert').filter({ hasText: 'broken.jpg' });
  await expect(old).toBeVisible();
  await expect(names(page)).toHaveText(['Page 1: one.jpg', 'Page 2: two.jpg']);

  const gives = page.waitForRequest('**/api/materials/photos');
  await giveButton(page).click();
  await gives;
  await expect.soft(old, 'while Suro receives the photos').toHaveCount(0, { timeout: 2000 });

  const reads = page.waitForRequest(/\/api\/materials\/\d+$/);
  taken.open();
  await reads;
  await expect.soft(old, 'while Suro reads').toHaveCount(0, { timeout: 2000 });

  read.open();
  await expect(page.getByText('Suro could not finish reading this material.')).toBeVisible();
  await expect.soft(old, 'after a failed reading').toHaveCount(0, { timeout: 2000 });
});
