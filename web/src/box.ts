import { noAnswer } from './api.ts';
import type { Answer, Teaching } from './api.ts';

/** A request of the learner. It goes on when they leave the screen that sent it. */
export type Sent = {
  /** The learner's text, or null for a start with no text. */
  said: string | null;
  /** The number of turns before it. */
  after: number;
  /** Waits for the answer, and gives the problem, or null if Suro took the request. */
  ended: Promise<string | null>;
  /** The tutor replies to it, so a failure of the last reply can be its own. */
  isReply: boolean;
  /** For a change of the objectives: when the last one before it started. */
  before: string | null;
  /** Suro refused it, so nothing that Suro did later is about it. */
  isRefused: boolean;
  /** A screen has said how it ended. */
  told: boolean;
};

/**
 * Notes a request that runs, so that the next screen of the session can tell how it ended. When it
 * tries the same text again after a lost answer, its refusal says nothing about the first try.
 */
export function sentOf<T>(
  request: Promise<Answer<T>>,
  about: Pick<Sent, 'said' | 'after' | 'isReply' | 'before'>,
  problemOf: (value: T) => string | null = () => null,
  isRetry = false,
): Sent {
  const sent: Sent = {
    ...about,
    isRefused: false,
    told: false,
    ended: request.then(
      (answer) => {
        // Not a new object: the screen that holds this one can be closed.
        sent.isRefused = !answer.ok && !isRetry;
        return answer.ok ? problemOf(answer.value) : answer.message;
      },
      () => noAnswer,
    ),
  };
  return sent;
}

/** The text in the box of a session, and the last request, until Suro has saved it. */
export type Draft = { box: string; text: string; sent: Sent | null };

/** The draft of each session, by the ID of its material. A reload of the page loses them. */
export type Drafts = Map<number, Draft>;

/**
 * What the text box is for: the open quiz question, the question of a try or what is unclear, or
 * a message. When it changes, the box empties.
 */
export function boxFor(view: Teaching | null): string {
  if (view?.quiz?.question) {
    return `quiz ${view.quiz.question.id}`;
  }
  if (view?.gap) {
    return `${view.state} ${view.gap.concept_id} ${view.gap.try_number} ${view.gap.answered}`;
  }
  return 'message';
}
