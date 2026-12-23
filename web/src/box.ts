import type { Teaching } from './api.ts';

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
