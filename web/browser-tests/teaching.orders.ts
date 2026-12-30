import { assert, property } from 'fast-check';
import type { RunDetails } from 'fast-check';
import { randomSteps, runOrder } from './steps.ts';
import type { Step } from './steps.ts';
import { endRequests, endSteps, serverUrlOf, test } from './worker.ts';

// Random orders of clicks and answers: npm run test:orders. Each test looks for ORDERS_SECONDS
// seconds, and the tests run at the same time. A failure prints the shortest order that still
// fails, and the command that repeats it.

const seconds = Number(process.env['ORDERS_SECONDS']) || 60;
// The most time to cut a failing order down.
const shrinkSeconds = 60;
// What a failure printed: the seed, the path, and the path of the steps.
const again = process.env['ORDERS_AGAIN']?.split(' ');

/** The shortest order that fails, why, and how to repeat it. */
function messageOf({
  counterexample,
  counterexamplePath,
  errorInstance,
  seed,
}: RunDetails<[Iterable<Step>]>) {
  const order = String(counterexample?.[0]);
  const stepPath = /replayPath="([^"]*)"/.exec(order)?.[1] ?? '';
  return [
    `This order fails:\n${order}`,
    String(errorInstance),
    'To repeat it, run this in web/:',
    `ORDERS_AGAIN='${seed} ${counterexamplePath} ${stepPath}' npm run test:orders`,
  ].join('\n\n');
}

for (const part of again === undefined ? [1, 2, 3, 4] : [1]) {
  test(`random orders of clicks and answers keep the rules, part ${part}`, async ({ context }, {
    parallelIndex,
  }) => {
    // The last order of the search and the last one of the cutting down can each start just before
    // its time ends, and then hang: see requestFor in order.ts. A timeout would print no order.
    test.setTimeout((seconds + shrinkSeconds + 120) * 1000);
    const serverUrl = serverUrlOf(parallelIndex);
    const start = Date.now();
    let failedAt: number | null = null;
    let orders = 0;
    const isOver = () =>
      failedAt === null
        ? Date.now() > start + seconds * 1000
        : Date.now() > failedAt + shrinkSeconds * 1000;
    const keepsTheRules = property(randomSteps(again?.[2]), async (given) => {
      // After its time, each order passes at once.
      if (isOver()) {
        return;
      }
      orders += 1;
      const page = await context.newPage();
      try {
        await runOrder(page, serverUrl, given);
      } catch (error) {
        failedAt ??= Date.now();
        throw error;
      } finally {
        await endRequests(context);
        await page.close();
        await context.setOffline(false);
        await endSteps(serverUrl);
      }
    });
    await assert(keepsTheRules, {
      numRuns: seconds * 10,
      ...(again && { seed: Number(again[0]), path: again[1], endOnFailure: true }),
      noDefaultPlugins: true,
      plugins: [
        () => ({
          onAllRunsComplete: (found) => {
            const time = Math.round((Date.now() - start) / 1000);
            process.stdout.write(
              `Part ${part}: ${orders} orders in ${time} s, seed ${found.seed}\n`,
            );
            if (found.failed) {
              throw new Error(messageOf(found));
            }
          },
        }),
      ],
    });
  });
}
