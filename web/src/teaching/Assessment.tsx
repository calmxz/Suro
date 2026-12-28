import { TRIES } from '../api.ts';
import type { PanelConcept, Teaching } from '../api.ts';
import { WaitsInPanel } from './ConceptPanel.tsx';
import { listFormat, Suggested, WorkOn } from './Next.tsx';
import { canTryAgain, suggestedConcept } from './progress.ts';
import { LostAt, ReadAgainAt, Unread } from './ReadAgain.tsx';

type AssessmentView = NonNullable<Teaching['assessment']>;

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
  const suggestion = teaching.quiz?.suggestion ?? null;
  const target = suggestedConcept(teaching);
  const { open_ideas: open } = assessment;
  // Also an idea with an answer that Suro could not read yet: it still has a try.
  const toTry = teaching.objectives
    .flatMap((objective) => objective.concepts)
    .filter((concept) => concept.state === 'not_yet' && concept.tries < TRIES)
    .map((concept) => concept.name);
  const onlySome = toTry.length > 0 && toTry.length < open.length;
  return (
    <section className="next offer" aria-labelledby="assessment-title">
      <h2 id="assessment-title">The final assessment is next</h2>
      <p>
        You had every quiz. The final assessment asks new questions on each idea, one objective at a
        time. You choose the day.
      </p>
      {open.length > 0 && (
        <p>
          Still open: {listFormat.format(open)}.
          {toTry.length > 0 &&
            ` It is better to work on ${
              onlySome ? listFormat.format(toTry) : open.length === 1 ? 'this' : 'these'
            } first, but you can start now.`}
          {open.some((name) => name !== target?.name) &&
            ` You find ${open.length === 1 ? 'it' : onlySome ? 'the open ideas' : 'them'} under “Come back to these” in the concept panel.`}
        </p>
      )}
      {suggestion !== null && target !== undefined && (
        <Suggested concept={target} suggestion={suggestion} />
      )}
      {canTryAgain(teaching, target?.id) && <WaitsInPanel />}
      {target !== undefined && <WorkOn concept={target} busy={busy} onWork={onWork} />}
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
      {complete && (
        <p>
          You can read the whole conversation here. To test yourself again, ask for a new check of
          an idea in the concept panel.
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
  const { question, reading, unread, check_on: checked, writing_lost_at: lostAt } = assessment;
  if (question !== null) {
    return (
      <section className="next quiz-question" aria-labelledby="question-title">
        <h2 id="question-title">
          {checked === null ? 'Final assessment' : 'New check'} on {question.concept}
        </h2>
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
      <h2 id="assessment-title">Your answers on {checked ?? assessment.objective}</h2>
      {lostAt !== null && (
        <>
          <p>Suro is writing another question. This page changes when it is done.</p>
          {/* An answer that Suro still has to read comes before the button for the question. */}
          {reading ? (
            <ReadAgainAt at={assessment.read_again_at} />
          ) : (
            unread === 0 && <LostAt at={lostAt}>ask for the question</LostAt>
          )}
        </>
      )}
      {reading && lostAt === null && (
        <>
          <p>Suro is reading your answers. The results come when it is done.</p>
          <ReadAgainAt at={assessment.read_again_at} />
        </>
      )}
      <Unread count={unread} busy={busy} onReadAgain={onReadAgain} />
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
