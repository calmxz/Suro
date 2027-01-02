import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  changeObjectives,
  getMaterial,
  getTeaching,
  knowObjective,
  noAnswer,
  orderObjectives,
  preferQuestionTypes,
  removeObjective,
  skipReadings,
  unreachable,
} from '../api.ts';
import type { Answer, Material, PracticeType } from '../api.ts';
import { askEvery, askServer } from '../asking.ts';
import { requestFor, sentOf, withRequest } from '../box.ts';
import type { Drafts, Sent } from '../box.ts';
import { isUnsaved, Readings } from './Readings.tsx';
import '../base.css';
import './review.css';

type Objective = Material['objectives'][number];
type Change = NonNullable<Material['change']>;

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
const notSaved =
  'You typed an answer that is not saved. Save it, or click again to go on without it.';
const clickNotTaken =
  'Suro did not take your last click, because it changes the objectives now. Click again after that.';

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

/** Suro took this request. A request of another tab can have come after it. */
function isTaken({ id }: Pick<Sent, 'id'>, { change }: Material): boolean {
  return change?.message_ids.includes(id) === true;
}

/**
 * Suro carried out this request. The state of the change is that of the last request, so it says
 * nothing about this one when a request of another tab came after it.
 */
function isDone({ id }: Sent, { change }: Material): boolean {
  return change?.state === 'changed' && change.message_ids.at(-1) === id;
}

/** "“A”", or "“A” and “B”". */
function quoted(titles: Array<string>): string {
  return new Intl.ListFormat('en').format(titles.map((title) => `“${title}”`));
}

/** The IDs in the order after an objective changes its place with the kept one beside it. */
function moved(material: Material, id: number, step: -1 | 1): Array<number> {
  const kept = material.objectives.filter((objective) => !objective.removed).map((o) => o.id);
  const other = kept.includes(id) ? kept[kept.indexOf(id) + step] : undefined;
  return material.objectives.map((objective) => {
    if (other === undefined) {
      return objective.id;
    }
    if (objective.id === id) {
      return other;
    }
    return objective.id === other ? id : objective.id;
  });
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
  drafts,
  onStart,
  onStarted,
}: {
  first: Material;
  drafts: Drafts;
  onStart: () => void;
  /** The teaching or a quiz has started already. */
  onStarted: () => void;
}) {
  const [material, setMaterial] = useState(first);
  const [alert, setAlert] = useState<string | null>(null);
  const [draft] = useState(() => drafts.get(first.id));
  const [text, setText] = useState(draft?.box === 'change' ? draft.text : '');
  // The last request for a change, or a first start that the learner left.
  const [sent, setSent] = useState(
    draft?.box === 'change' || draft?.sent?.said === null ? draft.sent : null,
  );
  // Each request for a change that the screen sent. Suro can have taken it since.
  const [unended, setUnended] = useState(draft?.box === 'change' ? draft.unended : []);
  // What the learner typed on a reading and did not save.
  const [readingTexts, setReadingTexts] = useState(draft?.readings ?? {});
  const typed = useRef(readingTexts);
  // The typed texts that the screen named already, so that the next click goes on.
  const named = useRef('');
  const title = useRef<HTMLHeadingElement>(null);
  const [opening, setOpening] = useState(false);
  // The newest objectives, for a click that waited for the request before it.
  const latest = useRef(first);
  // What the learner clicked, the running step first. A click during a request waits for its turn:
  // a button that turns off would lose the focus of the keyboard at each click.
  const steps = useRef<Array<() => Promise<boolean>>>([]);
  // The learner's clicks. A view from before one of them is out of date.
  const clicks = useRef(0);
  const running = material.change?.state === 'running';
  const kept = material.objectives.filter((objective) => !objective.removed);
  const removed = material.objectives.filter((objective) => objective.removed);

  // Whatever brought the view: a request that Suro carried out leaves the box. The learner can have
  // written another one after it.
  if (sent !== null && isDone(sent, material)) {
    setSent(null);
    if (text === sent.said) {
      setText('');
    }
  }

  useEffect(() => {
    drafts.set(first.id, { box: 'change', text, sent, unended, readings: readingTexts });
  }, [drafts, first.id, text, sent, unended, readingTexts]);

  useEffect(() => {
    if (sent === null || sent.told) {
      return undefined;
    }
    // The learner left before a screen could say how this ended. The screen does not wait for it,
    // because its connection can be dead.
    let current = true;
    const before = clicks.current;
    const isNeeded = () => current && clicks.current === before;
    void sent.ended.then(async (problem) => {
      const now = await askServer(() => getMaterial(first.id), isNeeded, { failures: 1 }).catch(
        () => null,
      );
      if (now === undefined) {
        return;
      }
      if (sent.said === null && problem === null) {
        onStarted();
        return;
      }
      if (now?.ok === true) {
        show(now.value);
      } else if (problem === null || problem === noAnswer) {
        setAlert(now?.message ?? unreachable);
        return;
      }
      setSent({ ...sent, told: true });
      // Suro can have taken a request whose answer was lost.
      if (problem !== noAnswer || (now?.ok === true && !isTaken(sent, now.value))) {
        setAlert(problem);
      }
    });
    return () => {
      current = false;
    };
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- It runs once, for what the learner left.
  }, []);

  useEffect(
    () => () => {
      steps.current = [];
    },
    [],
  );

  useEffect(() => {
    if (!running) {
      return undefined;
    }
    let current = true;
    askServer(
      () => getMaterial(material.id),
      () => current,
      {
        wait: askEvery,
        isLast: (answer) => !answer.ok || answer.value.change?.state !== 'running',
      },
    ).then(
      (answer) => {
        if (answer?.ok === true) {
          show(answer.value);
          // An earlier wait can have given up. Any other alert is about something else, and stays.
          setAlert((now) => (now === unreachable ? null : now));
        } else if (answer !== undefined) {
          setAlert(answer.message);
        }
      },
      () => setAlert(unreachable),
    );
    return () => {
      current = false;
    };
    // Each view starts the wait again: an old one can come in the instant of the last answer.
  }, [running, material]);

  /** Shows the objectives, and says whether they can change: not while Suro changes them. */
  function show(now: Material): boolean {
    latest.current = now;
    setMaterial(now);
    return now.change?.state !== 'running';
  }

  /** Runs what the learner clicked, one step after another. After a false, the rest is dropped. */
  async function inTurn(step: () => Promise<boolean>) {
    clicks.current += 1;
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
  }

  /** Sends one request in its turn, and shows its reply or the problem. */
  function act<T>(
    request: (now: Material) => Promise<Answer<T>>,
    done: (value: T) => boolean,
    failed = () => {},
  ): Promise<void> {
    return inTurn(async () => {
      setAlert(null);
      const answer = await request(latest.current).catch(() => null);
      if (answer?.ok === true) {
        return done(answer.value);
      }
      // The screen can be behind the server, such as after a change in another tab.
      const teaching = await getTeaching(material.id).catch(() => null);
      if (teaching?.ok === true && teaching.value.state !== 'not_started') {
        onStarted();
        return false;
      }
      const now = await getMaterial(material.id).catch(() => null);
      if (now?.ok === true) {
        show(now.value);
      }
      // Last: a click after the learner reads this must not be dropped with the steps before it.
      setAlert(answer === null ? noAnswer : answer.message);
      failed();
      return false;
    });
  }

  function type(id: number, words: string | undefined) {
    const { [id]: _, ...others } = typed.current;
    typed.current = words === undefined ? others : { ...others, [id]: words };
    setReadingTexts(typed.current);
  }

  /** Runs the step, unless a typed answer is not saved. It says so once for the same texts. */
  function unlessUnsaved(step: () => void) {
    void inTurn(() => {
      const left = latest.current.readings
        .filter((reading) => isUnsaved(reading, typed.current[reading.id]))
        .map(({ id }) => [id, typed.current[id]]);
      const texts = JSON.stringify(left);
      if (left.length === 0 || texts === named.current) {
        return Promise.resolve(true);
      }
      named.current = texts;
      setAlert(notSaved);
      return Promise.resolve(false);
    });
    step();
  }

  function setTold() {
    setSent((now) => now && { ...now, told: true });
  }

  function move(objective: Objective, step: -1 | 1) {
    void act((now) => orderObjectives(now.id, moved(now, objective.id, step)), show);
  }

  function know(objective: Objective) {
    void act(
      (now) => {
        setOpening(true);
        return knowObjective(now.id, objective.id).finally(() => setOpening(false));
      },
      () => {
        onStarted();
        return false;
      },
    );
  }

  function start() {
    void inTurn(() => {
      onStart();
      return Promise.resolve(false);
    });
  }

  function prefer(type: PracticeType) {
    void act((now) => {
      const types = practiceTypes.filter(
        (other) => now.question_types.includes(other) !== (other === type),
      );
      return preferQuestionTypes(now.id, types);
    }, show);
  }

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (text.trim() === '') {
      setAlert(emptyRequest);
      return;
    }
    // A request that has ended, such as a declined one, is a new one when it comes again. The click
    // decides that, and not its turn: the click before it can have shown the end of the request.
    const about = requestFor(
      text,
      unended.filter((request) => !isTaken(request, latest.current)),
    );
    void act(
      () => {
        const request = changeObjectives(material.id, about.id, text);
        setSent(sentOf(request, about));
        setUnended((now) => withRequest(now, about));
        return request;
      },
      (now) => {
        setTold();
        const isOpen = show(now);
        if (!isOpen && steps.current.length > 1) {
          setAlert(clickNotTaken);
        }
        return isOpen;
      },
      setTold,
    );
  }

  return (
    <section className="review" aria-labelledby="session-name">
      <h2 ref={title} id="session-name" tabIndex={-1}>
        {material.session_name}
      </h2>
      <Readings
        material={material}
        disabled={running}
        act={(request, done) =>
          void act(request, (now) => {
            done?.();
            return show(now);
          })
        }
        texts={readingTexts}
        onSkipAll={() => unlessUnsaved(() => void act((now) => skipReadings(now.id), show))}
        onType={type}
        after={title}
      />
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
                onClick={() => move(objective, -1)}
              >
                Move up
              </button>
              <button
                type="button"
                disabled={running || place === kept.length - 1}
                onClick={() => move(objective, 1)}
              >
                Move down
              </button>
              <button
                type="button"
                disabled={running}
                onClick={() =>
                  void act(() => removeObjective(material.id, objective.id, true), show)
                }
              >
                Remove
              </button>
              {objective.can_quiz && (
                <button
                  type="button"
                  disabled={running}
                  onClick={() => unlessUnsaved(() => know(objective))}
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
                    void act(() => removeObjective(material.id, objective.id, false), show)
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
              onChange={() => prefer(type)}
            />{' '}
            {typeWords[type]}
          </label>
        ))}
      </fieldset>
      <div className="start">
        {alert !== null && <p role="alert">{alert}</p>}
        <div aria-live="polite">{opening && <p>Suro is opening the quiz.</p>}</div>
        <button type="button" disabled={running} onClick={() => unlessUnsaved(start)}>
          Start learning
        </button>
      </div>
    </section>
  );
}
