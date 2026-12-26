import type { PanelConcept, Teaching } from './api.ts';
import { WaitsInPanel } from './Quiz.tsx';

type Suggestion = NonNullable<NonNullable<Teaching['quiz']>['suggestion']>;

// The learner never reads the words "mastery" or "gap": a concept that is not explained yet is an
// open idea.
const because: Record<Suggestion['because'], string> = {
  close: 'because your answer was already close',
  first: 'because it is the first open idea of this objective',
  no_tries_left: 'because each open idea had its three tries',
  not_checked: 'because Suro could not check your answer on it',
  cannot_ask: 'because Suro cannot ask a new question on an open idea now',
};

export const listFormat = new Intl.ListFormat('en');

/** The learner is between two objectives: the quiz of one is over, and the next can open. */
export function isBetween(teaching: Teaching | null): teaching is Teaching {
  return teaching !== null && (teaching.next !== null || teaching.every_objective_done);
}

/** Suro can explain a concept now, or ask a new question on it, after a model refused that. */
export function canTryAgain(teaching: Teaching, except?: number): boolean {
  return teaching.objectives.some((objective) =>
    objective.concepts.some((concept) => concept.can_try_again && concept.id !== except),
  );
}

/** The concept that Suro suggests to work on now, with its reason. */
export function Suggested({
  concept,
  suggestion,
}: {
  concept: PanelConcept;
  suggestion: Suggestion;
}) {
  return (
    <p>
      Suro suggests: work on {concept.name} now, {because[suggestion.because]}.
    </p>
  );
}

/** The button that starts the work on the concept that Suro suggests. */
export function WorkOn({
  concept,
  busy,
  onWork,
}: {
  concept: PanelConcept;
  busy: boolean;
  onWork: (concept: PanelConcept) => void;
}) {
  return (
    <button type="button" disabled={busy} onClick={() => onWork(concept)}>
      {concept.can_try_again
        ? `Get a new question on ${concept.name}`
        : `Work on ${concept.name} now`}
    </button>
  );
}

/**
 * Between two objectives: Suro's one suggestion with its reason, the next objective with the open
 * ideas that it builds on, and the choices. The results above name each open idea of the quiz.
 */
export function WhatNext({
  teaching,
  next,
  busy,
  onWork,
  onGoOn,
  onKnow,
  onBreak,
}: {
  teaching: Teaching;
  next: NonNullable<Teaching['next']>;
  busy: boolean;
  onWork: (concept: PanelConcept) => void;
  onGoOn: () => void;
  onKnow: (objectiveId: number) => void;
  onBreak: () => void;
}) {
  const { quiz, state } = teaching;
  const suggestion = quiz?.suggestion ?? null;
  const target = quiz?.results.find((concept) => concept.id === suggestion?.concept_id);
  const openIdeas = teaching.objectives.some((objective) =>
    objective.concepts.some((concept) => concept.state === 'not_yet' || concept.can_work),
  );
  return (
    <section className="next offer" aria-labelledby="next-title">
      <h2 id="next-title">{state === 'on_break' ? 'You are on a break' : 'What comes next'}</h2>
      {state === 'on_break' && (
        <p>Suro saved your work. You can close Suro, and go on from here on any day.</p>
      )}
      {suggestion !== null && target !== undefined && (
        <Suggested concept={target} suggestion={suggestion} />
      )}
      {suggestion !== null && target === undefined && (
        <p>Suro suggests: go on, {because[suggestion.because]}.</p>
      )}
      <p>
        The next objective is &ldquo;{next.title}&rdquo;.
        {next.builds_on_open.length > 0 &&
          ` It builds on ${listFormat.format(next.builds_on_open)}, which ${
            next.builds_on_open.length === 1 ? 'is still an open idea' : 'are still open ideas'
          }.`}
      </p>
      {target === undefined && openIdeas && (
        <p>The open ideas wait under &ldquo;Come back to these&rdquo; in the concept panel.</p>
      )}
      {canTryAgain(teaching, target?.id) && <WaitsInPanel />}
      {target !== undefined && <WorkOn concept={target} busy={busy} onWork={onWork} />}
      <button type="button" disabled={busy} onClick={onGoOn}>
        Go on
      </button>
      {next.can_quiz && (
        <button type="button" disabled={busy} onClick={() => onKnow(next.id)}>
          I know this. Go to its quiz
        </button>
      )}
      {state === 'results' && (
        <button type="button" disabled={busy} onClick={onBreak}>
          Take a break
        </button>
      )}
    </section>
  );
}
