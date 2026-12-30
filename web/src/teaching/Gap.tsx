import { TRIES } from '../api.ts';
import type { Teaching } from '../api.ts';
import { TutorText } from './Message.tsx';
import { ReadAgainAt } from './ReadAgain.tsx';

type GapView = NonNullable<Teaching['gap']>;

/** After "Try again": the learner can leave the concept that Suro explains, until its quiz starts. */
export function LeaveTryAgain({
  concept,
  busy,
  onLater,
}: {
  concept: string;
  busy: boolean;
  onLater: () => void;
}) {
  return (
    <section className="next offer" aria-labelledby="try-again-title">
      <h2 id="try-again-title">You try {concept} again</h2>
      <p>You can also leave it for now. Suro then keeps its questions for later.</p>
      <button type="button" disabled={busy} onClick={onLater}>
        Come back to this later
      </button>
    </section>
  );
}

/**
 * The work on one open idea: what is unclear, the question of the try, or the end of the last
 * try. The text box of the first two is the composer below.
 */
export function GapWork({
  state,
  gap,
  showQuestion,
  busy,
  onExplain,
  onReadAgain,
  onTryAgain,
  onLater,
}: {
  state: Teaching['state'];
  gap: GapView;
  /** The open question is not the last turn of the conversation. */
  showQuestion: boolean;
  busy: boolean;
  onExplain: () => void;
  onReadAgain: () => void;
  onTryAgain: () => void;
  onLater: () => void;
}) {
  const later = (
    <button type="button" disabled={busy} onClick={onLater}>
      Come back to this later
    </button>
  );
  const missing = gap.missing !== null && (
    <p>
      What was missing{gap.latest_try_right && ' in your earlier answer'}: {gap.missing}
    </p>
  );
  if (state === 'gap_unclear') {
    return (
      <section className="next offer" aria-labelledby="gap-title">
        <h2 id="gap-title">{gap.concept}</h2>
        {missing}
        <p>
          {gap.can_skip
            ? 'What is unclear to you, or how do you want Suro to explain it?'
            : `What is unclear to you about ${gap.concept}?`}
        </p>
        {gap.can_skip && (
          <button type="button" disabled={busy} onClick={onExplain}>
            Skip this
          </button>
        )}
        {later}
      </section>
    );
  }
  if (state === 'gap_last') {
    return (
      <section className="next offer" aria-labelledby="gap-title">
        <h2 id="gap-title">{gap.concept}</h2>
        <p>{gap.concept} stays open for now. That is no fault of yours.</p>
        {missing}
        <button type="button" disabled={busy} onClick={onExplain}>
          Explain it again in full
        </button>
        {later}
      </section>
    );
  }
  // The question itself is the tutor's last turn, until the learner asks a side question.
  return (
    <section className="next offer" aria-labelledby="gap-title">
      <h2 id="gap-title">New question on {gap.concept}</h2>
      <p>
        Try {gap.try_number} of {TRIES}
      </p>
      {showQuestion && !gap.answered && gap.question !== null && (
        <p className="open-question">
          <TutorText text={gap.question} />
        </p>
      )}
      {gap.reading && (
        <>
          <p>Suro is reading your answer.</p>
          <ReadAgainAt at={gap.read_again_at} />
        </>
      )}
      {gap.answered && !gap.reading && (
        <p>
          Suro could not check your answer.{' '}
          {gap.can_read_again && (
            <button type="button" disabled={busy} onClick={onReadAgain}>
              Read again
            </button>
          )}
          {gap.can_try_again && (
            <button type="button" disabled={busy} onClick={onTryAgain}>
              Get a new question
            </button>
          )}
        </p>
      )}
      {later}
    </section>
  );
}
