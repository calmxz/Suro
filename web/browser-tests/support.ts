import { expect } from '@playwright/test';
import type { Locator, Page, Response, Route } from '@playwright/test';

// The scripted tutor of the browser server: see server/tests/browser_server.py.
export const firstMessage = 'Cells make energy from food.\nWhat do cells make?';
export const strong = 'Suro rates this strong: cells make energy.';
// A material whose first objective has four concepts, so that two strong answers bring the offer.
export const fourConcepts = 'Suro splits this in four. Cells make energy from food.';

/**
 * The text as a new material. The tests of a worker share one owner, and Suro continues the
 * session of a material that the owner gave before.
 */
export function unique(text: string): string {
  return `${text} ${crypto.randomUUID()}`;
}

export function tutor(page: Page) {
  return page.getByRole('article', { name: 'Suro' });
}

export function learner(page: Page) {
  return page.getByRole('article', { name: 'You' });
}

export function messageBox(page: Page) {
  return page.getByLabel('Your message');
}

export function unclearBox(page: Page) {
  return page.getByLabel('What is unclear to you');
}

export function answerBox(page: Page) {
  return page.getByLabel('Your answer', { exact: true });
}

export function panel(page: Page) {
  return page.getByRole('complementary', { name: 'Concepts' });
}

export function comeBack(page: Page) {
  return panel(page).getByRole('region', { name: 'Come back to these' });
}

/** Starts an objective, and waits until the server writes. The screen says so before that. */
export async function startWriting(page: Page, start: Locator) {
  const request = page.waitForRequest('**/teaching/start');
  await start.click();
  const teaching = (await request).url().replace(/\/start$/, '');
  await expect
    .poll(async () => (await page.request.get(teaching)).text(), { intervals: [100] })
    .toContain('"writing":true');
}

/** Gives a material, and waits until the learner can review its objectives. */
export async function giveMaterial(page: Page, material = 'Cells make energy from food.') {
  await page.goto('/');
  await give(page, unique(material));
  await expect(page.getByRole('button', { name: 'Start learning' })).toBeVisible();
}

/** Gives a material, starts the teaching, and waits for the tutor's first message. */
export async function startTeaching(page: Page, material?: string) {
  await giveMaterial(page, material);
  await page.getByRole('button', { name: 'Start learning' }).click();
  await expect(tutor(page)).toHaveCount(1);
  await expect(messageBox(page)).toBeVisible();
}

/**
 * Sends a message, or the answer in another box, and waits until Suro's reply has ended. The box
 * is gone after the last answer of a quiz.
 */
export async function send(page: Page, text: string, box: Locator = messageBox(page)) {
  await box.fill(text);
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('button', { name: 'Send', disabled: true })).toHaveCount(0);
}

export function results(page: Page) {
  return page.getByRole('region', { name: 'What your answers showed' });
}

/** Between two objectives: the suggestion, the next objective, and the choices. */
export function choices(page: Page) {
  return page.getByRole('region', { name: 'What comes next' });
}

/**
 * Teaches the first objective of the default material to its end. Its concept C1 has one quiz
 * question, and its concept C2 has two: explain, then apply.
 */
export async function endTeaching(page: Page, material?: string) {
  await startTeaching(page, material);
  await send(page, strong);
  await send(page, strong);
  await expect(page.getByRole('button', { name: 'Start the quiz' })).toBeVisible();
}

export async function startQuiz(page: Page, material?: string) {
  await endTeaching(page, material);
  await page.getByRole('button', { name: 'Start the quiz' }).click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C1?');
}

/** Answers the three questions of the quiz with these answers. */
export async function answerAll(page: Page, answers: [string, string, string]) {
  for (const text of answers) {
    await send(page, text, answerBox(page));
  }
}

export function button(page: Page, name: string) {
  return page.getByRole('button', { name, exact: true });
}

/** Works on the open idea C1, where Suro asks what is unclear. */
export async function openIdea(page: Page) {
  const fine = 'Cells make energy from food.';
  await startQuiz(page);
  await answerAll(page, ['Suro judges this reteach. Cells eat light.', fine, fine]);
  await button(page, 'Work on Concept C1 now').click();
  await expect(unclearBox(page)).toBeVisible();
}

/** Gets the question of the second try on C1. */
export async function newTry(page: Page) {
  await openIdea(page);
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2');
}

/** Answers each question of the quiz of the second objective. The first answer is the one on C3. */
export async function answerSecondQuiz(page: Page, first?: string) {
  const fine = 'Cells make energy from food.';
  await button(page, 'I know this. Go to its quiz').click();
  await expect(tutor(page).last()).toHaveText('Question 1 on C3?');
  for (const text of [first ?? fine, fine, fine, fine]) {
    await send(page, text, answerBox(page));
  }
}

/** Takes the quiz of the second objective, which is the last one. */
export async function secondQuiz(page: Page, first?: string) {
  await answerSecondQuiz(page, first);
  await expect(page.getByRole('region', { name: 'The final assessment is next' })).toBeVisible();
}

/** Takes the quiz of both objectives. The first answer is the one on C1. */
export async function quizAll(page: Page, first?: string, material?: string) {
  const fine = 'Cells make energy from food.';
  await startQuiz(page, material);
  await answerAll(page, [first ?? fine, fine, fine]);
  await secondQuiz(page);
}

/** Gets a new question on a concept under "Come back to these", such as C1, and answers it. */
export async function secondTry(page: Page, name: string, text: string) {
  await comeBack(page)
    .locator('li')
    .filter({ hasText: `Concept ${name}` })
    .getByRole('button', { name: 'Work on this now' })
    .click();
  await button(page, 'Skip this').click();
  await expect(tutor(page).last()).toContainText('Try 2');
  await send(page, text, answerBox(page));
}

/**
 * Uses up the two new tries on a concept under "Come back to these", such as C1, with this answer.
 * Then the learner leaves the concept for later.
 */
export async function spendTries(page: Page, name: string, text: string) {
  await secondTry(page, name, text);
  await send(page, 'All of it.', unclearBox(page));
  await expect(tutor(page).last()).toContainText('Try 3');
  await send(page, text, answerBox(page));
  await button(page, 'Come back to this later').click();
  await expect(comeBack(page)).toBeVisible();
}

export async function startAssessment(page: Page) {
  await button(page, 'Start the final assessment').click();
  await expect(tutor(page).last()).toHaveText('New use question 1 on Concept C1?');
}

/** A name that no other session has. */
export function newName(start = 'Cells'): string {
  return `${start} ${crypto.randomUUID().slice(0, 8)}`;
}

/** A material whose session gets this name. */
export function named(name: string): string {
  return `Suro names this ${name}. Cells make energy from food.`;
}

export function region(page: Page, name: string) {
  return page.getByRole('region', { name, exact: true });
}

export function sessions(page: Page) {
  return page.getByRole('region', { name: 'Your sessions' });
}

export function session(page: Page, name: string) {
  return sessions(page).getByRole('listitem', { name, exact: true });
}

export async function toSessions(page: Page) {
  await page.getByRole('button', { name: 'Your sessions' }).click();
  await expect(sessions(page)).toBeVisible();
}

export async function give(page: Page, text: string) {
  await page.getByLabel('Or paste the text').fill(text);
  await page.getByRole('button', { name: 'Give Suro this material' }).click();
}

/** Gives a material whose reading fails, and returns the name of its session. */
export async function giveFailing(page: Page): Promise<string> {
  // The whole text is short enough to be the name.
  const text = unique('Suro fails this reading.');
  await page.goto('/');
  await give(page, text);
  await expect(page.getByRole('alert')).toContainText('Suro could not finish reading');
  return text;
}

/** Types the name of a session, and sends its deletion. */
export async function sendDeletion(page: Page, name: string) {
  await session(page, name).getByRole('button', { name: 'Delete' }).click();
  await page.getByLabel('Name of the session').fill(name);
  await page.getByRole('button', { name: 'Delete for good' }).click();
}

/**
 * Holds the requests to this address, or only so many of them. The result waits for the first one,
 * and gives it.
 */
export async function hold(
  page: Page,
  url: string | RegExp,
  only: { times?: number } = {},
): Promise<() => Promise<Route>> {
  let held: Route | undefined;
  await page.route(
    url,
    (route) => {
      held ??= route;
    },
    only,
  );
  return async () => {
    await expect.poll(() => held).toBeDefined();
    if (held === undefined) {
      throw new Error('The page sent no request to hold.');
    }
    return held;
  };
}

/** Waits until the page has handled this answer. */
export async function settled(page: Page, answer: Promise<Response>) {
  await (await answer).finished();
  await page.evaluate(
    () =>
      new Promise((resolve) => {
        setTimeout(resolve, 100);
      }),
  );
}

export function changeBox(page: Page) {
  return page.getByLabel('Ask Suro for a change');
}

/** The address of the open session on the server. */
export async function apiOf(page: Page): Promise<string> {
  const request = page.waitForRequest(/\/api\/materials\/\d+$/);
  await page.reload();
  return (await request).url();
}

export async function openSession(page: Page, name: string) {
  await session(page, name).getByRole('button', { name: 'Open' }).click();
}

/** Sends the text with this button, and waits until the server writes. It gives the teaching's URL. */
export async function sendUntilWriting(
  page: Page,
  box: Locator,
  text: string,
  name = 'Send',
): Promise<string> {
  const path = /\/(teaching\/messages|gap\/(explain|ask))$/;
  const request = page.waitForRequest(path);
  await box.fill(text);
  await button(page, name).click();
  const teaching = (await request).url().replace(path, '/teaching');
  await isWriting(page, teaching, true);
  return teaching;
}

/** Sends a message, and goes to the list while the server writes. It gives the teaching's URL. */
export async function leaveWhileSuroWrites(page: Page, message: string): Promise<string> {
  const teaching = await sendUntilWriting(page, messageBox(page), message);
  await toSessions(page);
  return teaching;
}

export async function isWriting(page: Page, teaching: string, writing: boolean) {
  await expect
    .poll(async () => (await page.request.get(teaching)).text(), { intervals: [100] })
    .toContain(`"writing":${writing}`);
}

/** Sends each request to the server, and never answers the page, as a dead connection does. */
export async function loseAnswers(page: Page, url: string) {
  await page.route(url, (route) => {
    void route.fetch().catch(() => null);
  });
}

/** The first request to this address never gets an answer. The result waits for that request. */
export async function loseFirst(page: Page, url: string | RegExp) {
  let requests = 0;
  await page.route(url, (route) => {
    requests += 1;
    return requests === 1 ? undefined : route.continue();
  });
  return () => expect.poll(() => requests).toBe(1);
}

/** Sends each request to the server, and breaks the connection of the page. */
export async function breakAnswers(page: Page, url: string) {
  await page.route(url, async (route) => {
    void route.fetch().catch(() => null);
    await route.abort();
  });
}

export async function noConnection(page: Page) {
  await page.route('**/teaching', (route) => route.abort());
  await page.route(/\/api\/materials\/\d+$/, (route) => route.abort());
}

export async function hasState(page: Page, url: string, state: string) {
  await expect
    .poll(async () => (await page.request.get(url)).text(), { intervals: [100] })
    .toContain(`"state":"${state}"`);
}
