import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  askEvery,
  changeObjectives,
  getMaterial,
  getTeaching,
  knowObjective,
  orderObjectives,
  preferQuestionTypes,
  removeObjective,
} from './api.ts';
import type { Answer, Material, PracticeType } from './api.ts';
import './review.css';

type Objective = Material['objectives'][number];
type Change = NonNullable<Material['change']>;

const noAnswer = 'Suro did not answer. Try again.';
// Asking stops after this many failed requests in a row.
const askFailures = 3;
const emptyRequest = 'Write what Suro should change first.';

const typeWords: Record<PracticeType, string> = {
  explain: 'Explain',
  apply: 'Apply',
  work_a_problem: 'Work a problem',
  compare: 'Compare',
  choose_and_give_reason: 'Choose and give the reason',
  multiple_choice: 'Multiple choice',
  identification: 'Identification',
};
// oxlint-disable-next-line typescript/no-unsafe-type-assertion -- The record has exactly these keys.
const practiceTypes = Object.keys(typeWords) as Array<PracticeType>;

const stay = 'The objectives stay as they are.';

/** What Suro tells the learner about the last request to change the objectives. */
function changeWords(change: Change): string {
  switch (change.state) {
    case 'running':
      return 'Suro is changing the objectives. This can take a few minutes.';
    case 'changed':
      return 'Suro changed the objectives.';
    case 'declined':
      return `Suro did not make this change. ${change.reason ?? 'It changes the objectives only from your material.'}`;
    case 'refused':
      return `Suro cannot make this change. ${stay} Ask for it in other words.`;
    case 'cut_off':
      return `This change is too large for Suro. ${stay} Ask for a smaller change.`;
    case 'too_long':
      return `Suro cannot change these objectives: the material is too long for that. ${stay} You can still change their order or remove one.`;
    case 'broken':
      return `Suro could not make this change. ${stay} Try again.`;
  }
}

/** "“A”", or "“A” and “B”". */
function quoted(titles: Array<string>): string {
  return new Intl.ListFormat('en').format(titles.map((title) => `“${title}”`));
}

function Notices({ objective }: { objective: Objective }) {
  const { builds_on_later: later, builds_on_removed: removed } = objective;
  return (
    <div aria-live="polite">
      {later.length > 0 && (
        <p className="notice">
          This objective builds on {quoted(later)}, which {later.length === 1 ? 'comes' : 'come'}{' '}
          later in your order. You can keep this order.
        </p>
      )}
      {removed.length > 0 && (
        <p className="notice">This objective builds on {quoted(removed)}, which you removed.</p>
      )}
    </div>
  );
}

/**
 * The objectives before the teaching starts. "Start learning" accepts them as they are. The
 * learner can also change the order, remove an objective, ask Suro for a change, prefer some
 * types of practice question, or go straight to the quiz of an objective.
 */
export function Review({
  first,
  onStart,
  onStarted,
}: {
  first: Material;
  onStart: () => void;
  /** The teaching or a quiz has started already. */
  onStarted: () => void;
}) {
  const [material, setMaterial] = useState(first);
  const [alert, setAlert] = useState<string | null>(null);
  const [text, setText] = useState('');
  // A ref, so that a click during a request does nothing. A button that turns off would lose
  // the focus of the keyboard at each click.
  const sending = useRef(false);
  const running = material.change?.state === 'running';
  const kept = material.objectives.filter((objective) => !objective.removed);
  const removed = material.objectives.filter((objective) => objective.removed);

  useEffect(() => {
    if (!running) {
      return undefined;
    }
    let failures = 0;
    const timer = setInterval(() => {
      void getMaterial(material.id)
        .catch(() => null)
        .then((answer) => {
          if (answer?.ok !== true) {
            failures += 1;
            if (failures === askFailures) {
              clearInterval(timer);
              setAlert('Suro did not answer. Reload the page later.');
            }
            return;
          }
          failures = 0;
          if (answer.value.change?.state !== 'running') {
            setMaterial(answer.value);
            if (answer.value.change?.state === 'changed') {
              setText('');
            }
          }
        });
    }, askEvery);
    return () => clearInterval(timer);
  }, [running, material.id]);

  /** Sends one request, and shows its reply or the problem. */
  async function act<T>(request: () => Promise<Answer<T>>, done: (value: T) => void) {
    if (sending.current || running) {
      return;
    }
    sending.current = true;
    setAlert(null);
    try {
      const answer = await request().catch(() => null);
      if (answer?.ok === true) {
        done(answer.value);
        return;
      }
      setAlert(answer === null ? noAnswer : answer.message);
      // The screen can be behind the server, such as after a change in another tab.
      const teaching = await getTeaching(material.id).catch(() => null);
      if (teaching?.ok === true && teaching.value.state !== 'not_started') {
        onStarted();
        return;
      }
      const now = await getMaterial(material.id).catch(() => null);
      if (now?.ok === true) {
        setMaterial(now.value);
      }
    } finally {
      sending.current = false;
    }
  }

  /** Changes the place of an objective with the kept one before it, or after it. */
  function move(objective: Objective, other: Objective | undefined) {
    if (other === undefined) {
      return;
    }
    const ids = material.objectives.map(({ id }) => {
      if (id === objective.id) {
        return other.id;
      }
      return id === other.id ? objective.id : id;
    });
    void act(() => orderObjectives(material.id, ids), setMaterial);
  }

  function prefer(type: PracticeType, preferred: boolean) {
    const types = practiceTypes.filter((other) =>
      other === type ? preferred : material.question_types.includes(other),
    );
    void act(() => preferQuestionTypes(material.id, types), setMaterial);
  }

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (text.trim() === '') {
      setAlert(emptyRequest);
      return;
    }
    void act(() => changeObjectives(material.id, text), setMaterial);
  }

  return (
    <section className="review" aria-labelledby="session-name">
      <h2 id="session-name">{material.session_name}</h2>
      <p>
        Suro teaches these objectives in this order. Start learning if they suit you, or change them
        first. You cannot change them after you start.
      </p>
      <ol className="kept">
        {kept.map((objective, place) => (
          <li key={objective.id}>
            <h3 id={`objective-${objective.id}`}>{objective.title}</h3>
            <ol>
              {objective.concepts.map((concept, position) => (
                <li key={position}>{concept.name}</li>
              ))}
            </ol>
            <Notices objective={objective} />
            <div className="actions" role="group" aria-labelledby={`objective-${objective.id}`}>
              <button
                type="button"
                disabled={running || place === 0}
                onClick={() => move(objective, kept[place - 1])}
              >
                Move up
              </button>
              <button
                type="button"
                disabled={running || place === kept.length - 1}
                onClick={() => move(objective, kept[place + 1])}
              >
                Move down
              </button>
              <button
                type="button"
                disabled={running}
                onClick={() =>
                  void act(() => removeObjective(material.id, objective.id, true), setMaterial)
                }
              >
                Remove
              </button>
              {objective.can_quiz && (
                <button
                  type="button"
                  disabled={running}
                  onClick={() =>
                    void act(() => knowObjective(material.id, objective.id), onStarted)
                  }
                >
                  I know this. Go to its quiz
                </button>
              )}
            </div>
          </li>
        ))}
      </ol>
      {removed.length > 0 && (
        <div className="removed" role="group" aria-labelledby="removed-title">
          <p id="removed-title">You removed these. Suro does not teach or check them.</p>
          <ul>
            {removed.map((objective) => (
              <li key={objective.id}>
                <span id={`objective-${objective.id}`}>{objective.title}</span>
                <button
                  type="button"
                  disabled={running}
                  aria-describedby={`objective-${objective.id}`}
                  onClick={() =>
                    void act(() => removeObjective(material.id, objective.id, false), setMaterial)
                  }
                >
                  Put back
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <form className="ask" onSubmit={ask}>
        <label htmlFor="change">Ask Suro for a change</label>
        <p id="change-hint">
          For example: join the first two objectives. Suro changes the objectives only from your
          material.
        </p>
        <textarea
          id="change"
          rows={3}
          aria-describedby="change-hint"
          value={text}
          readOnly={running}
          onChange={(event) => setText(event.target.value)}
        />
        <button type="submit" disabled={running}>
          Ask for this change
        </button>
        <div aria-live="polite">
          {material.change !== null && <p className="change">{changeWords(material.change)}</p>}
        </div>
      </form>
      <fieldset disabled={running}>
        <legend>Practice questions that you prefer</legend>
        <p>If you choose none, Suro chooses. The questions of a quiz stay the same.</p>
        {practiceTypes.map((type) => (
          <label key={type}>
            <input
              type="checkbox"
              checked={material.question_types.includes(type)}
              onChange={(event) => prefer(type, event.target.checked)}
            />{' '}
            {typeWords[type]}
          </label>
        ))}
      </fieldset>
      <div className="start">
        {alert !== null && <p role="alert">{alert}</p>}
        <button type="button" disabled={running} onClick={onStart}>
          Start learning
        </button>
      </div>
    </section>
  );
}
