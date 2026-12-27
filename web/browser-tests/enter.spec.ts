import { devices, expect } from '@playwright/test';
import {
  answerBox,
  hold,
  learner,
  messageBox,
  startQuiz,
  startTeaching,
  tutor,
} from './support.ts';
import { test } from './worker.ts';

test('on a computer, Shift+Enter makes a new line and Enter sends the message', async ({
  page,
}) => {
  await startTeaching(page);

  await messageBox(page).fill('Cells');
  await messageBox(page).press('Shift+Enter');
  await messageBox(page).pressSequentially('make energy.');
  await expect(messageBox(page)).toHaveValue('Cells\nmake energy.');
  await expect(learner(page)).toHaveCount(0);
  await messageBox(page).press('Enter');

  await expect(tutor(page)).toHaveCount(2);
  expect(await learner(page).innerText()).toBe('Cells\nmake energy.');
  await expect(messageBox(page)).toHaveValue('');
});

test('on a computer, Alt+Enter does not send, because it makes a new line on a Mac', async ({
  page,
}) => {
  await startTeaching(page);

  await messageBox(page).fill('Cells');
  await messageBox(page).press('Alt+Enter');

  await expect(learner(page)).toHaveCount(0);
  await expect(messageBox(page)).toHaveValue(/^Cells/);
});

test('on a computer, Enter sends the answer to a quiz question', async ({ page }) => {
  await startQuiz(page);

  await answerBox(page).fill('Cells make energy from food.');
  await answerBox(page).press('Enter');

  await expect(tutor(page).last()).toHaveText('Question 1 on C2?');
});

test('Enter sends nothing while a keyboard for another language composes a word', async ({
  page,
}) => {
  await startTeaching(page);
  const keyboard = await page.context().newCDPSession(page);

  await messageBox(page).focus();
  await keyboard.send('Input.imeSetComposition', {
    text: 'さいぼう',
    selectionStart: 4,
    selectionEnd: 4,
  });
  // Only the key, with no line break: the keyboard for the other language takes that.
  await keyboard.send('Input.dispatchKeyEvent', {
    type: 'rawKeyDown',
    key: 'Enter',
    code: 'Enter',
    windowsVirtualKeyCode: 13,
  });
  await expect(messageBox(page)).toHaveValue('さいぼう');
  await expect(learner(page)).toHaveCount(0);
  await keyboard.send('Input.insertText', { text: '細胞' });
  await expect(messageBox(page)).toHaveValue('細胞');
  // Safari ends the word before it tells of the key. Only the code 229 then marks the key.
  await messageBox(page).dispatchEvent('keydown', { key: 'Enter', keyCode: 229 });
  await expect(learner(page)).toHaveCount(0);

  await page.keyboard.press('Enter');
  await expect(learner(page)).toHaveText('細胞');
});

test('Enter sends no empty message, and no second one while the first is on its way or the key stays down', async ({
  page,
}) => {
  await startTeaching(page);
  let requests = 0;
  page.on('request', (request) => {
    requests += request.url().endsWith('/teaching/messages') ? 1 : 0;
  });
  const held = await hold(page, '**/teaching/messages');

  await messageBox(page).press('Enter');
  await expect(page.getByRole('alert')).toHaveText('The message is empty. Write a message first.');
  expect(requests).toBe(0);
  await messageBox(page).fill('Cells make energy.');
  await page.keyboard.down('Enter');
  const route = await held();
  await expect(page.getByRole('button', { name: 'Send' })).toBeDisabled();
  await page.keyboard.down('Enter');
  await page.keyboard.up('Enter');
  await page.keyboard.press('Enter');
  expect(requests).toBe(1);

  // The refused message is back in the box, and a key that is still down does not send it again.
  await page.keyboard.down('Enter');
  await route.fulfill({ status: 409, json: { detail: 'Suro is still writing.' } });
  await expect(page.getByRole('button', { name: 'Send' })).toBeEnabled();
  await page.keyboard.down('Enter');
  await expect(page.getByRole('alert')).toHaveText('Suro is still writing.');
  await expect(messageBox(page)).toHaveValue('Cells make energy.');
  expect(requests).toBe(1);
});

test('in the box to paste a material, Enter makes a new line', async ({ page }) => {
  await page.goto('/');
  const box = page.getByLabel('Or paste the text');

  await box.fill('Cells');
  await box.press('Enter');

  await expect(box).toHaveValue('Cells\n');
});

test.describe('on a phone', () => {
  const { viewport, userAgent, deviceScaleFactor, isMobile, hasTouch } = devices['Pixel 7'];
  test.use({ viewport, userAgent, deviceScaleFactor, isMobile, hasTouch });

  test('Enter makes a new line, and the button sends', async ({ page }) => {
    await startTeaching(page);

    await messageBox(page).fill('Cells');
    await messageBox(page).press('Enter');
    await messageBox(page).pressSequentially('make energy.');
    await expect(messageBox(page)).toHaveValue('Cells\nmake energy.');
    await expect(learner(page)).toHaveCount(0);
    await page.getByRole('button', { name: 'Send' }).tap();

    await expect(tutor(page)).toHaveCount(2);
  });
});
