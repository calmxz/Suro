import { noAnswer } from './api.ts';
import type { Answer, Teaching } from './api.ts';

/** A request of the learner. It goes on when they leave the screen that sent it. */
export type Sent = {
  /** The same request again keeps its ID, so that Suro saves it and pays for it only once. */
  id: string;
  /** The learner's text, or null for a start with no text. */
  said: string | null;
  /**
   * Tells two requests with the same text, or with none, apart that the same screen can send: a side
   * question and an answer, "Try again" on each concept, a new check of each concept, the start of
   * the next objective, and the questions of the final assessment. Empty for every other request.
   */
  target: string;
  /** An earlier try had the same ID. That one, or this one, can still be on its way. */
  isRepeat: boolean;
  /** Waits for the answer, and gives the problem, or null if Suro took the request. */
  ended: Promise<string | null>;
  /** Suro refused it. An earlier try of it can still be saved. */
  isRefused: boolean;
  /** A screen has said how it ended. */
  told: boolean;
};

/** What the screen knows of a request before it sends it. */
export type Request = Pick<Sent, 'id' | 'said' | 'target' | 'isRepeat'>;

/**
 * The request with this text and target. If the end of an earlier one like it is not known, it is
 * the same one again, and has its ID.
 */
export function requestFor(said: string | null, unended: Array<Request>, target = ''): Request {
  const earlier = unended.find((request) => request.said === said && request.target === target);
  return { id: earlier?.id ?? crypto.randomUUID(), said, target, isRepeat: earlier !== undefined };
}

/** The target of a side question at this question of a try. An answer to it has none. */
export function asideOn(questionId: number): string {
  return `aside ${questionId}`;
}

/** The requests whose end is not known, with this one, which the screen sends now. */
export function withRequest(unended: Array<Request>, about: Request): Array<Request> {
  return [...unended.filter((request) => request.id !== about.id), about];
}

/** Notes a request that runs, so that the next screen of the session can tell how it ended. */
export function sentOf<T>(
  request: Promise<Answer<T>>,
  about: Request,
  problemOf: (value: T) => string | null = () => null,
): Sent {
  const sent: Sent = {
    ...about,
    isRefused: false,
    told: false,
    ended: request.then(
      (answer) => {
        // Not a new object: the screen that holds this one can be closed.
        sent.isRefused = !answer.ok;
        return answer.ok ? problemOf(answer.value) : answer.message;
      },
      () => noAnswer,
    ),
  };
  return sent;
}

/**
 * The text in the box of a session, the last request until Suro has saved it, and each request
 * whose end no screen knows. One of those can still reach Suro after a later one.
 */
export type Draft = {
  box: string;
  text: string;
  sent: Sent | null;
  unended: Array<Request>;
  /** What the learner typed at the review for each question on a reading, by its ID. */
  readings?: Record<number, string> | undefined;
};

/**
 * The draft that a reload of the page lost, as far as the server still has it: the message that
 * Suro answers now, or else the one whose reply failed. The connection of the request went with
 * the page, so only the server can tell how it ended.
 */
export function draftOf(view: Teaching): Draft | null {
  const [id, said] = view.writing
    ? [view.writing_message_id, view.writing_message]
    : [view.failed_message_id, view.failed_message];
  if (id === null || said === null) {
    return null;
  }
  // The answer to a try gets no reply, so a text at its open question is a side question.
  const questionId = view.gap?.question_id ?? null;
  const target = questionId === null ? '' : asideOn(questionId);
  const about: Request = { id, said, target, isRepeat: false };
  return {
    box: boxFor(view),
    text: said,
    sent: { ...about, ended: Promise.resolve(noAnswer), isRefused: false, told: false },
    unended: [about],
  };
}

/**
 * The draft of the last visit, if it is for the box of this view and holds something. An empty one
 * says nothing about a message that another tab sent. One with a request does, also with no text:
 * the learner can have deleted the text of a failed message.
 */
export function keptOf(draft: Draft | undefined, view: Teaching): Draft | null {
  if (draft?.box !== boxFor(view)) {
    return null;
  }
  const isEmpty = draft.text === '' && draft.sent === null && draft.unended.length === 0;
  return isEmpty ? null : draft;
}

/** The draft of each session, by the ID of its material. A reload of the page loses them: see draftOf. */
export type Drafts = Map<number, Draft>;

/**
 * What the text box is for: the open question of a quiz or of the final assessment, the question of
 * a try or what is unclear, or a message. When it changes, the box empties.
 */
export function boxFor(view: Teaching | null): string {
  if (view?.quiz?.question) {
    return `quiz ${view.quiz.question.id}`;
  }
  if (view?.assessment?.question) {
    return `assessment ${view.assessment.question.id}`;
  }
  if (view?.gap) {
    return `${view.state} ${view.gap.concept_id} ${view.gap.try_number} ${view.gap.answered}`;
  }
  return 'message';
}
