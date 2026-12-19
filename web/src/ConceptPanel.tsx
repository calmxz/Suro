import { memo } from 'react';
import type { PanelConcept, Teaching } from './api.ts';

const stateWords: Record<PanelConcept['state'], string> = {
  explained: 'Explained',
  not_yet: 'Not yet',
  not_asked: 'Not asked yet',
};

const dateFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
});

/** The state with what the panel adds: the date of an explained concept, or its answers so far. */
function panelState(concept: PanelConcept): string {
  const words = stateWords[concept.state];
  if (concept.state === 'explained' && concept.verdict_date !== null) {
    return `${words} · ${dateFormat.format(new Date(concept.verdict_date))}`;
  }
  if (concept.state === 'not_yet' && concept.move_ons > 0) {
    return `${words} · ${concept.move_ons} of ${concept.question_count} answers`;
  }
  return words;
}

/** Which answers of the concept Suro could not check. */
function uncheckedWords(concept: PanelConcept): string {
  if (concept.question_count === 1) {
    return 'your answer';
  }
  return concept.unchecked_answers < concept.question_count
    ? 'one of your answers'
    : 'your answers';
}

/**
 * One concept with its state, the reason of a concept that is not explained, and a line when Suro
 * could not check an answer on it. `stateOnly` leaves out the date and the count of answers.
 */
export function ConceptLine({
  concept,
  stateOnly = false,
}: {
  concept: PanelConcept;
  stateOnly?: boolean;
}) {
  return (
    <>
      <span>{concept.name}</span>{' '}
      <span className={`state ${concept.state}`}>
        {stateOnly ? stateWords[concept.state] : panelState(concept)}
      </span>
      {concept.state === 'not_yet' && concept.reason !== null && (
        <p className="reason">{concept.reason}</p>
      )}
      {concept.unchecked_answers > 0 && (
        <p className="unchecked">Suro could not check {uncheckedWords(concept)} on this concept.</p>
      )}
    </>
  );
}

/** Each objective with its count, and each concept with its state. */
export const ConceptPanel = memo(function ConceptPanel({
  id,
  open,
  objectives,
}: {
  id: string;
  open: boolean;
  objectives: Teaching['objectives'];
}) {
  return (
    <aside id={id} className={open ? 'panel open' : 'panel'} aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Concepts</h2>
      <ol className="objectives">
        {objectives.map((objective, index) => (
          <li key={index}>
            <h3>{objective.title}</h3>
            <p className="count">
              {objective.explained} of {objective.concept_count} explained
            </p>
            <ul className="concepts">
              {objective.concepts.map((concept, position) => (
                <li key={position}>
                  <ConceptLine concept={concept} />
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </aside>
  );
});
