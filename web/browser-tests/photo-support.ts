import type { Page } from '@playwright/test';

export interface Look {
  /**
   * The scripted OCR reads a green page, fails on a red one, reads a cyan one in another way than
   * the model, and finds no text on another.
   */
  paper: string;
  sharp?: boolean;
  width?: number;
  height?: number;
}

/** A JPEG that the browser draws. Lines like text make it sharp. */
export async function photo(page: Page, name: string, look: Look) {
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

export const readable: Look = { paper: '#90ff90' };
export const upload = (page: Page) => page.getByLabel('Upload a file or photos');
export const giveButton = (page: Page) =>
  page.getByRole('button', { name: 'Give Suro this material' });
export const names = (page: Page) => page.locator('.photo-name');

/** The width and the height of each photo on the screen, in pixels. */
export async function photoSizes(page: Page) {
  return page.evaluate<Array<number>>(
    `[...document.querySelectorAll('.photos img')].flatMap((i) => [i.naturalWidth, i.naturalHeight])`,
  );
}
