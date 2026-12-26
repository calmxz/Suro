import type { PanelConcept, Teaching } from './api.ts';
import { ConceptLine } from './ConceptPanel.tsx';
import { canTryAgain } from './Next.tsx';
import { ReadAgainAt, WaitsInPanel } from './Quiz.tsx';

type AssessmentView = NonNullable<Teaching['assessment']>;

const listFormat = new Intl.ListFormat('en');

/** What the answers on the latest objective showed. No score. */
export function AssessmentResults({ results }: { results: Array<PanelConcept> }) {
  return (
    <section className="results" aria-labelledby="results-title">
      <h2 id="results-title">What your answers showed</h2>
      <ul className="concepts">
        {results.map((concept) => (
          <li key={concept.id}>
            <ConceptLine concept={concept} stateOnly />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Before the first question: the open ideas, and the start. The learner chooses the day. */
function Before({
  teaching,
  assessment,
  busy,
  onStart,
  onWork,
}: {
  teaching: Teaching;
  assessment: AssessmentView;
  busy: boolean;
  onStart: () => void;
  onWork: (concept: PanelConcept) => void;
}) {
  const suggested = teaching.quiz?.suggestion?.concept_id;
  const target = teaching.quiz?.results.find((concept) => concept.id === suggested);
  const { open_ideas: open } = assessment;
  return (
    <section className="next offer" aria-labelledby="assessment-title">
      <h2 id="assessment-title">The final assessment is next</h2>
      <p>
        You had every quiz. The final assessment asks new questions on each idea, one objective at a
        time. You choose the day.
      </p>
      {open.length > 0 && (
        <p>
          Still open: {listFormat.format(open)}. It is better to work on{' '}
          {open.length === 1 ? 'this' : 'these'} first, but you can start now.
          {target === undefined &&
            ` You find ${open.length === 1 ? 'it' : 'them'} under “Come back to these” in the concept panel.`}
        </p>
      )}
      {canTryAgain(teaching, target?.id) && <WaitsInPanel />}
      {target !== undefined && (
        <button type="button" disabled={busy} onClick={() => onWork(target)}>
          {target.can_try_again
            ? `Get a new question on ${target.name}`
            : `Work on ${target.name} now`}
        </button>
      )}
      <button type="button" disabled={busy} onClick={onStart}>
        Start the final assessment
      </button>
    </section>
  );
}

/** The result of the session, as a count with each open idea by its name. No percentage. */
function Result({ teaching, assessment }: { teaching: Teaching; assessment: AssessmentView }) {
  const { complete, started, explained, unavailable } = assessment;
  const { concept_count: count, open_ideas: open } = assessment;
  const chosen = teaching.objectives.some((objective) => objective.removed)
    ? ' in the objectives that you chose'
    : '';
  return (
    <section className="next offer" aria-labelledby="assessment-title">
      <h2 id="assessment-title">
        {complete
          ? 'This session is complete'
          : started
            ? 'The final assessment is over'
            : 'You went through every objective'}
      </h2>
      {count > 0 && (
        <p>
          You explained {explained} of {count}
          {chosen}.
        </p>
      )}
      {open.length > 0 && (
        <p>
          Still open: {listFormat.format(open)}. You find {open.length === 1 ? 'it' : 'them'} under
          &ldquo;Come back to these&rdquo; in the concept panel.
        </p>
      )}
      {unavailable.length > 0 && (
        <p>
          Suro could not check {listFormat.format(unavailable)}. You can try again in the concept
          panel.
        </p>
      )}
    </section>
  );
}

/** The questions of an objective: the open one, or what Suro does before the results come. */
function Questions({
  assessment,
  busy,
  onStart,
  onReadAgain,
}: {
  assessment: AssessmentView;
  busy: boolean;
  onStart: () => void;
  onReadAgain: () => void;
}) {
  const { question, reading, unread } = assessment;
  if (question !== null) {
    return (
      <section className="next quiz-question" aria-labelledby="question-title">
        <h2 id="question-title">Final assessment on {question.concept}</h2>
        {question.because === 'close' && <p>This is one more question on this idea.</p>}
        {question.because === 'not_checked' && (
          <p>
            Suro could not check your last answer on this idea. That is no fault of yours. This is a
            new question on it.
          </p>
        )}
        <p>You can stop here. Suro keeps your answers.</p>
      </section>
    );
  }
  return (
    <section className="next offer" aria-labelledby="assessment-title">
      <h2 id="assessment-title">Your answers on {assessment.objective}</h2>
      {reading && (
        <>
          <p>Suro is reading your answers. The results come when it is done.</p>
          <ReadAgainAt at={assessment.read_again_at} />
        </>
      )}
      {unread > 0 && (
        <p>
          Suro could not read {unread} of your answers.{' '}
          <button type="button" disabled={busy} onClick={onReadAgain}>
            Read again
          </button>
        </p>
      )}
      {assessment.needs_question && (
        <p>
          Suro has to write another question before the results come.{' '}
          <button type="button" disabled={busy} onClick={onStart}>
            Get the question
          </button>
        </p>
      )}
    </section>
  );
}

/** The final assessment, from its start to the result of the session. */
export function FinalAssessment({
  teaching,
  assessment,
  busy,
  onStart,
  onReadAgain,
  onWork,
}: {
  teaching: Teaching;
  assessment: AssessmentView;
  busy: boolean;
  /** Suro writes the questions of the next objective, or the one that is missing. */
  onStart: () => void;
  onReadAgain: () => void;
  onWork: (concept: PanelConcept) => void;
}) {
  const { running, started, objective } = assessment;
  if (running) {
    return <Questions {...{ assessment, busy, onStart, onReadAgain }} />;
  }
  if (objective === null) {
    return <Result teaching={teaching} assessment={assessment} />;
  }
  if (!started) {
    return <Before {...{ teaching, assessment, busy, onStart, onWork }} />;
  }
  return (
    <section className="next offer" aria-labelledby="assessment-title">
      <h2 id="assessment-title">The final assessment goes on</h2>
      <p>
        The next questions are on &ldquo;{objective}&rdquo;. You can stop here, and go on from here
        on any day.
      </p>
      <button type="button" disabled={busy} onClick={onStart}>
        Go on
      </button>
    </section>
  );
}
