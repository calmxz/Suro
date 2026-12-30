import type { Page } from '@playwright/test';
import {
  asyncModelRun,
  boolean,
  commands,
  constant,
  constantFrom,
  nat,
  noBias,
  oneof,
  tuple,
} from 'fast-check';
import type { Arbitrary, AsyncCommand } from 'fast-check';
import { Order } from './order.ts';
import type { End, Poll } from './order.ts';

// The steps of a random order. fast-check leaves out a step that the learner cannot take now.

export type Step = AsyncCommand<Order, null>;

/** After a quick step, the next one comes at once, and not when the screen has settled. */
function step(
  name: string,
  isPossible: (order: Order) => boolean,
  act: (order: Order) => Promise<void>,
  isQuick = false,
): Step {
  return {
    toString: () => name,
    check: isPossible,
    run: async (order) => {
      await act(order);
      if (!isQuick) {
        await order.settle();
      }
      await order.check();
    },
  };
}

type Kind = 'at once' | 'for a moment' | 'broken';
const words: Record<Kind, string> = {
  'at once': '',
  'for a moment': 'Suro writes this for a moment.',
  broken: 'Suro breaks this reply.',
};

export const type = (kind: Kind = 'at once') =>
  step(
    `type('${kind}')`,
    (order) => order.isFree,
    (order) => order.type(words[kind]),
  );

/** Sends a new text, or with 'as it is' what is in the box. An empty box gets a new text too. */
export const send = (
  end: End | 'held' = 'delivered',
  text: Kind | 'as it is' = 'at once',
  clicks = 1,
  isQuick = false,
) =>
  step(
    `send('${end}', '${text}', ${clicks}, ${isQuick})`,
    (order) => order.isFree,
    async (order) => {
      if (text !== 'as it is' || order.typed === '') {
        await order.type(text === 'as it is' ? '' : words[text]);
      }
      await order.send(end, clicks > 1);
    },
    isQuick,
  );

/**
 * The end of a message can bring up to two requests for the view: from the screen that sent it, also
 * when it is closed, and from the open one. The poll is the one after `skip` others.
 */
export const endMessage = (end: End = 'delivered', poll: Poll = 'on time', skip = 0, place = 0) =>
  step(
    `endMessage('${end}', '${poll}', ${skip}, ${place})`,
    (order) => order.messages.length > 0,
    (order) => {
      order.planPoll(poll, skip);
      return order.endHeld(place, end);
    },
  );

export const endPoll = (place = 0) =>
  step(
    `endPoll(${place})`,
    (order) => order.polls.length > 0,
    (order) => order.endPoll(place),
  );

export const leave = () =>
  step(
    'leave()',
    (order) => order.isInSession,
    (order) => order.leave(),
  );

/**
 * Opens the session, and leaves it first if it is open. A return asks for the view up to three
 * times. The poll is the one after `skip` others.
 */
export const comeBack = (poll: Poll = 'on time', skip = 0) =>
  step(
    `comeBack('${poll}', ${skip})`,
    () => true,
    (order) => order.comeBack(poll, skip),
  );

const ends = constantFrom<End>('delivered', 'refused', 'lost', 'unanswered', 'cut');
const polls = constantFrom<Poll>('on time', 'late', 'lost');
const place = nat({ max: 2 });
const skips = nat({ max: 2 });

const kinds = constantFrom<Kind>('at once', 'at once', 'for a moment', 'broken');
const texts = oneof(kinds, constant('as it is' as const));
const clicks = constantFrom(1, 2);

/**
 * How often each step comes. A fault mostly needs a message that is still on its way, and a newer
 * one that Suro answers before it. Without these weights, few random orders reach that.
 */
const weighted: Array<[number, Arbitrary<Step>]> = [
  [2, kinds.map(type)],
  [8, tuple(texts, clicks, boolean()).map((given) => send('delivered', ...given))],
  [2, tuple(ends, texts, clicks, boolean()).map((given) => send(...given))],
  [5, tuple(texts, clicks).map((given) => send('held', ...given))],
  [3, tuple(polls, nat({ max: 1 }), place).map((given) => endMessage('refused', ...given))],
  [4, tuple(ends, polls, nat({ max: 1 }), place).map((given) => endMessage(...given))],
  [3, place.map(endPoll)],
  [1, constant(leave())],
  [7, tuple(polls, skips).map((given) => comeBack(...given))],
];

/**
 * Random steps, of which the learner can take about a third. Each order needs a new session, so a
 * long one looks for more in the same time. Without `noBias`, fast-check prefers short orders and small values, which rarely
 * reach a fault. With the replay path of a failure, they are the steps of that failure.
 */
export function randomSteps(replayPath?: string) {
  const all = weighted.flatMap(([times, step]) => Array<Arbitrary<Step>>(times).fill(step));
  return noBias(commands(all, { maxCommands: 60, size: 'max', replayPath }));
}

/** Runs these steps on a new session, and checks the rules: see order.ts. */
export async function runOrder(page: Page, serverUrl: string, given: Iterable<Step>) {
  const order = await Order.start(page, serverUrl);
  try {
    await asyncModelRun(() => ({ model: order, real: null }), given);
    await order.finish();
  } finally {
    await order.endCuts();
  }
}
