import { memo, useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  answerGap,
  answerQuiz,
  answerQuizOffer,
  askEvery,
  askFailures,
  explainGap,
  getTeaching,
  knowObjective,
  leaveGap,
  noAnswer,
  readQuizAgain,
  sendMessage,
  startQuiz,
  startTeaching,
  takeBreak,
  unreachable,
  workOnGap,
} from './api.ts';
import type { Answer, ReplyEnd, Teaching as TeachingView } from './api.ts';
import { boldParts } from './bold.ts';
import { ConceptPanel } from './ConceptPanel.tsx';
import { GapWork } from './Gap.tsx';
import { isBetween, WhatNext } from './Next.tsx';
import { OpenQuestion, QuizResults, QuizStart } from './Quiz.tsx';
import './base.css';
import './teaching.css';

// The server's limit and messages. The server is the real check: this one only answers fast.
// The limit counts code points, as the server does.
const messageLimit = 5000;
const emptyMessage = 'The message is empty. Write a message first.';
const tooLongMessage = 'This message is longer than 5,000 characters. Write a shorter message.';
const stillWriting = 'Suro is still writing its reply. Reload the page later to see it.';
const stillReading =
  'Suro is still reading your answers. Reload the page later to see the results.';
// While Suro writes a reply that the screen did not get, or reads the answers of a quiz, the
// screen asks the server every askEvery milliseconds. It stops asking after askFor milliseconds.
const askFor = 10 * 60 * 1000;
// From this width on, the panel is a column beside the conversation, and it starts open.
// Below it, the panel starts closed, and it slides over the conversation. 48rem is 768 px.
// The panel opens or closes when the width crosses this line.
const wide = '(min-width: 48rem)';

type Turn = TeachingView['turns'][number];
/** A reply that streams: the learner's message that it answers, and the tutor's text so far. */
type Pending = { said: string | null; text: string };
/**
 * What Suro saved after a reply that the screen did not get the end of, and the words of the
 * last failed reply, when the server gave them.
 */
type LostReply = {
  status: 'saved' | 'none' | 'writing' | 'unreachable';
  failure: string | null;
};
// One empty list, so that the panel keeps the same props while the teaching loads.
const noObjectives: TeachingView['objectives'] = [];

/**
 * What the text box is for: the open quiz question, the question of a try or what is unclear, or
 * a message. When it changes, the box empties.
 */
function boxFor(view: TeachingView | null): string {
  if (view?.quiz?.question) {
    return `quiz ${view.quiz.question.id}`;
  }
  if (view?.gap) {
    return `${view.state} ${view.gap.try_number} ${view.gap.answered}`;
  }
  return 'message';
}

// Memo: each piece of streamed text renders the conversation again, but not the earlier turns.
const Message = memo(function Message({ turn }: { turn: Turn }) {
  return (
    <article className={`turn ${turn.role}`} aria-label={turn.role === 'tutor' ? 'Suro' : 'You'}>
      <p>
        {turn.role === 'tutor'
          ? boldParts(turn.text).map((part, index) =>
              index % 2 === 1 ? <strong key={index}>{part}</strong> : part,
            )
          : turn.text}
      </p>
    </article>
  );
});

/** The conversation with the tutor on each objective in turn, with the concept panel. */
export function Teaching({
  materialId,
  start,
  onReview,
}: {
  materialId: number;
  start: boolean;
  /** Back to the objectives, which stay open to a change until the teaching has started. */
  onReview: () => void;
}) {
  const [teaching, setTeaching] = useState<TeachingView | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [isWide, setWide] = useState(() => window.matchMedia(wide).matches);
  const [panelOpen, setPanelOpen] = useState(isWide);
  // The start runs once, also when React runs an effect twice in development.
  const started = useRef(false);
  const closed = useRef(false);
  // The views that an act of the learner brought. A poll from before one of them is out of date.
  const acts = useRef(0);
  const log = useRef<HTMLDivElement>(null);
  const turns = teaching?.turns ?? [];
  const state = teaching?.state;
  const quiz = teaching?.quiz ?? null;
  const question = quiz?.question ?? null;
  const gap = teaching?.gap ?? null;
  // Every question has an answer, and Suro still reads at least one. Or Suro reads the answer of
  // a try. Or Suro reads an answer again after the quiz.
  const afterQuiz = state === 'results' || state === 'on_break';
  const reading = (afterQuiz || state === 'gap_question') && quiz?.reading === true;

  useEffect(() => {
    const media = window.matchMedia(wide);
    const change = () => {
      setWide(media.matches);
      setPanelOpen(media.matches);
    };
    media.addEventListener('change', change);
    return () => media.removeEventListener('change', change);
  }, []);

  useEffect(() => {
    closed.current = false;
    return () => {
      closed.current = true;
    };
  }, []);

  useEffect(() => {
    let current = true;
    getTeaching(materialId).then(
      (answer) => {
        if (!current) {
          return;
        }
        if (!answer.ok) {
          setAlert(answer.message);
          return;
        }
        setTeaching(answer.value);
        if (answer.value.writing) {
          // The screen loaded while Suro writes a reply.
          const turnCount = answer.value.turns.length;
          void writing(null, async () => {
            const lost = await findLostReply(turnCount);
            if (lost?.status === 'writing') {
              setAlert(stillWriting);
            } else if (lost?.status === 'unreachable') {
              setAlert(unreachable);
            } else if (lost?.status === 'none' && (turnCount === 0 || isBetween(answer.value))) {
              // Nothing else on the screen says what failed, such as the start of an objective.
              setAlert(lost.failure);
            }
          });
        } else if (start && answer.value.state === 'not_started' && !started.current) {
          started.current = true;
          void reply(null, 0);
        }
      },
      () => current && setAlert(noAnswer),
    );
    return () => {
      current = false;
    };
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- The first load runs once for each material.
  }, [materialId, start]);

  useEffect(() => {
    if (!reading) {
      return;
    }
    void waitFor((now) => now.quiz?.reading !== true).then((end) => {
      if (end === 'unreachable') {
        setAlert(unreachable);
      } else if (end === 'timeout') {
        setAlert(stillReading);
      }
    });
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- The wait runs once each time Suro starts to read.
  }, [reading]);

  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [turns.length, pending, state, reading]);

  function appendText(piece: string) {
    setPending((now) => now && { ...now, text: now.text + piece });
  }

  /**
   * Streams the tutor's reply to the learner's message, or the first reply on an objective when
   * there is none. On an open idea, it streams the new explanation. After a first reply, an
   * explanation, or the end of the teaching, the view of the server shows.
   */
  async function reply(said: string | null, turnCount: number, onIdea = false) {
    setAlert(null);
    const findLost = async () => {
      const lost = await findLostReply(turnCount);
      if (lost?.status === 'saved') {
        setText('');
      } else if (lost?.status === 'none') {
        setAlert(lost.failure ?? noAnswer);
      } else if (lost?.status === 'writing') {
        setAlert(stillWriting);
      } else if (lost?.status === 'unreachable') {
        setAlert(unreachable);
      }
    };
    await writing(said, async () => {
      try {
        let answer: Answer<ReplyEnd | null>;
        if (onIdea) {
          answer = await explainGap(materialId, said, appendText);
        } else if (said === null) {
          answer = await startTeaching(materialId, appendText);
        } else {
          answer = await sendMessage(materialId, said, appendText);
        }
        const event = answer.ok ? answer.value : null;
        if (!answer.ok) {
          setAlert(answer.message);
          await refresh();
        } else if (event?.type === 'replied' && (onIdea || said === null)) {
          // The reply moved more than the turns, such as to the question of a try.
          if ((await refresh()) === null) {
            setAlert(unreachable);
          }
          setText('');
        } else if (event?.type === 'replied' && said !== null) {
          acts.current += 1;
          const learner: Turn = { role: 'learner', text: said };
          const tutor: Turn = { role: 'tutor', text: event.message };
          setTeaching(
            (now) => now && { ...now, state: event.state, turns: [...now.turns, learner, tutor] },
          );
          setPending(null);
          setText('');
          // The end of the teaching: only the server knows whether the objective has a quiz.
          if (event.state === 'ended' && (await refresh()) === null) {
            setAlert(unreachable);
          }
        } else if (event?.type === 'failed') {
          // Suro saved neither the message nor the reply. The message stays in the box.
          setAlert(event.detail);
        } else {
          await findLost();
        }
      } catch {
        await findLost();
      }
    });
  }

  /** Shows the pending reply, and keeps the screen busy, while the work runs. */
  async function writing(said: string | null, work: () => Promise<void>) {
    setBusy(true);
    setPending({ said, text: '' });
    try {
      await work();
    } finally {
      setPending(null);
      setBusy(false);
    }
  }

  /** Shows what Suro saved. A refused request can mean that the screen is behind the server. */
  async function refresh(): Promise<TeachingView | null> {
    const now = await getTeaching(materialId).catch(() => null);
    if (now?.ok !== true) {
      return null;
    }
    acts.current += 1;
    setTeaching(now.value);
    return now.value;
  }

  /**
   * The screen did not get the end of a reply. Suro finishes a reply on its own, so the screen
   * waits until Suro is done, and then shows what Suro saved. It tells whether Suro saved a reply,
   * saved none, still writes after the wait, or could not be reached. It tells nothing when the
   * screen closed.
   */
  async function findLostReply(turnCount: number): Promise<LostReply | undefined> {
    setPending((now) => now && { ...now, text: '' });
    const end = await waitFor((now) => !now.writing);
    if (end === undefined) {
      return undefined;
    }
    if (end === 'unreachable') {
      return { status: 'unreachable', failure: null };
    }
    if (end === 'timeout') {
      return { status: 'writing', failure: null };
    }
    const status = end.turns.length > turnCount ? 'saved' : 'none';
    return { status, failure: end.failure };
  }

  /**
   * Shows what Suro saved until it is done, as the server tells. It gives the last view, or tells
   * that the server could not be reached, or that the wait timed out. It tells nothing when the
   * screen closed.
   */
  async function waitFor(
    done: (now: TeachingView) => boolean,
  ): Promise<TeachingView | 'unreachable' | 'timeout' | undefined> {
    const end = Date.now() + askFor;
    let failures = 0;
    // The last view that the screen got from this wait. Only a changed view draws the screen again.
    let shown = '';
    for (;;) {
      const before = acts.current;
      const answer = await getTeaching(materialId).catch(() => null);
      if (closed.current) {
        return undefined;
      }
      if (before !== acts.current) {
        continue;
      }
      // A failed request says nothing about the work.
      if (answer?.ok !== true) {
        failures += 1;
        if (failures >= askFailures) {
          return 'unreachable';
        }
      } else {
        failures = 0;
        const now = answer.value;
        if (done(now)) {
          setTeaching(now);
          return now;
        }
        const view = JSON.stringify(now);
        if (view !== shown) {
          shown = view;
          setTeaching(now);
        }
      }
      if (Date.now() >= end) {
        return 'timeout';
      }
      await new Promise((resolve) => {
        setTimeout(resolve, askEvery);
      });
    }
  }

  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) {
      return;
    }
    if (text.trim() === '') {
      setAlert(emptyMessage);
    } else if (Array.from(text).length > messageLimit) {
      setAlert(tooLongMessage);
    } else if (question !== null) {
      const questionId = question.id;
      void act(() => answerQuiz(materialId, questionId, text));
    } else if (state === 'gap_question') {
      void act(() => answerGap(materialId, text));
    } else if (state === 'gap_unclear') {
      void reply(text, turns.length, true);
    } else {
      void reply(text, turns.length);
    }
  }

  /** Sends a request whose reply is the whole view, and shows the view, or the problem. */
  async function act(request: () => Promise<Answer<TeachingView>>) {
    setBusy(true);
    setAlert(null);
    let now: TeachingView | null = null;
    try {
      const result = await request();
      if (result.ok) {
        now = result.value;
        acts.current += 1;
        setTeaching(now);
      } else {
        setAlert(result.message);
        now = await refresh();
      }
    } catch {
      // The request can have reached Suro, and only its reply was lost.
      now = await refresh();
      if (
        now === null ||
        (now.state === state &&
          now.turns.length === turns.length &&
          now.quiz?.reading === quiz?.reading)
      ) {
        setAlert(noAnswer);
      }
    } finally {
      setBusy(false);
    }
    // A new open question, such as after an answer that Suro has: the box is for that question.
    if (now !== null && boxFor(now) !== boxFor(teaching)) {
      setText('');
    }
  }

  // The panel keeps the same callback while a reply streams: the view does not change then.
  const workOn = useCallback(
    (conceptId: number) => void act(() => workOnGap(materialId, conceptId)),
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- act reads only the view.
    [materialId, teaching],
  );
  // The box is the answer of a quiz question or of a try, what is unclear, or a message.
  const answering = question !== null || state === 'gap_question';
  const askingUnclear = state === 'gap_unclear';

  return (
    <div className="teaching">
      <header className="teaching-top">
        <h1>Suro</h1>
        <button
          type="button"
          aria-expanded={panelOpen}
          aria-controls="concept-panel"
          onClick={() => setPanelOpen((open) => !open)}
        >
          Concepts
        </button>
      </header>
      <div className="teaching-body">
        <main className="conversation" inert={!isWide && panelOpen}>
          <div className="log" role="log" aria-label="Conversation" ref={log}>
            {turns.map((turn, index) => (
              <Message key={index} turn={turn} />
            ))}
            {pending !== null && pending.said !== null && (
              <Message turn={{ role: 'learner', text: pending.said }} />
            )}
            {pending !== null && pending.text !== '' && (
              <Message turn={{ role: 'tutor', text: pending.text }} />
            )}
            {pending !== null && pending.text === '' && <p className="writing">Suro is writing.</p>}
            {afterQuiz && quiz !== null && pending === null && (
              <QuizResults
                quiz={quiz}
                busy={busy}
                onReadAgain={() => void act(() => readQuizAgain(materialId))}
              />
            )}
          </div>
          {isBetween(teaching) && pending === null && (
            <WhatNext
              teaching={teaching}
              busy={busy}
              onWork={workOn}
              onGoOn={() => void reply(null, turns.length)}
              onKnow={(objectiveId) => void act(() => knowObjective(materialId, objectiveId))}
              onBreak={() => void act(() => takeBreak(materialId))}
            />
          )}
          {gap !== null && quiz !== null && state !== undefined && (
            <GapWork
              state={state}
              gap={gap}
              quiz={quiz}
              busy={busy}
              onExplain={() => void reply(null, turns.length, true)}
              onReadAgain={() => void act(() => readQuizAgain(materialId))}
              onLater={() => void act(() => leaveGap(materialId))}
            />
          )}
          {state === 'not_started' && !busy && (
            <p className="next">
              <button type="button" onClick={() => void reply(null, turns.length)}>
                Start learning
              </button>{' '}
              <button type="button" onClick={onReview}>
                Back to the objectives
              </button>
            </p>
          )}
          {state === 'offer_open' && (
            <section className="next offer" aria-labelledby="offer-title">
              <h2 id="offer-title">The quiz</h2>
              <p>You can take the quiz on this objective now, or go on learning first.</p>
              <button
                type="button"
                disabled={busy}
                onClick={() => void act(() => answerQuizOffer(materialId, true))}
              >
                Take the quiz now
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void act(() => answerQuizOffer(materialId, false))}
              >
                Go on learning
              </button>
            </section>
          )}
          {state === 'ended' && !isBetween(teaching) && (
            <QuizStart busy={busy} onStart={() => void act(() => startQuiz(materialId))} />
          )}
          {question !== null && <OpenQuestion question={question} />}
          {alert !== null && (
            <p className="next problem" role="alert">
              {alert}
            </p>
          )}
          {(state === 'teaching' ||
            state === 'offer_open' ||
            state === 'ended' ||
            question !== null ||
            askingUnclear ||
            (state === 'gap_question' && gap?.answered === false)) && (
            <form className="composer" onSubmit={send}>
              <label htmlFor="message" className="visually-hidden">
                {answering
                  ? 'Your answer'
                  : askingUnclear
                    ? 'What is unclear to you'
                    : 'Your message'}
              </label>
              <textarea
                id="message"
                rows={3}
                value={text}
                readOnly={busy}
                onChange={(event) => setText(event.target.value)}
              />
              <button type="submit" disabled={busy}>
                Send
              </button>
            </form>
          )}
        </main>
        <ConceptPanel
          id="concept-panel"
          open={panelOpen}
          objectives={teaching?.objectives ?? noObjectives}
          inWork={gap?.concept_id ?? null}
          busy={busy}
          onWork={workOn}
        />
      </div>
    </div>
  );
}
