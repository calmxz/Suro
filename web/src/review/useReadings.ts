import { useRef, useState } from 'react';
import type { GivenAnswer, Material } from '../api.ts';

type Reading = Material['readings'][number];

/** What the alert adds when a problem dropped the clicks that waited. */
export const restNotTaken = 'Suro did not take what you clicked after that.';
/** What the alert says when a typed answer stops a click once. */
const notSaved =
  'You typed an answer that is not saved. Save it, or click again to go on without it.';

/**
 * Runs what the learner clicked, one step after another. After a false, the rest is dropped. A
 * click during a request waits for its turn: a button that turns off would lose the focus of the
 * keyboard at each click.
 */
export function useSteps() {
  // The running step first.
  const steps = useRef<Array<() => Promise<boolean>>>([]);
  // The last answer on each reading, by its ID, until every step has ended. The screen shows it only
  // after its reply, and the next click on the same reading already replaces it.
  const [given] = useState(() => new Map<number, GivenAnswer>());

  async function inTurn(step: () => Promise<boolean>) {
    steps.current.push(step);
    if (steps.current.length > 1) {
      return;
    }
    while (steps.current[0] !== undefined) {
      if (await steps.current[0]()) {
        steps.current.shift();
      } else {
        steps.current = [];
      }
    }
    given.clear();
  }

  return { steps, inTurn, given };
}

/** Whether the learner typed something here that Suro does not have. */
export function isUnsaved({ typed }: Reading, text: string | undefined): boolean {
  return text !== undefined && text.trim() !== '' && text.trim() !== typed;
}

/** What the learner typed for each reading and did not save, by its ID. */
export function useTypedReadings(first: Record<number, string> | undefined) {
  const [texts, setTexts] = useState(first ?? {});
  const latest = useRef(texts);
  // What the learner did in each question. An answer from before it does not close the box, also
  // when the list closed and opened again since.
  const acts = useRef<Record<number, number>>({});
  // The typed texts that the screen named already, so that the next click goes on.
  const named = useRef('');

  /** Notes that the learner did something in this question. */
  function note(id: number) {
    acts.current[id] = (acts.current[id] ?? 0) + 1;
  }

  /** What is in the box now. Undefined once Suro saved the text. */
  function type(id: number, words: string | undefined) {
    if (words !== undefined) {
      note(id);
    }
    const { [id]: _, ...others } = latest.current;
    latest.current = words === undefined ? others : { ...others, [id]: words };
    setTexts(latest.current);
  }

  /** Stops a click when a typed answer is not saved. It says so once for the same texts. */
  function stops(readings: Array<Reading>, tell: (problem: string) => void): boolean {
    const left = readings.flatMap((reading) => {
      const text = latest.current[reading.id];
      return isUnsaved(reading, text) ? [[reading.id, text]] : [];
    });
    const now = JSON.stringify(left);
    if (left.length === 0 || now === named.current) {
      return false;
    }
    named.current = now;
    tell(notSaved);
    return true;
  }

  return { texts, now: () => latest.current, acts, note, type, stops };
}

export type TypedReadings = ReturnType<typeof useTypedReadings>;
