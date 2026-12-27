import type { PanelConcept, Teaching } from '../api.ts';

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

/**
 * The quiz is over, and the learner chooses what comes next or is on a break. An objective with no
 * quiz question stays in the state "ended", and the view then has a quiz only for earlier answers.
 */
export function isAfterQuiz(view: Teaching | null): boolean {
  return (
    view?.state === 'results' ||
    view?.state === 'on_break' ||
    (view?.state === 'ended' && view.quiz !== null)
  );
}

/** The concept that Suro suggests to work on. It can be of another objective than the results. */
export function suggestedConcept(teaching: Teaching): PanelConcept | undefined {
  const id = teaching.quiz?.suggestion?.concept_id;
  return teaching.objectives
    .flatMap((objective) => objective.concepts)
    .find((concept) => concept.id === id);
}
