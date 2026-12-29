import { memo } from 'react';
import { TRIES } from '../api.ts';
import type { PanelConcept, Teaching } from '../api.ts';

const stateWords: Record<PanelConcept['state'], string> = {
  explained: 'Explained',
  not_yet: 'Not yet',
  not_asked: 'Not asked yet',
  skipped: 'Skipped',
  unavailable: 'Unavailable',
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
 * could not check an answer on it. `inResults` leaves out the date and the count of answers, and says
 * when the latest answer was right although the concept is not explained.
 */
export function ConceptLine({
  concept,
  inResults = false,
  nameId,
}: {
  concept: PanelConcept;
  inResults?: boolean;
  /** The ID of the name, for a button that is about the concept. */
  nameId?: string;
}) {
  // With no hint and no answer in the count, the open question is one of the final assessment whose
  // answer Suro never checked, or one that Suro could not write and never asked. No new try counts for it: see point 9 of ADR 0029. The server also
  // hides the hint while Suro asks about the concept, but no results show then.
  const neverChecked = concept.reason === null && concept.unchecked_answers === 0;
  return (
    <>
      <span id={nameId}>{concept.name}</span>{' '}
      <span className={`state ${concept.state}`}>
        {inResults ? stateWords[concept.state] : panelState(concept)}
      </span>
      {inResults && concept.latest_try_right && (
        <>
          <p className="reason">
            Your latest answer was right. One question on this concept is still open
            {concept.open_question === null ? '.' : `: \u201c${concept.open_question}\u201d`}
          </p>
          {concept.reason !== null && (
            <p className="reason">This hint is about your earlier answer to it:</p>
          )}
          {neverChecked && (
            <p className="reason">
              {concept.open_question === null
                ? 'Suro has not asked it yet.'
                : 'Suro could not check your answer to it.'}
              {concept.can_check && ' You can ask for a new check in the concept panel.'}
            </p>
          )}
        </>
      )}
      {concept.state === 'not_yet' && concept.reason !== null && (
        <p className="reason">{concept.reason}</p>
      )}
      {concept.state === 'unavailable' && (
        <p className="unchecked">Suro cannot explain or check this concept now.</p>
      )}
      {concept.unchecked_answers > 0 && (
        <p className="unchecked">Suro could not check {uncheckedWords(concept)} on this concept.</p>
      )}
    </>
  );
}

/** The words of the button on a concept of the list. */
function actWords(concept: PanelConcept): string {
  if (concept.can_try_again) {
    return concept.state === 'unavailable' ? 'Try again' : 'Get a new question';
  }
  return concept.tries >= TRIES ? 'Explain this again' : 'Work on this now';
}

/** Asks for new questions on a concept that the final assessment decided. */
function CheckAgain({
  concept,
  busy,
  nameId,
  onCheck,
}: {
  concept: PanelConcept;
  busy: boolean;
  /** The ID of the element that names the concept. */
  nameId: string;
  onCheck: (concept: PanelConcept) => void;
}) {
  return (
    <button
      type="button"
      disabled={busy}
      aria-describedby={nameId}
      onClick={() => onCheck(concept)}
    >
      Check this again
    </button>
  );
}

/**
 * Each open idea other than the one in work, and each concept that Suro could not explain or check.
 * A button works on it when that is possible now. Nothing when the list is empty.
 */
function ComeBack({
  id,
  concepts,
  inAssessment,
  busy,
  onWork,
  onCheck,
}: {
  id: string;
  concepts: Array<PanelConcept>;
  /** The concepts of the objective whose final assessment runs: some may have their answer. */
  inAssessment: Array<PanelConcept>;
  busy: boolean;
  onWork: (concept: PanelConcept) => void;
  onCheck: (concept: PanelConcept) => void;
}) {
  if (concepts.length === 0) {
    return null;
  }
  return (
    <section aria-labelledby={`${id}-title`}>
      <h3 id={`${id}-title`}>Come back to these</h3>
      <ul className="concepts">
        {concepts.map((concept) => (
          <li key={concept.id}>
            <span id={`${id}-${concept.id}`}>{concept.name}</span>
            {concept.reason !== null && <p className="reason">{concept.reason}</p>}
            {concept.tries >= TRIES && (
              <p className="reason">
                {concept.state === 'not_yet' && !concept.decided
                  ? `You have used all three tries on this idea.${inAssessment.includes(concept) ? '' : ' The final assessment asks about it again.'}`
                  : 'It had its three tries.'}
              </p>
            )}
            {concept.state === 'unavailable' && !concept.can_try_again && (
              <p className="reason">You can try it again after what you work on now.</p>
            )}
            {(concept.can_work || concept.can_try_again) && (
              <button
                type="button"
                disabled={busy}
                aria-describedby={`${id}-${concept.id}`}
                onClick={() => onWork(concept)}
              >
                {actWords(concept)}
              </button>
            )}
            {concept.can_check && (
              <CheckAgain {...{ concept, busy, onCheck }} nameId={`${id}-${concept.id}`} />
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

/**
 * Each objective with its count, and each concept with its state. Then the open ideas to come back
 * to. `inWork` is the concept that the learner works on now, if any: it is not in that list, and
 * no other concept can start then. `assessing` is the title of the objective whose questions of the
 * final assessment run now, if any.
 */
export const ConceptPanel = memo(function ConceptPanel({
  id,
  open,
  objectives,
  inWork,
  assessing,
  busy,
  onWork,
  onCheck,
}: {
  id: string;
  open: boolean;
  objectives: Teaching['objectives'];
  inWork: number | null;
  assessing: string | null;
  busy: boolean;
  onWork: (concept: PanelConcept) => void;
  onCheck: (concept: PanelConcept) => void;
}) {
  const toComeBack = objectives
    .flatMap((objective) => objective.concepts)
    .filter(
      (concept) =>
        concept.id !== inWork &&
        (concept.state === 'not_yet' ||
          concept.state === 'unavailable' ||
          concept.can_work ||
          concept.can_try_again),
    );
  return (
    <aside id={id} className={open ? 'panel open' : 'panel'} aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Concepts</h2>
      <ol className="objectives">
        {objectives.map((objective, index) => (
          <li key={index}>
            <h3>{objective.title}</h3>
            {!objective.removed && objective.concept_count > 0 && (
              <p className="count">
                {objective.explained} of {objective.concept_count} explained
              </p>
            )}
            <ul className="concepts">
              {objective.concepts.map((concept, position) => (
                <li key={position}>
                  <ConceptLine concept={concept} nameId={`${id}-name-${concept.id}`} />
                  {/* An open idea has its buttons in the list below. */}
                  {concept.can_check && concept.state === 'explained' && (
                    <CheckAgain
                      {...{ concept, busy, onCheck }}
                      nameId={`${id}-name-${concept.id}`}
                    />
                  )}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
      <ComeBack
        id={`${id}-later`}
        concepts={toComeBack}
        inAssessment={objectives
          .filter((objective) => objective.title === assessing)
          .flatMap((objective) => objective.concepts)}
        {...{ busy, onWork, onCheck }}
      />
    </aside>
  );
});

/** Where the learner finds the concepts that a model refused to explain or to check. */
export function WaitsInPanel() {
  return (
    <p>
      What Suro could not explain or check waits under &ldquo;Come back to these&rdquo; in the
      concept panel.
    </p>
  );
}
