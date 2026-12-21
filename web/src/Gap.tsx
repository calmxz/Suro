import { TRIES } from './api.ts';
import type { Teaching } from './api.ts';
import { ReadAgainAt } from './Quiz.tsx';

type QuizView = NonNullable<Teaching['quiz']>;
type GapView = NonNullable<Teaching['gap']>;
type Suggestion = NonNullable<QuizView['suggestion']>;

// The learner never reads the words "mastery" or "gap": a concept that is not explained yet is an
// open idea.
const because: Record<Suggestion['because'], string> = {
  close: 'because your answer was already close',
  first: 'because it is the first open idea of this objective',
  no_tries_left: 'because each open idea had its three tries',
  cannot_ask: 'because Suro cannot ask a new question on an open idea now',
};

/**
 * After a quiz with an open idea: Suro's one suggestion with its reason, and the three choices.
 * The results above already name each open idea with its reason.
 */
export function NextChoices({
  quiz,
  busy,
  onWork,
  onChoose,
}: {
  quiz: QuizView;
  busy: boolean;
  onWork: (conceptId: number) => void;
  onChoose: (choice: 'go_on' | 'break') => void;
}) {
  const suggestion = quiz.suggestion;
  if (suggestion === null) {
    return null;
  }
  const target = quiz.results.find((concept) => concept.id === suggestion.concept_id);
  return (
    <section className="next offer" aria-labelledby="choices-title">
      <h2 id="choices-title">What comes next</h2>
      <p>
        {target === undefined
          ? `Suro suggests: go on, ${because[suggestion.because]}.`
          : `Suro suggests: work on ${target.name} now, ${because[suggestion.because]}.`}
      </p>
      {target !== undefined && (
        <button type="button" disabled={busy} onClick={() => onWork(target.id)}>
          Work on {target.name} now
        </button>
      )}
      <button type="button" disabled={busy} onClick={() => onChoose('go_on')}>
        Go on
      </button>
      <button type="button" disabled={busy} onClick={() => onChoose('break')}>
        Take a break
      </button>
    </section>
  );
}

/** The learner went on or takes a break. The next objective and the pause do not exist yet. */
export function AfterChoice({ wentOn }: { wentOn: boolean }) {
  return (
    <section className="next offer" aria-labelledby="after-choice-title">
      <h2 id="after-choice-title">{wentOn ? 'You chose to go on' : 'You are on a break'}</h2>
      <p>
        {wentOn
          ? 'Suro saved your choice. Suro cannot open the next objective yet. '
          : 'Suro saved your work. '}
        The open ideas wait under &ldquo;Come back to these&rdquo; in the concept panel.
      </p>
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
  quiz,
  busy,
  onExplain,
  onReadAgain,
  onLater,
}: {
  state: Teaching['state'];
  gap: GapView;
  quiz: QuizView;
  busy: boolean;
  onExplain: () => void;
  onReadAgain: () => void;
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
      {gap.answered && quiz.reading && (
        <>
          <p>Suro is reading your answer.</p>
          <ReadAgainAt at={quiz.read_again_at} />
        </>
      )}
      {gap.answered && !quiz.reading && (
        <p>
          Suro could not check your answer.{' '}
          {quiz.unread > 0 && (
            <button type="button" disabled={busy} onClick={onReadAgain}>
              Read again
            </button>
          )}
        </p>
      )}
      {later}
    </section>
  );
}
