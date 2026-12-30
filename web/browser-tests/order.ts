import { expect } from '@playwright/test';
import type { APIRequestContext, APIResponse, Page, Request, Route } from '@playwright/test';
import { named, newName, session } from './support.ts';
import { endSteps } from './worker.ts';

// One order of clicks and answers on the teaching screen: see steps.ts. The order decides when each
// request arrives, and what the page gets back. It checks rules 1 and 2 after each step, rule 3
// each time the screen settles, and rule 4 at the end:
//
// 1. No text that the learner typed is gone, unless Suro saved it.
// 2. A late answer never replaces something newer on the screen.
// 3. The screen never stays busy when no request runs.
// 4. Suro makes at most one paid call of each kind for a message that it saved.

/**
 * What happens to a message. "delivered" is the normal way. "refused" never reaches Suro, and the
 * page gets a refusal. "lost" never reaches Suro either, and "unanswered" does: Suro ends its
 * reply, and then the connection breaks. With "cut", it breaks while Suro still writes.
 */
export type End = 'delivered' | 'refused' | 'lost' | 'unanswered' | 'cut';

/** What happens to a request for the view of the teaching. Suro answers a late one at once. */
export type Poll = 'on time' | 'late' | 'lost';

/** What the learner sees on the teaching screen. The box is null while the session opens. */
type Look = {
  box: string | null;
  isFree: boolean;
  turns: Array<string>;
  alert: string | null;
};

// All in one read, because the screen can change between two. It is a text, because the tests do not
// have the types of a page.
const readScreen = `(() => {
  const box = document.querySelector('#message');
  const button = document.querySelector('.composer button');
  const turns = [...document.querySelectorAll('[role="log"] article')];
  return {
    box: box?.value ?? null,
    isFree: box?.readOnly === false && button?.disabled === false,
    turns: turns.map((turn) => turn.getAttribute('aria-label') + ': ' + turn.textContent),
    alert: document.querySelector('.teaching [role="alert"]')?.textContent ?? null,
  };
})()`;

/** The JSON of an answer of the test server, whose types the tests do not check. */
async function read<T>(answer: Promise<APIResponse>): Promise<T> {
  const body: unknown = await (await answer).json();
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- A wrong type fails the order.
  return body as T;
}

type View = { turns: Array<{ role: string; text: string }> };
/** A request that waits for the order, and the visit of the session that sent it. */
type Held = { route: Route; visit: number };

// A screen that stays busy for so long without a request stays busy forever. Between two polls, it
// waits only 100 ms.
const busyFor = 5000;
// A slow computer needs seconds for a request. After this, the order fails with no rule.
const requestFor = 30_000;

function broken(rule: number, problem: string, details: object): Error {
  return new Error(`Rule ${rule}: ${problem}\n${JSON.stringify(details, null, 2)}`);
}

/** Makes a session whose first reply is there, with no click, because each order needs one. */
async function newSession(
  request: APIRequestContext,
  serverUrl: string,
  name: string,
): Promise<number> {
  const given = await request.post(`${serverUrl}/api/materials/text`, {
    data: { text: named(name) },
  });
  expect(given.ok(), await given.text()).toBe(true);
  const { id } = await read<{ id: number }>(Promise.resolve(given));
  const material = `${serverUrl}/api/materials/${id}`;
  await expect
    .poll(async () => (await read<{ state: string }>(request.get(material))).state, {
      intervals: [20],
    })
    .toBe('ready');
  const started = await request.post(`${material}/teaching/start`, {
    headers: { 'Message-Id': crypto.randomUUID() },
  });
  expect(await started.text()).toContain('"replied"');
  return id;
}

export class Order {
  /** The last look at the screen. A step checks it to see whether the learner can take it. */
  isFree = true;
  isInSession = true;
  /** What the learner typed last. Empty once Suro saved it and it left the box. */
  typed = '';
  readonly messages: Array<Held> = [];
  readonly polls: Array<Held & { response: APIResponse }> = [];
  private readonly running = new Set<Request>();
  /** The cut messages. The page has given up on them, and they can still be on their way. */
  private readonly cuts: Array<Promise<unknown>> = [];
  private readonly name: string;
  private readonly teaching: string;
  private readonly serverUrl: string;
  private readonly page: Page;
  /** Each opening of the session is a new visit. */
  private visit = 1;
  /** The session has shown its conversation in this visit. */
  private isLoaded = false;
  /** The saved turns that the learner has seen. */
  private seen: Array<string> = [];
  /** The learner sent a message in this visit. An older request must not touch the alert then. */
  private hasSent = false;
  /** The alert when the last message of this visit ended. Undefined until then. */
  private lastAlert: string | null | undefined;
  private end: End | 'held' = 'delivered';
  private poll: { how: Poll; skip: number } = { how: 'on time', skip: 0 };
  private arrived = 0;
  private count = 0;

  private constructor(page: Page, serverUrl: string, id: number, name: string) {
    this.page = page;
    this.serverUrl = serverUrl;
    this.teaching = `${serverUrl}/api/materials/${id}/teaching`;
    this.name = name;
  }

  static async start(page: Page, serverUrl: string): Promise<Order> {
    // A button that never comes must fail the order, and not hold it until the test ends.
    page.setDefaultTimeout(10_000);
    const name = newName();
    const id = await newSession(page.request, serverUrl, name);
    const order = new Order(page, serverUrl, id, name);
    page.on('request', (request) => order.running.add(request));
    page.on('requestfinished', (request) => order.running.delete(request));
    page.on('requestfailed', (request) => order.running.delete(request));
    await page.route('**/teaching/messages', (route) => order.onMessage(route));
    await page.route('**/teaching', (route) => order.onPoll(route));
    await page.goto(`/?material=${id}`);
    await order.settle();
    return order;
  }

  /** Plans the request for the view that comes after `skip` others. */
  planPoll(how: Poll, skip = 0) {
    this.poll = { how, skip };
  }

  private async onMessage(route: Route) {
    this.arrived += 1;
    if (this.end === 'held') {
      this.running.delete(route.request());
      this.messages.push({ route, visit: this.visit });
    } else {
      await this.endMessage(route, this.end);
    }
  }

  private async onPoll(route: Route) {
    const { how, skip } = this.poll;
    this.poll = skip > 0 ? { how, skip: skip - 1 } : { how: 'on time', skip: 0 };
    if (skip > 0 || how === 'on time') {
      await route.continue();
    } else if (how === 'lost') {
      await route.abort();
    } else {
      const { visit } = this;
      // Suro answers now, and the answer is slow on its way.
      const response = await route.fetch();
      this.polls.push({ route, visit, response });
      this.running.delete(route.request());
    }
  }

  private async endMessage(route: Route, end: End) {
    if (end === 'delivered') {
      await route.continue();
    } else if (end === 'refused') {
      await route.fulfill({ status: 409, json: { detail: 'Suro is busy.' } });
    } else {
      if (end === 'unanswered') {
        await route.fetch();
      } else if (end === 'cut') {
        this.cuts.push(route.fetch().catch(() => null));
      }
      await route.abort();
    }
  }

  /** Types a new text over what is in the box. The words after it choose what the tutor does. */
  async type(words: string) {
    this.count += 1;
    // With the name of the session, because the server counts the calls by the words.
    const text = `Message ${this.count} on ${this.name}. ${words}`.trim();
    // A reply that Suro still writes can take the box from the learner just before this.
    await this.page
      .getByLabel('Your message')
      .fill(text, { timeout: 1000 })
      .catch(() => null);
    if ((await this.look()).box === text) {
      this.typed = text;
    }
  }

  async send(end: End | 'held', isTwice: boolean) {
    this.end = end;
    const before = this.arrived;
    this.hasSent = true;
    this.lastAlert = undefined;
    // An event, because a click of Playwright waits until the button holds still. A button that is
    // off ignores both.
    const button = this.page.getByRole('button', { name: 'Send' });
    await button.dispatchEvent('click');
    if (isTwice) {
      await button.dispatchEvent('click');
    }
    for (let tries = 0; this.arrived === before && tries < 20; tries += 1) {
      await this.tick();
    }
  }

  async endHeld(place: number, end: End) {
    const [message] = this.messages.splice(place % this.messages.length, 1);
    if (message !== undefined) {
      this.running.add(message.route.request());
      await this.endMessage(message.route, end);
    }
  }

  async endPoll(place: number) {
    const [poll] = this.polls.splice(place % this.polls.length, 1);
    if (poll !== undefined) {
      this.running.add(poll.route.request());
      await poll.route.fulfill({ response: poll.response });
    }
  }

  async leave() {
    await this.page.getByRole('button', { name: 'Your sessions' }).dispatchEvent('click');
    this.isInSession = false;
    this.hasSent = false;
    this.lastAlert = undefined;
  }

  async comeBack(poll: Poll, skip: number) {
    if (this.isInSession) {
      await this.leave();
    }
    this.planPoll(poll, skip);
    this.visit += 1;
    this.isLoaded = false;
    this.isInSession = true;
    const mine = session(this.page, this.name);
    await mine.getByRole('button', { name: 'Open' }).dispatchEvent('click');
  }

  /** Lets the page handle what arrived. */
  private async tick() {
    await this.page.evaluate(
      () =>
        new Promise((resolve) => {
          setTimeout(resolve, 20);
        }),
    );
  }

  private async look(): Promise<Look> {
    return this.page.evaluate<Look>(readScreen);
  }

  /**
   * Waits until no request runs, but for those that the order holds back, and checks rule 3: the
   * screen is free then. It can stay busy while the order holds a request of this visit.
   */
  async settle() {
    const start = Date.now();
    let lastRequest = start;
    for (;;) {
      await this.tick();
      if (this.running.size > 0) {
        lastRequest = Date.now();
        if (lastRequest > start + requestFor) {
          const urls = [...this.running].map((request) => request.url());
          throw new Error(`These requests take too long: ${urls.join(', ')}`);
        }
        continue;
      }
      const now = await this.look();
      const isWaiting = [...this.messages, ...this.polls].some(({ visit }) => visit === this.visit);
      if (!this.isInSession || now.isFree || isWaiting) {
        return;
      }
      if (Date.now() > lastRequest + busyFor) {
        throw broken(3, 'The screen stays busy, and no request runs.', now);
      }
    }
  }

  /** Checks rules 1 and 2 on the screen. */
  async check() {
    if (!this.isInSession) {
      this.isFree = false;
      return;
    }
    const now = await this.look();
    this.isFree = now.isFree;
    if (now.box === null) {
      if (this.isLoaded) {
        throw broken(2, 'The conversation is gone.', now);
      }
      return;
    }
    this.isLoaded = true;
    if (now.box !== this.typed) {
      const saved = (await this.saved()).includes(this.typed);
      if (now.box !== '' || !saved) {
        throw broken(1, 'The box lost what the learner typed.', {
          typed: this.typed,
          saved,
          ...now,
        });
      }
      this.typed = '';
    }
    if (this.seen.some((turn, index) => now.turns[index] !== turn)) {
      throw broken(2, 'The screen went back to an older conversation.', {
        seen: this.seen,
        ...now,
      });
    }
    if (this.lastAlert !== undefined && this.lastAlert !== now.alert) {
      const { lastAlert } = this;
      throw broken(2, 'Something older changed the alert of the last message.', {
        lastAlert,
        ...now,
      });
    }
    if (now.isFree) {
      if (this.hasSent) {
        this.lastAlert = now.alert;
      }
      this.seen = now.turns;
    }
  }

  private async saved(): Promise<Array<string>> {
    const view = await read<View>(this.page.request.get(this.teaching));
    return view.turns.filter(({ role }) => role === 'learner').map(({ text }) => text);
  }

  /** Waits until Suro has answered each cut message. A late one would disturb the next order. */
  async endCuts() {
    await Promise.all(this.cuts);
  }

  /** Ends each request that the order still holds, in the open session, and checks every rule. */
  async finish() {
    if (this.isInSession) {
      this.planPoll('on time');
    } else {
      await this.comeBack('on time', 0);
    }
    while (this.polls.length > 0) {
      await this.endPoll(0);
    }
    while (this.messages.length > 0) {
      await this.endHeld(0, 'delivered');
      await this.settle();
    }
    await this.settle();
    await this.check();
    // Suro can still write a reply whose connection broke.
    await this.endCuts();
    await endSteps(this.serverUrl);
    const saved = await this.saved();
    for (const text of saved) {
      const address = `${this.serverUrl}/test/tutor-calls?message=${encodeURIComponent(text)}`;
      const calls = await read<Record<string, number>>(this.page.request.get(address));
      const isTwice = saved.filter((other) => other === text).length > 1;
      if (isTwice || Object.values(calls).some((number) => number > 1)) {
        throw broken(4, 'Suro paid twice for one message.', { text, calls, saved });
      }
      // Each saved message has a call. Without a count, rule 4 could not fail.
      if (Object.keys(calls).length === 0) {
        throw new Error(`The test server counted no call for this message: ${text}`);
      }
    }
  }
}
