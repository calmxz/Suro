import { useEffect, useRef, useState } from 'react';
import {
  askFirst,
  checkAgain,
  explainGap,
  getTeaching,
  noAnswer,
  sendMessage,
  startAssessment,
  startTeaching,
  tryAgain,
  unreachable,
} from '../api.ts';
import type { Answer, ReplyEnd, Teaching as TeachingView } from '../api.ts';
import { askServer, wakeFailures } from '../asking.ts';
import { asideOn, boxFor, draftOf, keptOf, requestFor, sentOf, withRequest } from '../box.ts';
import type { Drafts, Request, Sent } from '../box.ts';
import { isAfterQuiz } from './progress.ts';

const stillWriting = 'Suro is still writing its reply. Reload the page later to see it.';
const stillReading =
  'Suro is still reading your answers. Reload the page later to see the results.';
const stillWritingQuestion =
  'Suro is still writing another question. Reload the page later to see it.';
// While Suro writes a reply that the screen did not get, or reads the answers of a quiz, the
// screen asks the server again and again. It stops asking after askFor milliseconds.
const askFor = 10 * 60 * 1000;
/** The learner's message that a reply answers, and the ID of its request, if Suro knows them. */
type Answered = { id: string | null; said: string | null };
/** A reply that streams: the message that it answers, and the tutor's text so far. */
type Pending = Answered & { text: string };

/** Suro saved the request with this ID. */
function isSaved(view: TeachingView, id: string): boolean {
  return view.message_ids.includes(id);
}

/** Why the reply to the request with this ID failed. Null if the last failure is another one's. */
function failureOf(view: TeachingView, id: string): string | null {
  return view.failed_message_id === id ? view.failure : null;
}

/** Suro reads answers or writes the next question, and the learner waits for what comes. */
function isReading(view: TeachingView | null): boolean {
  if (view?.state === 'assessment') {
    const { reading = false, writing_lost_at: lostAt = null, question } = view.assessment ?? {};
    return (reading || lostAt !== null) && question === null;
  }
  return (isAfterQuiz(view) || view?.state === 'gap_question') && view?.quiz?.reading === true;
}

/** The answers that the learner can have read again. */
function unreadOf(view: TeachingView | null): number {
  return (view?.quiz?.unread ?? 0) + (view?.assessment?.unread ?? 0);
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
  // The requests whose end is not known, also those before the last one.
  const [unended, setUnended] = useState<Array<Request>>([]);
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
  // Every question has an answer, and Suro still reads at least one. Or Suro reads the answer of
  // a try. Or Suro reads an answer again after the quiz. In the final assessment, no question is
  // open then either.
  const reading = isReading(teaching);
  const readAgainAt = teaching?.assessment?.read_again_at ?? teaching?.quiz?.read_again_at;
  const writingLostAt = teaching?.assessment?.writing_lost_at;

  // Whatever brought the view: a text for one thing must not be sent as another, such as a message
  // as the answer of a quiz question. The end of a request says nothing about the new box either.
  const box = boxFor(teaching);
  const [textBox, setTextBox] = useState(box);
  if (box !== textBox) {
    setTextBox(box);
    setText('');
    setSent(null);
    setUnended([]);
  }

  // Whatever brought the view: a text that Suro saved leaves the box. The learner can have written
  // another one after it, or sent the same words as something else: a side question is no answer.
  // So the text in the box is that of the last request with these words.
  const saved = unended.filter(({ id }) => teaching !== null && isSaved(teaching, id));
  if (saved.length > 0) {
    const last = unended.findLast(({ said }) => said === text);
    setUnended(unended.filter((request) => !saved.includes(request)));
    setSent((now) => (saved.some(({ id }) => id === now?.id) ? null : now));
    if (last !== undefined && saved.includes(last)) {
      setText('');
    }
  }

  // Before the first view, the draft is still the one from the last visit.
  const loaded = teaching !== null;
  useEffect(() => {
    if (loaded) {
      // What the learner typed on a reading stays: after a failed start, the review opens again.
      const readings = drafts.get(materialId)?.readings;
      drafts.set(materialId, { box: textBox, text, sent, unended, readings });
    }
  }, [drafts, materialId, loaded, textBox, text, sent, unended]);

  useEffect(() => {
    closed.current = false;
    return () => {
      closed.current = true;
    };
  }, []);

  useEffect(() => {
    let current = true;
    const before = acts.current;
    // The server can sleep when the learner opens the session or starts after a long review.
    askServer(
      () => getTeaching(materialId),
      () => current,
      { failures: wakeFailures },
    ).then(
      (answer) => {
        if (answer === undefined) {
          return;
        }
        if (!answer.ok) {
          setAlert(answer.message);
          return;
        }
        setTeaching(answer.value);
        const kept = keptOf(drafts.get(materialId), answer.value);
        const draft = kept ?? draftOf(answer.value);
        const asked = draft?.sent ?? null;
        const isKnown = asked === null || asked.told || isSaved(answer.value, asked.id);
        const left = isKnown ? null : asked;
        const failure = left === null ? null : failureOf(answer.value, left.id);
        if (draft !== null) {
          setTextBox(draft.box);
          setText(draft.text);
          setSent(draft.sent);
          setUnended(draft.unended);
        }
        if (left !== null && kept !== null) {
          // The screen does not wait for this request, because its connection can be dead.
          void left.ended.then((problem) =>
            tellEnd(left, problem, answer.value.writing, () => current && acts.current === before),
          );
        }
        if (answer.value.writing && left !== null) {
          void writing(left, () => findLost(left.id, left));
        } else if (answer.value.writing) {
          // The screen loaded while Suro writes a reply, and this visit has no open request of it.
          const { writing_message_id: id, writing_message: said } = answer.value;
          void writing({ id, said }, async () => {
            const end = await waitForReply();
            if (end !== undefined) {
              // Nothing else on the screen says what failed.
              setAlert(end.failure);
            }
          });
        } else if (left !== null && failure !== null) {
          tell(failure, left.id);
        } else if (start && answer.value.state === 'not_started' && !started.current) {
          started.current = true;
          void reply(null);
        }
      },
      () => setAlert(unreachable),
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
      (now) => !isReading(now),
      () => mine === readWaits.current,
    ).then((end) => {
      if (end === 'unreachable') {
        setAlert(unreachable);
      } else if (end === 'timeout') {
        setAlert((writingLostAt ?? null) === null ? stillReading : stillWritingQuestion);
      }
    });
    // A time changes when Suro starts to read one more answer, also while it reads another one, or
    // starts to write one more question.
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- The wait runs once each time Suro starts to read.
  }, [reading, readAgainAt, writingLostAt]);

  /**
   * Says why the last request did not succeed. When the reply to its only try failed, it has
   * ended: the same text again is a new request, and this failure says nothing about it. After a
   * repeat, the failure can be that of one try while another one is on its way. The ID then stays,
   * so that Suro does not pay for both.
   */
  function tell(problem: string | null, failedId: string | null) {
    setAlert(problem);
    setSent((now) => now && { ...now, told: true });
    setUnended((now) => now.filter(({ id, isRepeat }) => id !== failedId || isRepeat));
  }

  /** Notes a request before its answer, so that the next screen of the session can tell its end. */
  function note<T>(
    about: Request,
    request: Promise<Answer<T>>,
    problemOf?: (value: T) => string | null,
  ): Promise<Answer<T>> {
    acts.current += 1;
    setSent(sentOf(request, about, problemOf));
    setUnended((now) => withRequest(now, about));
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
    const now = await askServer(() => getTeaching(materialId), isNeeded, { failures: 1 }).catch(
      () => null,
    );
    if (now === undefined) {
      return;
    }
    if (left.isRefused) {
      tell(problem, null);
    }
    if (now?.ok !== true) {
      if (!left.isRefused && !isWaiting) {
        setAlert(now?.message ?? unreachable);
      }
      return;
    }
    show(now.value);
    if (now.value.writing) {
      if (!left.isRefused && !isWaiting) {
        setAlert(null);
        await writing(left, () => findLost(left.id, left));
      }
      return;
    }
    // The wait of the screen notices the end only at its next poll.
    setPending(null);
    if (isSaved(now.value, left.id)) {
      // The alert can be about the reply before it.
      setAlert(null);
    } else if (!left.isRefused) {
      const failure = failureOf(now.value, left.id);
      tell(failure ?? problem, failure === null ? null : left.id);
    }
  }

  /**
   * Waits for the end of a reply that the screen did not get, and shows it or the problem. Left is
   * the request of an earlier screen, which Suro can still refuse.
   */
  async function findLost(id: string, left?: Sent) {
    const end = await waitForReply();
    if (end !== undefined && !isSaved(end, id)) {
      const refusal = left?.isRefused === true ? await left.ended : null;
      const failure = failureOf(end, id);
      tell(refusal ?? failure ?? noAnswer, failure === null ? null : id);
    }
  }

  function appendText(piece: string, isNew: boolean) {
    setPending((now) => now && { ...now, text: isNew ? `${piece}\n\n` : now.text + piece });
  }

  /**
   * Streams the tutor's reply to the learner's message, or the first reply on an objective when
   * there is none. On an open idea, it streams the new explanation.
   */
  function reply(said: string | null, conceptId?: number): Promise<void> {
    return stream(said, '', (id) => {
      if (conceptId !== undefined) {
        return explainGap(materialId, id, conceptId, said, appendText);
      }
      return said === null
        ? startTeaching(materialId, id, appendText)
        : sendMessage(materialId, id, said, appendText);
    });
  }

  /** Streams the reply to a side question, while this question of a try stays open. */
  function ask(said: string, questionId: number): Promise<void> {
    return stream(said, asideOn(questionId), (id) =>
      askFirst(materialId, id, questionId, said, appendText),
    );
  }

  /** Suro writes the questions of the final assessment that come next. */
  function replyAssessment(): Promise<void> {
    return stream(null, 'assessment', (id) => startAssessment(materialId, id, appendText));
  }

  /** Streams what Suro does again on a concept after a refusal: see tryAgain in api.ts. */
  function replyAgain(conceptId: number): Promise<void> {
    return stream(null, `again ${conceptId}`, (id) =>
      tryAgain(materialId, id, conceptId, appendText),
    );
  }

  /** Suro writes the questions of a new check of the concept. */
  function replyCheck(conceptId: number): Promise<void> {
    return stream(null, `check ${conceptId}`, (id) =>
      checkAgain(materialId, id, conceptId, appendText),
    );
  }

  /**
   * Sends a request whose reply streams. The reply ends with the whole view, so the screen never
   * works out what the reply moved. For the target, see box.ts.
   */
  async function stream(
    said: string | null,
    target: string,
    request: (id: string) => Promise<Answer<ReplyEnd | null>>,
  ) {
    const about = requestFor(said, unended, target);
    const { id } = about;
    setAlert(null);
    await writing(about, async () => {
      try {
        const answer = await note(about, request(id), (end) =>
          end?.type === 'failed' ? end.detail : null,
        );
        const event = answer.ok ? answer.value : null;
        if (!answer.ok) {
          tell(answer.message, null);
          await refresh();
        } else if (event?.type === 'replied') {
          show(event.teaching);
        } else if (event?.type === 'failed') {
          // Suro saved neither the message nor the reply, and the message stays in the box. A
          // refusal can still have made a concept unavailable, and ended the work on it.
          tell(event.detail, id);
          await refresh();
        } else {
          await findLost(id);
        }
      } catch {
        await findLost(id);
      }
    });
  }

  /** Shows the pending reply, and keeps the screen busy, while the work runs. */
  async function writing({ id, said }: Answered, work: () => Promise<void>) {
    setBusy(true);
    setPending({ id, said, text: '' });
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
   * waits until Suro is done, and then shows what Suro saved. It gives that view, or nothing when
   * the alert says why there is none, or when the screen closed.
   */
  async function waitForReply(): Promise<TeachingView | undefined> {
    setPending((now) => now && { ...now, text: '' });
    const end = await waitFor((now) => !now.writing);
    if (end === 'unreachable' || end === 'timeout') {
      setAlert(end === 'timeout' ? stillWriting : unreachable);
      return undefined;
    }
    return end;
  }

  /**
   * Shows what Suro saved until it is done, as the server tells. It gives the last view, or tells
   * that the server could not be reached, or that the wait timed out. It tells nothing when the
   * screen closed, when the wait is not needed any more, or when the alert shows a refusal, such as
   * after the end of the sign-in.
   */
  async function waitFor(
    done: (now: TeachingView) => boolean,
    isNeeded = () => true,
  ): Promise<TeachingView | 'unreachable' | 'timeout' | undefined> {
    const end = Date.now() + askFor;
    // The last view that the screen got from this wait. Only a changed view draws the screen again.
    let shown = '';
    const answer = await askServer(
      () => getTeaching(materialId),
      () => !closed.current && isNeeded(),
      {
        isLast: (next) => {
          if (!next.ok || done(next.value)) {
            return true;
          }
          const view = JSON.stringify(next.value);
          if (view !== shown) {
            shown = view;
            setTeaching(next.value);
          }
          return Date.now() >= end;
        },
        acts: () => acts.current,
      },
    ).catch(() => 'unreachable' as const);
    if (answer === undefined || answer === 'unreachable') {
      return answer;
    }
    if (!answer.ok) {
      setAlert(answer.message);
      return undefined;
    }
    if (!done(answer.value)) {
      return 'timeout';
    }
    show(answer.value);
    return answer.value;
  }

  /**
   * Sends a request whose reply is the whole view, and shows the view, or the problem. Said is the
   * learner's text, if the request sends one, and then the request has an ID.
   */
  async function act(
    request: (id: string) => Promise<Answer<TeachingView>>,
    said: string | null = null,
  ) {
    const about = requestFor(said, unended);
    const { id } = about;
    setBusy(true);
    setAlert(null);
    try {
      const result = await (said === null ? request(id) : note(about, request(id)));
      if (result.ok) {
        show(result.value);
      } else {
        if (said === null) {
          // An older message can still be on its way, and no screen has said how it ended.
          setAlert(result.message);
        } else {
          tell(result.message, null);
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
      } else if (end !== undefined && said !== null) {
        if (!isSaved(end, id)) {
          tell(noAnswer, null);
        }
      } else if (end !== undefined) {
        // A request with no text that reached Suro moves the state, adds a turn, or leaves fewer
        // unread answers.
        const isDone =
          end.state !== state ||
          (!opening && (end.turns.length !== turns.length || unreadOf(end) < unreadOf(teaching)));
        if (!isDone) {
          setAlert((opening ? end.failure : null) ?? noAnswer);
        }
      }
    } finally {
      setBusy(false);
    }
  }

  // Suro saves the message shortly before the reply counts as ended, and the turns then show it.
  const answeredId = pending?.id ?? null;
  const isInTurns = teaching !== null && answeredId !== null && isSaved(teaching, answeredId);
  const unsavedMessage = isInTurns ? null : (pending?.said ?? null);

  return {
    teaching,
    pending,
    unsavedMessage,
    busy,
    alert,
    setAlert,
    text,
    setText,
    reply,
    ask,
    replyAgain,
    replyAssessment,
    replyCheck,
    act,
  };
}
