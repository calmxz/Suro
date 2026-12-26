import type { Teaching } from '../api.ts';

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
