import { expect } from '@playwright/test';
import type { Page } from '@playwright/test';
import { test } from './worker.ts';

interface Look {
  /** The scripted OCR reads a green page, fails on a red one, and finds no text on another. */
  paper: string;
  sharp?: boolean;
  width?: number;
  height?: number;
}

/** A JPEG that the browser draws. Lines like text make it sharp. */
async function photo(page: Page, name: string, look: Look) {
  const { paper, sharp = true, width = 1200, height = 1600 } = look;
  // As a text, because these tests have no types of the browser.
  const base64 = await page.evaluate<string>(`(() => {
    const canvas = document.createElement('canvas');
    canvas.width = ${width};
    canvas.height = ${height};
    const context = canvas.getContext('2d');
    context.fillStyle = '${paper}';
    context.fillRect(0, 0, ${width}, ${height});
    context.fillStyle = '#000';
    context.font = '30px sans-serif';
    for (let y = 60; ${sharp} && y < ${height}; y += 60) {
      context.fillText('Cells make energy from food. ' + crypto.randomUUID(), 40, y);
    }
    return canvas.toDataURL('image/jpeg', 0.95).split(',')[1];
  })()`);
  return { name, mimeType: 'image/jpeg', buffer: Buffer.from(base64, 'base64') };
}

const readable: Look = { paper: '#90ff90' };
const upload = (page: Page) => page.getByLabel('Upload a file or photos');
const giveButton = (page: Page) => page.getByRole('button', { name: 'Give Suro this material' });
const names = (page: Page) => page.locator('.photo-name');

test('the learner orders the photos of the pages and gets the objectives', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles([
    await photo(page, 'second.jpg', readable),
    // The OCR fails on this one, so Suro names its page.
    await photo(page, 'first.jpg', { paper: '#ff9090' }),
  ]);
  await expect(names(page)).toHaveText(['Page 1: second.jpg', 'Page 2: first.jpg']);
  await page.getByRole('button', { name: 'Move page 2 up' }).click();
  await upload(page).setInputFiles(await photo(page, 'extra.jpg', readable));
  await expect(names(page)).toHaveText([
    'Page 1: first.jpg',
    'Page 2: second.jpg',
    'Page 3: extra.jpg',
  ]);
  await page.getByRole('button', { name: 'Remove page 3' }).click();
  await giveButton(page).click();

  await expect(page.getByText('Suro read page 1 only as a picture')).toBeVisible();
  await expect(page.getByRole('heading', { level: 2 })).toHaveText('The test material');
  await expect(names(page)).toHaveCount(0);
});

test('a poor photo gets its warnings, and a new photo in its place has none', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles(
    await photo(page, 'poor.jpg', { paper: '#202020', sharp: false, width: 600, height: 800 }),
  );
  const warnings = page.locator('.photo-warning');
  await expect(warnings).toHaveText([
    'This photo looks blurry.',
    'This photo looks dark.',
    'This photo is small, so its text can be hard to read.',
  ]);
  await expect(giveButton(page)).toBeEnabled();

  await page.getByLabel('Replace page 1').setInputFiles(await photo(page, 'good.jpg', readable));

  await expect(names(page)).toHaveText(['Page 1: good.jpg']);
  await expect(warnings).toHaveCount(0);
});

test('a photo becomes at most 2000 pixels long before it leaves the browser', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles(
    await photo(page, 'large.jpg', { ...readable, width: 3000, height: 4000 }),
  );

  const image = page.getByRole('img', { name: 'Photo of page 1' });
  await expect(image).toBeVisible();
  const size = await page.evaluate<Array<number>>(
    `[...document.querySelectorAll('.photos img')].flatMap((i) => [i.naturalWidth, i.naturalHeight])`,
  );
  expect(size).toEqual([1500, 2000]);
});

test('a sideways photo of a phone is turned upright', async ({ page }) => {
  await page.goto('/');
  const wide = await photo(page, 'sideways.jpg', { ...readable, width: 1600, height: 1200 });
  // The note in a photo (Exif) that says: turn it by 90 degrees.
  const note = Buffer.from(
    'ffe10022457869660000' + '49492a0008000000' + '0100' + '120103000100000006000000' + '00000000',
    'hex',
  );
  const buffer = Buffer.concat([wide.buffer.subarray(0, 2), note, wide.buffer.subarray(2)]);
  await upload(page).setInputFiles({ ...wide, buffer });

  await expect(page.getByRole('img', { name: 'Photo of page 1' })).toBeVisible();
  const size = await page.evaluate<Array<number>>(
    `[...document.querySelectorAll('.photos img')].flatMap((i) => [i.naturalWidth, i.naturalHeight])`,
  );
  expect(size).toEqual([1200, 1600]);
});

test('a file that is no photo is named, and the good photos stay', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles([
    await photo(page, 'good.jpg', readable),
    { name: 'broken.png', mimeType: 'image/png', buffer: Buffer.from('Plain words.') },
  ]);

  await expect(page.getByRole('alert')).toHaveText(
    'Suro cannot open broken.png. Use a JPG, PNG, or WebP photo.',
  );
  await expect(names(page)).toHaveText(['Page 1: good.jpg']);
});

test('a PDF and photos together are refused, and a text replaces the photos', async ({ page }) => {
  await page.goto('/');
  const good = await photo(page, 'good.jpg', readable);
  await upload(page).setInputFiles([
    good,
    { name: 'notes.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-') },
  ]);
  await expect(page.getByRole('alert')).toHaveText(
    'Choose one PDF, or photos of the pages, but not both.',
  );
  await upload(page).setInputFiles(good);
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(names(page)).toHaveCount(1);

  await page.getByLabel('Or paste the text').fill('Cells.');

  await expect(names(page)).toHaveCount(0);
});

test('Suro takes 20 photos and says that it left out the others', async ({ page }) => {
  await page.goto('/');
  const small = await photo(page, 'page.jpg', { ...readable, width: 300, height: 400 });
  await upload(page).setInputFiles(Array.from({ length: 21 }, () => small));

  await expect(names(page)).toHaveCount(20);
  await expect(page.getByRole('alert')).toHaveText(
    'Suro takes at most 20 photos. It left out the others.',
  );
});

test('a photo of a diagram waits for the learner, who uses it as a picture', async ({ page }) => {
  await page.goto('/');
  await upload(page).setInputFiles(await photo(page, 'diagram.jpg', { paper: '#fff' }));
  await giveButton(page).click();

  await expect(page.getByRole('heading', { name: 'Suro could not read some pages' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Continue without these pages' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Use these pages as pictures' }).click();

  await expect(page.getByRole('heading', { level: 2 })).toHaveText('The test material');
  await expect(page.getByText('Suro read page 1 only as a picture')).toBeVisible();
});

test('when the OCR fails, Suro goes on alone and names the pages that it could not check', async ({
  page,
}) => {
  await page.goto('/');
  await upload(page).setInputFiles([
    await photo(page, 'one.jpg', { paper: '#ff9090' }),
    await photo(page, 'two.jpg', readable),
  ]);
  await giveButton(page).click();

  await expect(page.getByText('Suro read page 1 only as a picture')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
});
