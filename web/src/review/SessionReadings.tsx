import { memo, useEffect, useRef, useState } from 'react';
import { getMaterial, noAnswer, skipReadings } from '../api.ts';
import type { Answer, Material, Teaching } from '../api.ts';
import type { Drafts } from '../box.ts';
import { Readings } from './Readings.tsx';
import { restNotTaken, useSteps, useTypedReadings } from './useReadings.ts';
import './review.css';

/** From when Suro uses an answer that the learner gives now. */
function usedFrom({ state, next, late_readings: late }: Teaching, busy: boolean): string {
  // The server counts the pause in each objective: see handoff.py.
  const later = 'once there has been a pause of an hour or more since its last reply there.';
  // Suro can be starting the next objective now, and the screen does not know whether it did.
  if (state === 'not_started' || (busy && next !== null)) {
    return `Suro uses your answer in each objective that it has not started yet, and in the others ${later}`;
  }
  return late === 'next_objective'
    ? `Suro uses your answer from the next objective on. In an objective that it has started, it uses your answer ${later}`
    : `No objective of this material is left to start. In one that it has started, Suro uses your answer ${later}`;
}

/**
 * The questions on a reading during the session: a button, and a dialog over the conversation,
 * which goes on behind it. The answers on their way are here, so they also end after the dialog
 * closes.
 */
export const SessionReadings = memo(function SessionReadings({
  materialId,
  teaching,
  busy,
  drafts,
  lost,
  onLost,
}: {
  materialId: number;
  teaching: Teaching;
  busy: boolean;
  drafts: Drafts;
  /** What Suro says about an answer that failed after the learner left. */
  lost: string | null;
  /** The screen that sent an answer is gone. Null: the learner saw the readings again. */
  onLost: (id: number, words: string | null) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [material, setMaterial] = useState<Material | null>(null);
  const [alert, setAlert] = useState<string | null>(null);
  const typed = useTypedReadings(drafts.get(materialId)?.readings);
  const { steps, inTurn, given } = useSteps();
  // The learner left the session, and an answer can still be on its way.
  const hasLeft = useRef(false);
  // The newest answers, for a click that waited for the request before it.
  const latest = useRef<Material | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (isOpen && dialog.current?.open === false) {
      dialog.current.showModal();
      // The questions are long, so a screen reader starts at the top and not at a button.
      title.current?.focus();
    }
  }, [isOpen]);

  useEffect(() => {
    const draft = drafts.get(materialId);
    if (draft !== undefined) {
      drafts.set(materialId, { ...draft, readings: typed.texts });
    }
  }, [drafts, materialId, typed.texts]);

  useEffect(() => {
    hasLeft.current = false;
    return () => {
      hasLeft.current = true;
    };
  }, []);

  function show(now: Material) {
    latest.current = now;
    setMaterial(now);
  }

  /** The learner sees in the dialog what Suro has, so an older message has done its work. */
  function seen() {
    if (dialog.current?.open === true) {
      onLost(materialId, null);
    }
  }

  /** Says why Suro did not take a click, also when this screen is gone. */
  function tell(problem: string) {
    setAlert(problem);
    if (hasLeft.current) {
      // Not the problem: its words can ask for a click that the other screens do not have.
      const name = latest.current?.session_name ?? '';
      onLost(
        materialId,
        `Suro may not have all your answers on the readings of “${name}”. Check them again.`,
      );
    }
  }

  /** Sends one request in its turn, and shows its reply or the problem. */
  function act(request: () => Promise<Answer<Material>>, done?: () => void) {
    void inTurn(async () => {
      setAlert(null);
      const answer = await request().catch(() => null);
      if (answer?.ok === true) {
        done?.();
        show(answer.value);
        seen();
        const draft = drafts.get(materialId);
        if (hasLeft.current && draft !== undefined && draft.readings === typed.texts) {
          // The effect above does not run any more, and the saved text must not come back.
          drafts.set(materialId, { ...draft, readings: typed.now() });
        }
        return true;
      }
      // The answer can be saved, and only the reply was lost.
      const now = await getMaterial(materialId).catch(() => null);
      if (now?.ok === true) {
        show(now.value);
      }
      const problem = answer === null ? noAnswer : answer.message;
      tell(steps.current.length > 1 ? `${problem} ${restNotTaken}` : problem);
      return false;
    });
  }

  function open() {
    setIsOpen(true);
    // Another tab can have answered since. In its turn, so that it is never older than an answer.
    void inTurn(async () => {
      setAlert(null);
      const now = await getMaterial(materialId).catch(() => null);
      if (now?.ok === true) {
        show(now.value);
        seen();
      } else if (dialog.current?.open === true) {
        setAlert(now === null ? noAnswer : now.message);
      }
      return true;
    });
  }

  function skipAll() {
    void inTurn(() => Promise.resolve(!typed.stops(latest.current?.readings ?? [], tell)));
    act(() => skipReadings(materialId));
  }

  return (
    <>
      <button ref={button} type="button" aria-haspopup="dialog" onClick={open}>
        Check readings
      </button>
      {alert !== null && !isOpen && (
        <p className="problem" role="alert">
          Check your answers on the readings again. {alert}
        </p>
      )}
      <dialog
        ref={dialog}
        className="review session-readings"
        aria-labelledby="session-readings"
        onClose={() => {
          setIsOpen(false);
          // The learner saw this one. A later one is about an answer that was on its way.
          setAlert(null);
          button.current?.focus();
        }}
      >
        {isOpen && (
          <>
            <header>
              <h2 ref={title} id="session-readings" tabIndex={-1}>
                Readings of your pages
              </h2>
              <button type="button" onClick={() => dialog.current?.close()}>
                Back to the session
              </button>
            </header>
            <div className="scroll">
              {material === null && alert === null && <p>Suro is opening the readings.</p>}
              {material !== null && (
                <Readings
                  material={material}
                  disabled={false}
                  act={act}
                  given={given}
                  typed={typed}
                  onSkipAll={skipAll}
                  after={title}
                  usedFrom={usedFrom(teaching, busy)}
                />
              )}
            </div>
            {(alert ?? lost) !== null && (
              <p className="problem lost" role="alert">
                {alert ?? lost}
              </p>
            )}
          </>
        )}
      </dialog>
    </>
  );
});
