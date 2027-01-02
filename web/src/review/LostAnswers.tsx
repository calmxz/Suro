import { createContext, useState } from 'react';
import type { ReactNode } from 'react';
import '../base.css';
import './review.css';

type Lost = { materialId: number; words: string };

type Tell = {
  /** An answer on a reading failed after the learner left its session. */
  tell: (lost: Lost) => void;
  /** The learner saw the readings of this session again. */
  forget: (materialId: number) => void;
};

export const LostAnswersContext = createContext<Tell>({ tell: () => {}, forget: () => {} });

/**
 * Says on every screen that an answer on a reading failed, because the screen that sent it is
 * gone. It stays until the learner closes it or looks at the readings of that session.
 */
export function LostAnswers({ children }: { children: ReactNode }) {
  const [lost, setLost] = useState<Array<Lost>>([]);
  const [value] = useState<Tell>(() => {
    const forget = (materialId: number) =>
      setLost((now) => now.filter((other) => other.materialId !== materialId));
    return {
      forget,
      tell: (one) => {
        forget(one.materialId);
        setLost((now) => [...now, one]);
      },
    };
  });
  return (
    <LostAnswersContext value={value}>
      {lost.length > 0 && (
        <div className="lost-answers">
          {lost.map(({ materialId, words }) => (
            <div key={materialId}>
              <p role="alert">{words}</p>
              <button type="button" onClick={() => value.forget(materialId)}>
                Close
              </button>
            </div>
          ))}
        </div>
      )}
      {children}
    </LostAnswersContext>
  );
}
