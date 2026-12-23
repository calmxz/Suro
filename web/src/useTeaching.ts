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
import { boxFor } from './box.ts';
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

/** The quiz is over, and the learner chooses what comes next or is on a break. */
export function isAfterQuiz(view: TeachingView | null): boolean {
  return view?.state === 'results' || view?.state === 'on_break';
}

/**
 * What the screen of the teaching knows and asks: the view, the reply that streams, the box, and
 * the alert. It sends each act of the learner, and waits for work that Suro still does.
 */
export function useTeaching(materialId: number, start: boolean) {
  const [teaching, setTeaching] = useState<TeachingView | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);
  const [text, setText] = useState('');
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
  // as the answer of a quiz question.
  const box = boxFor(teaching);
  const [textBox, setTextBox] = useState(box);
  if (box !== textBox) {
    setTextBox(box);
    setText('');
  }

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
    const findLost = async () => {
      const lost = await findLostReply(turnCount, said);
      if (lost?.status === 'saved') {
        setText((now) => (said === null ? now : ''));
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
        } else if (event?.type === 'replied') {
          show(event.teaching);
          setText((now) => (said === null ? now : ''));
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
      const result = await request();
      if (result.ok) {
        show(result.value);
      } else {
        setAlert(result.message);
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
        }
      }
    } finally {
      setBusy(false);
    }
  }

  return { teaching, pending, busy, alert, setAlert, text, setText, reply, act };
}
