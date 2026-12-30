// The milliseconds between two requests while the app waits for the server's work. An empty value
// or a value that is not a number gives 2 seconds too, because 0 would ask without a pause.
export const askEvery = Number(import.meta.env.VITE_ASK_EVERY_MS) || 2000;
// Asking stops after this many failed requests in a row.
const askFailures = 3;
// The same when a page or a session opens, because the server can sleep and wakes in seconds.
export const wakeFailures = 30;
// A request with no answer after this many milliseconds has failed: its connection can be dead.
const answerWithin = 30 * 1000;

/** Gives the answer, or throws when none comes in time. */
async function inTime<T>(answer: Promise<T>): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => reject(new Error('The server did not answer in time.')), answerWithin);
  });
  try {
    return await Promise.race([answer, late]);
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Asks the server until an answer is the last one, and gives that answer. It is the one home for
 * timers and for the check of a late answer: when the screen does not need the answer any more, it
 * gives undefined, and the screen changes nothing. It throws after too many failures in a row. It
 * can send a request again while the first one still runs, so the request must be safe to repeat.
 */
export async function askServer<T>(
  request: () => Promise<T>,
  /** False once the learner left the screen, or did something that ends the need for an answer. */
  isNeeded: () => boolean,
  {
    isLast = () => true,
    failures = askFailures,
    wait,
    acts = () => 0,
  }: {
    /** Sees each answer, and says whether it ends the wait. Without it, the first one does. */
    isLast?: (answer: T) => boolean;
    /** The failed requests in a row that end the asking. */
    failures?: number;
    /** The milliseconds before the first request. */
    wait?: number;
    /** Changes when an answer on its way gets out of date. The screen then asks again at once. */
    acts?: () => number;
  } = {},
): Promise<T | undefined> {
  let failed = 0;
  let pause = wait;
  for (;;) {
    if (pause !== undefined) {
      const time = pause;
      await new Promise((resolve) => {
        setTimeout(resolve, time);
      });
    }
    if (!isNeeded()) {
      return undefined;
    }
    const before = acts();
    const result = await inTime(request()).then(
      (answer) => ({ answer }),
      (error: unknown) => ({ error }),
    );
    if (!isNeeded()) {
      return undefined;
    }
    if (before !== acts()) {
      pause = undefined;
      continue;
    }
    if ('error' in result) {
      failed += 1;
      if (failed >= failures) {
        throw result.error;
      }
    } else {
      failed = 0;
      if (isLast(result.answer)) {
        return result.answer;
      }
    }
    pause = askEvery;
  }
}
