import { useState } from 'react';
import { answerReading, readingPicture, skipReadings } from '../api.ts';
import type { Answer, Material } from '../api.ts';

type Reading = Material['readings'][number];

const shownAtOnce = 5;

function answerWords({ answer, typed }: Reading): string {
  if (answer === 'typed') {
    return `You typed ${typed}.`;
  }
  return answer === 'confirmed' ? 'You confirmed this.' : 'You skipped this.';
}

/** The readings of a scan or a photo that the learner can correct before the teaching starts. */
export function Readings({
  material,
  disabled,
  act,
}: {
  material: Material;
  disabled: boolean;
  /** Sends a request after the ones before it, and then shows its reply or the problem. */
  act: (request: () => Promise<Answer<Material>>, done: () => void) => void;
}) {
  const { readings } = material;
  const open = readings.filter((reading) => reading.answer === null);
  // "Skip all" leaves no open question and a skipped one, also after a reload.
  const [closed, setClosed] = useState(
    open.length === 0 && readings.some((reading) => reading.answer === 'skipped'),
  );
  const [first, setFirst] = useState(0);
  // What the learner typed for each reading. It stays after a refusal and on the other pages.
  const [texts, setTexts] = useState<Record<number, string>>({});
  // The answered questions that the learner opened again.
  const [changing, setChanging] = useState<Array<number>>([]);
  if (closed || readings.length === 0) {
    return null;
  }
  const unsure = readings.filter(({ answer }) => answer === null || answer === 'skipped').length;
  const shown = readings.slice(first, first + shownAtOnce);

  function give(reading: Reading, answer: NonNullable<Reading['answer']>, typed?: string) {
    act(
      () => answerReading(material.id, reading.id, answer, typed),
      () => setChanging((now) => now.filter((id) => id !== reading.id)),
    );
  }

  return (
    <section className="readings" aria-labelledby="readings-title">
      <h3 id="readings-title">
        {unsure === 0
          ? 'You checked each reading that Suro was not sure of'
          : `Suro is not sure of ${unsure} ${unsure === 1 ? 'reading' : 'readings'}`}
      </h3>
      <p>
        Suro reads a scan or a photo in two ways, and the two did not agree here. Compare each
        reading with your page. You can start learning without an answer, but you cannot answer or
        change these questions after you start.
      </p>
      {shown.map((reading) => {
        const text = texts[reading.id] ?? reading.typed ?? '';
        const isOpen = reading.answer === null || changing.includes(reading.id);
        const label = `reading-${reading.id}`;
        const url = readingPicture(material.id, reading.id);
        return (
          <div key={reading.id} className="reading" role="group" aria-labelledby={label}>
            <h4 id={label}>
              Page {reading.page}: “{reading.read}”
            </h4>
            <p>
              Suro read “{reading.read}” on this page, but its check of the text did not find it.
            </p>
            <a href={url} target="_blank" rel="noreferrer">
              <img src={url} alt={`Where “${reading.read}” can be on page ${reading.page}`} />
            </a>
            <div aria-live="polite">
              {!isOpen && <p className="answer">{answerWords(reading)}</p>}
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
                <button type="button" disabled={disabled} onClick={() => give(reading, 'skipped')}>
                  Skip
                </button>
                <label>
                  Or type what it says{' '}
                  <input
                    maxLength={200}
                    value={text}
                    readOnly={disabled}
                    onChange={(event) => {
                      const { value } = event.target;
                      setTexts((now) => ({ ...now, [reading.id]: value }));
                    }}
                  />
                </label>
                <button type="submit" disabled={disabled}>
                  Save
                </button>
              </form>
            ) : (
              <button
                type="button"
                disabled={disabled}
                onClick={() => setChanging((now) => [...now, reading.id])}
              >
                Change
              </button>
            )}
          </div>
        );
      })}
      <div className="actions">
        {readings.length > shownAtOnce && (
          <>
            <button
              type="button"
              disabled={first === 0}
              onClick={() => setFirst(first - shownAtOnce)}
            >
              Previous
            </button>
            <span aria-live="polite">
              {first + 1} to {first + shown.length} of {readings.length}
            </span>
            <button
              type="button"
              disabled={first + shownAtOnce >= readings.length}
              onClick={() => setFirst(first + shownAtOnce)}
            >
              Next
            </button>
          </>
        )}
        {open.length > 0 && (
          <button
            type="button"
            disabled={disabled}
            onClick={() =>
              act(
                () => skipReadings(material.id),
                () => setClosed(true),
              )
            }
          >
            Skip all
          </button>
        )}
      </div>
    </section>
  );
}
