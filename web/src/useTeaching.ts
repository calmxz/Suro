import { useEffect, useRef, useState } from 'react';
import {
  askEvery,
  askFailures,
  explainGap,
  getTeaching,
  noAnswer,
  sendMessage,
  startTeaching,
  unreachable,
} from './api.ts';
import type { Answer, ReplyEnd, Teaching as TeachingView } from './api.ts';
import { boxFor, sentOf } from './box.ts';
import type { Drafts, Sent } from './box.ts';
import { isBetween } from './Next.tsx';

const stillWriting = 'Suro is still writing its reply. Reload the page later to see it.';
const stillReading =
  'Suro is still reading your answers. Reload the page later to see the results.';
// While Suro writes a reply that the screen did not get, or reads the answers of a quiz, the
// screen asks the server every askEvery milliseconds. It stops asking after askFor milliseconds.
const askFor = 10 * 60 * 1000;
/** A reply that streams: the learner's message that it answers, and the tutor's text so far. */
type Pending = { said: string | null; text: string };
/** What Suro saved after a reply that the screen did not get the end of. */
type LostReply =
  | { status: 'saved' }
  // Suro saved nothing. The words are those of the failed reply, when the server gave them.
  | { status: 'none'; failure: string | null }
  | { status: 'writing' | 'unreachable' };

/**
 * After a lost request: the learner's text is one of the new turns. More turns alone say nothing,
 * because another tab can add them.
 */
function holds(view: TeachingView, turnCount: number, said: string): boolean {
  return view.turns.slice(turnCount).some((turn) => turn.role === 'learner' && turn.text === said);
}

/** Suro saved what the learner sent, or the reply to a start with no text. */
function isSaved(view: TeachingView, { said, after }: Sent): boolean {
  return said === null ? view.turns.length > after : holds(view, after, said);
}

/** The quiz is over, and the learner chooses what comes next or is on a break. */
export function isAfterQuiz(view: TeachingView | null): boolean {
  return view?.state === 'results' || view?.state === 'on_break';
}

/**
 * What the screen of the teaching knows and asks: the view, the reply that streams, the box, and
 * the alert. It sends each act of the learner, and waits for work that Suro still does.
 */
export function useTeaching(materialId: number, start: boolean, drafts: Drafts) {
  const [teaching, setTeaching] = useState<TeachingView | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [sent, setSent] = useState<Sent | null>(null);
  // The start runs once, also when React runs an effect twice in development.
  const started = useRef(false);
  const closed = useRef(false);
  // The views that an act of the learner or the end of a wait brought. A poll from before one of
  // them is out of date.
  const acts = useRef(0);
  // The waits for Suro to read answers. A newer one takes the place of the one before it.
  const readWaits = useRef(0);
  const turns = teaching?.turns ?? [];
  const state = teaching?.state;
  const quiz = teaching?.quiz ?? null;
  // Every question has an answer, and Suro still reads at least one. Or Suro reads the answer of
  // a try. Or Suro reads an answer again after the quiz.
  const reading = (isAfterQuiz(teaching) || state === 'gap_question') && quiz?.reading === true;

  // Whatever brought the view: a text for one thing must not be sent as another, such as a message
  // as the answer of a quiz question. The end of a request says nothing about the new box either.
  const box = boxFor(teaching);
  const [textBox, setTextBox] = useState(box);
  if (box !== textBox) {
    setTextBox(box);
    setText('');
    setSent(null);
  }

  // Whatever brought the view: a text that Suro saved leaves the box. The learner can have written
  // another one after it.
  if (teaching !== null && sent !== null && isSaved(teaching, sent)) {
    setSent(null);
    if (text === sent.said) {
      setText('');
    }
  }

  // Before the first view, the draft is still the one from the last visit.
  const loaded = teaching !== null;
  useEffect(() => {
    if (loaded) {
      drafts.set(materialId, { box: textBox, text, sent });
    }
  }, [drafts, materialId, loaded, textBox, text, sent]);

  useEffect(() => {
    closed.current = false;
    return () => {
      closed.current = true;
    };
  }, []);

  useEffect(() => {
    let current = true;
    const before = acts.current;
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
        const draft = drafts.get(materialId);
        const mine = draft?.box === boxFor(answer.value) ? draft : null;
        const asked = mine?.sent ?? null;
        const left = asked !== null && !asked.told && !isSaved(answer.value, asked) ? asked : null;
        if (mine !== null) {
          setTextBox(mine.box);
          setText(mine.text);
          setSent(mine.sent);
        }
        if (left !== null) {
          // The screen does not wait for this request, because its connection can be dead.
          void left.ended.then((problem) =>
            tellEnd(left, problem, answer.value.writing, () => current && acts.current === before),
          );
        }
        if (answer.value.writing && left !== null) {
          void writing(left.said, () => findLost(left.said, left.after, left));
        } else if (answer.value.writing) {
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
        } else if (left?.isReply === true && answer.value.failure !== null) {
          setAlert(answer.value.failure);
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
    readWaits.current += 1;
    const mine = readWaits.current;
    void waitFor(
      (now) => now.quiz?.reading !== true,
      () => mine === readWaits.current,
    ).then((end) => {
      if (end === 'unreachable') {
        setAlert(unreachable);
      } else if (end === 'timeout') {
        setAlert(stillReading);
      }
    });
    // The time changes when Suro starts to read one more answer, also while it reads another one.
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- The wait runs once each time Suro starts to read.
  }, [reading, quiz?.read_again_at]);

  function setTold() {
    setSent((now) => now && { ...now, told: true });
  }

  /** Notes a request before its answer, so that the next screen of the session can tell its end. */
  function note<T>(
    said: string | null,
    after: number,
    request: Promise<Answer<T>>,
    isReply: boolean,
    problemOf: (value: T) => string | null,
  ): Promise<Answer<T>> {
    acts.current += 1;
    const next = sentOf(request, { said, after, isReply, before: null }, problemOf);
    // The first try of the same text can still be saved, so its place counts.
    setSent((now) => (now?.said === said ? Object.assign(next, { after: now.after }) : next));
    return request;
  }

  /**
   * A request from before the learner left the session has ended. It says why it failed, unless
   * the learner did something since. The server knows more than a lost answer.
   */
  async function tellEnd(
    left: Sent,
    problem: string | null,
    isWaiting: boolean,
    isNeeded: () => boolean,
  ) {
    const now = isNeeded() ? await getTeaching(materialId).catch(() => null) : null;
    if (!isNeeded()) {
      return;
    }
    if (left.isRefused) {
      setAlert(problem);
      setTold();
    }
    if (now?.ok !== true) {
      if (!left.isRefused && !isWaiting) {
        setAlert(unreachable);
      }
      return;
    }
    show(now.value);
    if (now.value.writing) {
      if (!left.isRefused && !isWaiting) {
        setAlert(null);
        await writing(left.said, () => findLost(left.said, left.after, left));
      }
      return;
    }
    // The wait of the screen notices the end only at its next poll.
    setPending(null);
    if (left.isRefused) {
      return;
    }
    if (isSaved(now.value, left)) {
      // The alert can be about the reply before it.
      setAlert(null);
    } else {
      setAlert(problem === noAnswer && left.isReply ? (now.value.failure ?? problem) : problem);
      setTold();
    }
  }

  /**
   * Waits for the end of a reply that the screen did not get, and shows it or the problem. Left is
   * the request of an earlier screen, which Suro can still refuse.
   */
  async function findLost(said: string | null, turnCount: number, left?: Sent) {
    const lost = await findLostReply(turnCount, said);
    if (lost?.status === 'none') {
      const refusal = left?.isRefused === true ? await left.ended : null;
      setAlert(refusal ?? lost.failure ?? noAnswer);
      setTold();
    } else if (lost?.status === 'writing') {
      setAlert(stillWriting);
    } else if (lost?.status === 'unreachable') {
      setAlert(unreachable);
    }
  }

  function appendText(piece: string) {
    setPending((now) => now && { ...now, text: now.text + piece });
  }

  /**
   * Streams the tutor's reply to the learner's message, or the first reply on an objective when
   * there is none. On an open idea, it streams the new explanation. The reply ends with the whole
   * view, so the screen never works out what the reply moved.
   */
  async function reply(said: string | null, turnCount: number, onIdea = false) {
    setAlert(null);
    await writing(said, async () => {
      try {
        let request: Promise<Answer<ReplyEnd | null>>;
        if (onIdea) {
          request = explainGap(materialId, said, appendText);
        } else if (said === null) {
          request = startTeaching(materialId, appendText);
        } else {
          request = sendMessage(materialId, said, appendText);
        }
        const answer = await note(said, turnCount, request, true, (end) =>
          end?.type === 'failed' ? end.detail : null,
        );
        const event = answer.ok ? answer.value : null;
        if (!answer.ok) {
          setAlert(answer.message);
          setTold();
          await refresh();
        } else if (event?.type === 'replied') {
          show(event.teaching);
        } else if (event?.type === 'failed') {
          // Suro saved neither the message nor the reply. The message stays in the box.
          setAlert(event.detail);
          setTold();
        } else {
          await findLost(said, turnCount);
        }
      } catch {
        await findLost(said, turnCount);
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

  /** Shows a view that makes each poll from before it out of date. */
  function show(view: TeachingView) {
    acts.current += 1;
    setTeaching(view);
  }

  /** Shows what Suro saved. A refused request can mean that the screen is behind the server. */
  async function refresh(): Promise<TeachingView | null> {
    const now = await getTeaching(materialId).catch(() => null);
    if (now?.ok !== true) {
      return null;
    }
    show(now.value);
    return now.value;
  }

  /**
   * The screen did not get the end of a reply. Suro finishes a reply on its own, so the screen
   * waits until Suro is done, and then shows what Suro saved. It tells whether Suro saved a reply,
   * saved none, still writes after the wait, or could not be reached. It tells nothing when the
   * screen closed.
   */
  async function findLostReply(
    turnCount: number,
    said: string | null = null,
  ): Promise<LostReply | undefined> {
    setPending((now) => now && { ...now, text: '' });
    const end = await waitFor((now) => !now.writing);
    if (end === undefined) {
      return undefined;
    }
    if (end === 'unreachable') {
      return { status: 'unreachable' };
    }
    if (end === 'timeout') {
      return { status: 'writing' };
    }
    const isSaved = said === null ? end.turns.length > turnCount : holds(end, turnCount, said);
    return isSaved ? { status: 'saved' } : { status: 'none', failure: end.failure };
  }

  /**
   * Shows what Suro saved until it is done, as the server tells. It gives the last view, or tells
   * that the server could not be reached, or that the wait timed out. It tells nothing when the
   * screen closed, or when the wait is not needed any more.
   */
  async function waitFor(
    done: (now: TeachingView) => boolean,
    isNeeded = () => true,
  ): Promise<TeachingView | 'unreachable' | 'timeout' | undefined> {
    const end = Date.now() + askFor;
    let failures = 0;
    // The last view that the screen got from this wait. Only a changed view draws the screen again.
    let shown = '';
    for (;;) {
      const before = acts.current;
      const answer = await getTeaching(materialId).catch(() => null);
      if (closed.current || !isNeeded()) {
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
          show(now);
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

  /**
   * Sends a request whose reply is the whole view, and shows the view, or the problem. Said is the
   * learner's text, if the request sends one.
   */
  async function act(request: () => Promise<Answer<TeachingView>>, said: string | null = null) {
    setBusy(true);
    setAlert(null);
    try {
      const result = await (said === null
        ? request()
        : note(said, turns.length, request(), false, () => null));
      if (result.ok) {
        show(result.value);
      } else {
        setAlert(result.message);
        if (said !== null) {
          setTold();
        }
        await refresh();
      }
    } catch {
      // The request can have reached Suro, and only its reply was lost. Suro can still open the
      // quiz of an objective that the learner knows.
      let opening = false;
      const end = await waitFor((view) => {
        opening ||= view.writing;
        return !view.writing;
      });
      if (end === 'timeout') {
        setAlert(stillWriting);
      } else if (end === 'unreachable') {
        setAlert(noAnswer);
      } else if (end !== undefined) {
        // A request with no text that reached Suro moves the state, adds a turn, or leaves fewer
        // unread answers.
        const isDone =
          said === null
            ? end.state !== state ||
              (!opening &&
                (end.turns.length !== turns.length ||
                  (end.quiz?.unread ?? 0) < (quiz?.unread ?? 0)))
            : holds(end, turns.length, said);
        if (!isDone) {
          // A request with a text opens nothing, so a failure is that of another tab.
          setAlert((said === null && opening ? end.failure : null) ?? noAnswer);
          if (said !== null) {
            setTold();
          }
        }
      }
    } finally {
      setBusy(false);
    }
  }

  return { teaching, pending, busy, alert, setAlert, text, setText, reply, act };
}
