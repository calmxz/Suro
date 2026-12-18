import { memo } from 'react';
import type { PanelConcept, Teaching } from './api.ts';

const stateWords: Record<PanelConcept['state'], string> = {
  explained: 'Explained',
  not_yet: 'Not yet',
  not_asked: 'Not asked yet',
  skipped: 'Skipped',
  unavailable: 'Unavailable',
};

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
                  <span>{concept.name}</span>{' '}
                  <span className={`state ${concept.state}`}>{stateWords[concept.state]}</span>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </aside>
  );
});
