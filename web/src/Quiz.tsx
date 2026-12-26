import type { ReactNode } from 'react';
import type { QuizQuestion, Teaching } from './api.ts';
import { ConceptLine } from './ConceptPanel.tsx';

type QuizView = NonNullable<Teaching['quiz']>;

const timeFormat = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' });

/**
 * While Suro reads, the time from which the learner can have the answers read again. A judge
 * call that a stopped server lost holds an answer until then.
 */
export function ReadAgainAt({ at }: { at: string | null }) {
  if (at === null) {
    return null;
  }
  const time = timeFormat.format(new Date(at));
  return <p>If Suro is not done by {time}, you can ask it to read again then.</p>;
}

const typeWords: Record<QuizQuestion['types'][number], string> = {
  explain: 'explain',
  apply: 'apply',
  work_a_problem: 'work a problem',
  compare: 'compare',
  choose_and_give_reason: 'choose and give the reason',
};

/** The early offer of the quiz, after strong answers. */
export function QuizOffer({
  busy,
  onAnswer,
}: {
  busy: boolean;
  onAnswer: (accept: boolean) => void;
}) {
  return (
    <section className="next offer" aria-labelledby="offer-title">
      <h2 id="offer-title">The quiz</h2>
      <p>You can take the quiz on this objective now, or go on learning first.</p>
      <button type="button" disabled={busy} onClick={() => onAnswer(true)}>
        Take the quiz now
      </button>
      <button type="button" disabled={busy} onClick={() => onAnswer(false)}>
        Go on learning
      </button>
    </section>
  );
}

/** Where the learner finds the concepts that a model refused to explain or to check. */
export function WaitsInPanel() {
  return (
    <p>
      What Suro could not explain or check waits under &ldquo;Come back to these&rdquo; in the
      concept panel.
    </p>
  );
}

/** The teaching of the objective has ended: the learner starts the quiz, or asks more first. */
export function QuizStart({
  busy,
  waits,
  onStart,
}: {
  busy: boolean;
  /** Suro could not explain a concept, and the learner can ask for it again now. */
  waits: boolean;
  onStart: () => void;
}) {
  return (
    <section className="next offer" aria-labelledby="ended-title">
      <h2 id="ended-title">The quiz is next</h2>
      <p>
        The teaching of this objective is done. Start the quiz when you are ready, or ask Suro more
        questions first.
      </p>
      {waits && <WaitsInPanel />}
      <button type="button" disabled={busy} onClick={onStart}>
        Start the quiz
      </button>
    </section>
  );
}

/**
 * Which question is open, above the answer box. A concept with more questions says why, such as
 * "2 questions: explain, then apply". The question itself is the tutor's last turn. The learner can
 * stop before each new concept: the server keeps the answers, and the same question opens again.
 */
export function OpenQuestion({ question }: { question: QuizQuestion }) {
  return (
    <section className="next quiz-question" aria-labelledby="question-title">
      <h2 id="question-title">Quiz on {question.concept}</h2>
      {question.types.length > 1 && (
        <p>
          Question {question.number} of {question.types.length}. {question.types.length} questions:{' '}
          {question.types.map((type) => typeWords[type]).join(', then ')}.
        </p>
      )}
      {question.number === 1 && <p>You can stop here. Suro keeps your answers.</p>}
    </section>
  );
}

/**
 * The end of the quiz: Suro still reads the answers, or each concept with what the answers
 * showed, and the reason for each concept that is not explained. No score. The server sends no
 * results while it reads a quiz answer. A read of the answer of a try keeps them.
 */
export function QuizResults({
  quiz,
  busy,
  onReadAgain,
}: {
  quiz: QuizView;
  busy: boolean;
  onReadAgain: () => void;
}) {
  if (quiz.results.length === 0) {
    return (
      <>
        <p className="writing">Suro is reading your answers. The results come when it is done.</p>
        <ReadAgainAt at={quiz.read_again_at} />
      </>
    );
  }
  return (
    <Results results={quiz.results}>
      <ReadAgain quiz={quiz} busy={busy} onReadAgain={onReadAgain} />
    </Results>
  );
}

/** Each concept with what the answers showed, of a quiz or of the final assessment. No score. */
export function Results({
  results,
  children,
}: {
  results: QuizView['results'];
  children?: ReactNode;
}) {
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
      {children}
    </section>
  );
}

/** What Suro still reads, and the button for the answers that it could not read. */
export function ReadAgain({
  quiz,
  busy,
  onReadAgain,
}: {
  quiz: Pick<QuizView, 'reading' | 'read_again_at' | 'unread'>;
  busy: boolean;
  onReadAgain: () => void;
}) {
  return (
    <>
      {quiz.reading && (
        <>
          <p>Suro is reading one of your answers.</p>
          <ReadAgainAt at={quiz.read_again_at} />
        </>
      )}
      <Unread count={quiz.unread} busy={busy} onReadAgain={onReadAgain} />
    </>
  );
}

/** The button for the answers that Suro could not read, if there are any. */
export function Unread({
  count,
  busy,
  onReadAgain,
}: {
  count: number;
  busy: boolean;
  onReadAgain: () => void;
}) {
  if (count === 0) {
    return null;
  }
  return (
    <p>
      Suro could not read {count} of your answers.{' '}
      <button type="button" disabled={busy} onClick={onReadAgain}>
        Read again
      </button>
    </p>
  );
}
