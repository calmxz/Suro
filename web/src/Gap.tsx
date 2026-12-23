import { TRIES } from './api.ts';
import type { Teaching } from './api.ts';
import { ReadAgainAt } from './Quiz.tsx';

type GapView = NonNullable<Teaching['gap']>;

/**
 * The work on one open idea: what is unclear, the question of the try, or the end of the last
 * try. The text box of the first two is the composer below.
 */
export function GapWork({
  state,
  gap,
  busy,
  onExplain,
  onReadAgain,
  onTryAgain,
  onLater,
}: {
  state: Teaching['state'];
  gap: GapView;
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
  const missing = gap.missing !== null && <p>What was missing: {gap.missing}</p>;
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
  // The question itself is the tutor's last turn.
  return (
    <section className="next offer" aria-labelledby="gap-title">
      <h2 id="gap-title">New question on {gap.concept}</h2>
      <p>
        Try {gap.try_number} of {TRIES}
      </p>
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
