import { useRef, useState, useSyncExternalStore } from 'react';
import type { GivenAnswer, Material } from '../api.ts';

type Reading = Material['readings'][number];

/** What the other screens say when an answer failed after the learner left the readings. */
export function lostWords(sessionName: string): string {
  // Not why it failed: those words can ask for a click that the other screens do not have.
  return `Suro may not have all your answers on the readings of “${sessionName}”. Check them again.`;
}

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

type Texts = Record<number, string>;

// What the learner typed for each reading of a material and did not save, by their IDs. The review
// and the dialog of the session share it, and so does a screen that the learner left: a copy in
// each of them would bring a replaced text back. A reload of the page loses it.
const kept = new Map<number, Texts>();
const noTexts: Texts = {};
const listeners = new Set<() => void>();

function listen(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** What the learner typed for the readings of this material, and what they did with it. */
export function useTypedReadings(materialId: number) {
  const now = () => kept.get(materialId) ?? noTexts;
  const texts = useSyncExternalStore(listen, now);
  // What the learner did in each question. An answer from before it does not close the box, also
  // when the list closed and opened again since.
  const acts = useRef<Record<number, number>>({});
  // The typed texts that the screen named already, so that the next click goes on.
  const named = useRef('');

  /** Notes that the learner did something in this question. */
  function note(id: number) {
    acts.current[id] = (acts.current[id] ?? 0) + 1;
  }

  function keep(next: Texts) {
    kept.set(materialId, next);
    for (const listener of listeners) {
      listener();
    }
  }

  /** What is in the box now. */
  function type(id: number, words: string) {
    note(id);
    keep({ ...now(), [id]: words });
  }

  /** Suro saved an answer in place of this text. A newer text stays, also one of another screen. */
  function forget(id: number, words: string | undefined) {
    const { [id]: text, ...others } = now();
    if (text !== undefined && text === words) {
      keep(others);
    }
  }

  /** Stops a click when a typed answer is not saved. It says so once for the same texts. */
  function stops(readings: Array<Reading>, tell: (problem: string) => void): boolean {
    const left = readings.flatMap((reading) => {
      const text = now()[reading.id];
      return isUnsaved(reading, text) ? [[reading.id, text]] : [];
    });
    const names = JSON.stringify(left);
    if (left.length === 0 || names === named.current) {
      return false;
    }
    named.current = names;
    tell(notSaved);
    return true;
  }

  return { texts, acts, note, type, forget, stops };
}

export type TypedReadings = ReturnType<typeof useTypedReadings>;
