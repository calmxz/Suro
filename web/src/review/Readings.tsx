import { useLayoutEffect, useRef, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { answerReading, readingPicture } from '../api.ts';
import type { Answer, GivenAnswer, Material } from '../api.ts';
import { isUnsaved } from './useReadings.ts';
import type { TypedReadings } from './useReadings.ts';

type Reading = Material['readings'][number];

const shownAtOnce = 5;

function answerWords({ answer, typed }: Reading): string {
  if (answer === 'typed') {
    return `You typed ${typed}.`;
  }
  return answer === 'confirmed' ? 'You confirmed this.' : 'You skipped this.';
}

/** Gives the focus a place when this change removed the button or the box that had it. */
function useKeptFocus(
  state: boolean,
  place: RefObject<HTMLElement | null>,
  options?: FocusOptions,
) {
  const before = useRef(state);
  useLayoutEffect(() => {
    // The learner can have gone on to something else, which keeps the focus.
    if (before.current !== state && document.activeElement === document.body) {
      place.current?.focus(options);
    }
    before.current = state;
  });
}

function Question({
  label,
  isOpen,
  children,
}: {
  label: string;
  isOpen: boolean;
  children: ReactNode;
}) {
  const place = useRef<HTMLDivElement>(null);
  // The learner looks at the question already, so the page does not move.
  useKeptFocus(isOpen, place, { preventScroll: true });
  return (
    <div ref={place} tabIndex={-1} className="reading" role="group" aria-labelledby={label}>
      {children}
    </div>
  );
}

/** The readings of a scan or a photo that the learner can correct, at the review or later. */
export function Readings({
  material,
  disabled,
  act,
  given,
  onSkipAll,
  typed,
  after,
  usedFrom,
}: {
  material: Material;
  disabled: boolean;
  /** Sends a request after the ones before it, and then shows its reply or the problem. */
  act: (request: () => Promise<Answer<Material>>, done?: () => void) => void;
  /** The answers that the learner gave and whose requests have not ended, by the reading's ID. */
  given: Map<number, GivenAnswer>;
  /** Skips every open question, unless a typed answer is not saved. */
  onSkipAll: () => void;
  typed: Pick<TypedReadings, 'texts' | 'acts' | 'note' | 'type' | 'forget'>;
  /** What gets the focus when the list closes. */
  after: RefObject<HTMLElement | null>;
  /** During the session: from when Suro uses an answer. The learner then asked for the list. */
  usedFrom?: string;
}) {
  const { texts, acts, note, type, forget } = typed;
  const { readings, readings_closed: closed } = material;
  const hasOpen = readings.some(({ answer }) => answer === null);
  const [first, setFirst] = useState(0);
  // The answered questions that the learner opened again.
  const [changing, setChanging] = useState<Array<number>>([]);
  // The learner opened the list again after "Skip all".
  const [isBack, setIsBack] = useState(usedFrom !== undefined && closed);
  const title = useRef<HTMLHeadingElement>(null);
  const isAway = closed && !isBack;
  useKeptFocus(isAway, isAway ? after : title);
  const skipped = readings.filter(({ answer }) => answer === 'skipped').map(({ id }) => id);
  if (readings.length === 0) {
    return null;
  }
  if (isAway) {
    return (
      <div className="readings-closed">
        <p>
          {skipped.length === 0
            ? 'You checked each reading that Suro was not sure of.'
            : `You skipped ${skipped.length} ${skipped.length === 1 ? 'reading' : 'readings'}. Suro keeps what it read, and some of it may be wrong. Compare it with your page when you study.`}{' '}
          You can still check them
          {usedFrom === undefined ? ', also after you start learning.' : `. ${usedFrom}`}
        </p>
        <button
          type="button"
          onClick={() => {
            setIsBack(true);
            setFirst(0);
            setChanging(skipped);
          }}
        >
          Show them again
        </button>
      </div>
    );
  }
  const unsure = readings.filter(({ answer }) => answer === null).length + skipped.length;
  const shown = readings.slice(first, first + shownAtOnce);

  function turnTo(next: number) {
    setFirst(next);
    title.current?.focus();
  }

  function give(reading: Reading, answer: GivenAnswer['answer'], words: string | null = null) {
    const { id } = reading;
    const before = acts.current[id];
    // At the click, and not when the request goes: the learner can have left and answered since.
    const seen = given.get(id) ?? reading;
    const now = { answer, typed: words };
    given.set(id, now);
    act(
      () => answerReading(material.id, id, now, seen),
      () => {
        // Its reply shows it, so the next click sees the reading on the screen again.
        if (given.get(id) === now) {
          given.delete(id);
        }
        const isLast = acts.current[id] === before;
        setChanging((now) => {
          const others = now.filter((other) => other !== id);
          return isLast ? others : [...others, id];
        });
        if (isLast) {
          forget(id, texts[id]);
        }
      },
    );
  }

  function skipAll() {
    for (const { id, answer } of readings) {
      if (answer === null && !given.has(id)) {
        given.set(id, { answer: 'skipped', typed: null });
      }
    }
    onSkipAll();
  }

  return (
    <section className="readings" aria-labelledby="readings-title">
      <h3 ref={title} id="readings-title" tabIndex={-1}>
        {unsure === 0
          ? 'You checked each reading that Suro was not sure of'
          : `Suro is not sure of ${unsure} ${unsure === 1 ? 'reading' : 'readings'}`}
      </h3>
      <p>
        Suro reads a scan or a photo in two ways, and the two did not agree here. Compare each
        reading with your page.{' '}
        {usedFrom ??
          'You can start learning without an answer, and you can still answer or change these questions later. Suro uses what you answer now from the start.'}
      </p>
      {shown.map((reading) => {
        const text = texts[reading.id] ?? reading.typed ?? '';
        const isOpen =
          reading.answer === null ||
          changing.includes(reading.id) ||
          // The learner left the list with this text, and came back.
          isUnsaved(reading, texts[reading.id]);
        const label = `reading-${reading.id}`;
        const url = readingPicture(material.id, reading.id);
        return (
          <Question key={reading.id} label={label} isOpen={isOpen}>
            <p>
              Page {reading.page}.{' '}
              <strong id={label}>
                Suro read the {reading.kind} “{reading.read}”.
              </strong>{' '}
              It asks because a second check of the page did not find it.
            </p>
            <div className="picture">
              <img src={url} alt={`Where “${reading.read}” can be on page ${reading.page}`} />
            </div>
            <p>
              <a href={`${url}?whole=true`} target="_blank" rel="noreferrer">
                See the whole page
              </a>
            </p>
            <div aria-live="polite">
              {reading.answer !== null && <p className="answer">{answerWords(reading)}</p>}
            </div>
            {isOpen ? (
              <form
                className="actions"
                onSubmit={(event) => {
                  event.preventDefault();
                  give(reading, 'typed', text);
                }}
              >
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => give(reading, 'confirmed')}
                >
                  It says {reading.read}
                </button>
                <label>
                  Or type what it says{' '}
                  <input
                    maxLength={200}
                    value={text}
                    readOnly={disabled}
                    onChange={(event) => {
                      type(reading.id, event.target.value);
                    }}
                  />
                </label>
                <button type="submit" disabled={disabled}>
                  Save
                </button>
                <button type="button" disabled={disabled} onClick={() => give(reading, 'skipped')}>
                  Skip
                </button>
              </form>
            ) : (
              <button
                type="button"
                disabled={disabled}
                onClick={() => {
                  note(reading.id);
                  setChanging((now) => [...now, reading.id]);
                }}
              >
                Change
              </button>
            )}
          </Question>
        );
      })}
      <div className="actions">
        {readings.length > shownAtOnce && (
          <>
            <button
              type="button"
              disabled={first === 0}
              onClick={() => turnTo(first - shownAtOnce)}
            >
              Previous
            </button>
            <span aria-live="polite">
              {first + 1} to {first + shown.length} of {readings.length}
            </span>
            <button
              type="button"
              disabled={first + shownAtOnce >= readings.length}
              onClick={() => turnTo(first + shownAtOnce)}
            >
              Next
            </button>
          </>
        )}
        {hasOpen && (
          <button type="button" disabled={disabled} onClick={skipAll}>
            Skip all
          </button>
        )}
      </div>
    </section>
  );
}
