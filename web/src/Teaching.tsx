import { memo, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { answerQuizOffer, getTeaching, sendMessage, startTeaching } from './api.ts';
import type { Teaching as TeachingView } from './api.ts';
import { ConceptPanel } from './ConceptPanel.tsx';
import './teaching.css';

// The server's limit and messages. The server is the real check: this one only answers fast.
// The limit counts code points, as the server does.
const messageLimit = 5000;
const emptyMessage = 'The message is empty. Write a message first.';
const tooLongMessage = 'This message is longer than 5,000 characters. Write a shorter message.';
const noAnswer = 'Suro did not answer. Try again.';
const stillWriting = 'Suro is still writing its reply. Reload the page later to see it.';
// Not "Try again": a reply can still run on the server, and a second message would pay twice.
const unreachable = 'Suro did not answer. Reload the page later.';
// While Suro writes a reply that the screen did not get, the screen asks the server every
// askEvery milliseconds. It stops asking after askFor milliseconds.
const askEvery = 2000;
const askFor = 10 * 60 * 1000;
// Asking stops after this many failed requests in a row.
const askFailures = 3;
// From this width on, the panel is a column beside the conversation, and it starts open.
// Below it, the panel starts closed, and it slides over the conversation. 48rem is 768 px.
// The panel opens or closes when the width crosses this line.
const wide = '(min-width: 48rem)';

type Turn = TeachingView['turns'][number];
/** A reply that streams: the learner's message that it answers, and the tutor's text so far. */
type Pending = { said: string | null; text: string };
/**
 * What Suro saved after a reply that the screen did not get the end of, and the words of the
 * last failed reply, when the server gave them.
 */
type LostReply = {
  status: 'saved' | 'none' | 'writing' | 'unreachable';
  failure: string | null;
};
// One empty list, so that the panel keeps the same props while the teaching loads.
const noObjectives: TeachingView['objectives'] = [];

// Memo: each piece of streamed text renders the conversation again, but not the earlier turns.
const Message = memo(function Message({ turn }: { turn: Turn }) {
  return (
    <article className={`turn ${turn.role}`} aria-label={turn.role === 'tutor' ? 'Suro' : 'You'}>
      <p>{turn.text}</p>
    </article>
  );
});

/** The conversation with the tutor on the first objective, with the concept panel. */
export function Teaching({ materialId, start }: { materialId: number; start: boolean }) {
  const [teaching, setTeaching] = useState<TeachingView | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [isWide, setWide] = useState(() => window.matchMedia(wide).matches);
  const [panelOpen, setPanelOpen] = useState(isWide);
  // The start runs once, also when React runs an effect twice in development.
  const started = useRef(false);
  const closed = useRef(false);
  const log = useRef<HTMLDivElement>(null);
  const turns = teaching?.turns ?? [];
  const state = teaching?.state;

  useEffect(() => {
    const media = window.matchMedia(wide);
    const change = () => {
      setWide(media.matches);
      setPanelOpen(media.matches);
    };
    media.addEventListener('change', change);
    return () => media.removeEventListener('change', change);
  }, []);

  useEffect(() => {
    closed.current = false;
    return () => {
      closed.current = true;
    };
  }, []);

  useEffect(() => {
    let current = true;
    getTeaching(materialId).then(
      (answer) => {
        if (!current) {
          return;
        }
        if (!answer.ok) {
          setAlert(answer.message);
          return;
        }
        setTeaching(answer.value);
        if (answer.value.writing) {
          // The screen loaded while Suro writes a reply.
          const turnCount = answer.value.turns.length;
          void writing(null, async () => {
            const lost = await findLostReply(turnCount);
            if (lost?.status === 'writing') {
              setAlert(stillWriting);
            } else if (lost?.status === 'unreachable') {
              setAlert(unreachable);
            }
          });
        } else if (start && answer.value.state === 'not_started' && !started.current) {
          started.current = true;
          void reply(null, 0);
        }
      },
      () => current && setAlert(noAnswer),
    );
    return () => {
      current = false;
    };
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- The first load runs once for each material.
  }, [materialId, start]);

  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [turns.length, pending]);

  function appendText(piece: string) {
    setPending((now) => now && { ...now, text: now.text + piece });
  }

  /** Streams the tutor's reply to the learner's message, or the first reply when there is none. */
  async function reply(said: string | null, turnCount: number) {
    setAlert(null);
    const findLost = async () => {
      const lost = await findLostReply(turnCount);
      if (lost?.status === 'saved') {
        setText('');
      } else if (lost?.status === 'none') {
        setAlert(lost.failure ?? noAnswer);
      } else if (lost?.status === 'writing') {
        setAlert(stillWriting);
      } else if (lost?.status === 'unreachable') {
        setAlert(unreachable);
      }
    };
    await writing(said, async () => {
      try {
        const answer =
          said === null
            ? await startTeaching(materialId, appendText)
            : await sendMessage(materialId, said, appendText);
        const event = answer.ok ? answer.value : null;
        if (!answer.ok) {
          setAlert(answer.message);
          await refresh();
        } else if (event?.type === 'replied') {
          const learner: Array<Turn> = said === null ? [] : [{ role: 'learner', text: said }];
          const tutor: Turn = { role: 'tutor', text: event.message };
          setTeaching(
            (now) =>
              now && { ...now, state: event.state, turns: [...now.turns, ...learner, tutor] },
          );
          setText('');
        } else if (event?.type === 'failed') {
          // Suro saved neither the message nor the reply. The message stays in the box.
          setAlert(event.detail);
        } else {
          await findLost();
        }
      } catch {
        await findLost();
      }
    });
  }

  /** Shows the pending reply, and keeps the screen busy, while the work runs. */
  async function writing(said: string | null, work: () => Promise<void>) {
    setBusy(true);
    setPending({ said, text: '' });
    try {
      await work();
    } finally {
      setPending(null);
      setBusy(false);
    }
  }

  /** Shows what Suro saved. A refused request can mean that the screen is behind the server. */
  async function refresh(): Promise<TeachingView | null> {
    const now = await getTeaching(materialId).catch(() => null);
    if (now?.ok !== true) {
      return null;
    }
    setTeaching(now.value);
    return now.value;
  }

  /**
   * The screen did not get the end of a reply. Suro finishes a reply on its own, so the screen
   * waits until Suro is done, and then shows what Suro saved. It tells whether Suro saved a reply,
   * saved none, still writes after the wait, or could not be reached. It tells nothing when the
   * screen closed.
   */
  async function findLostReply(turnCount: number): Promise<LostReply | undefined> {
    setPending((now) => now && { ...now, text: '' });
    const end = Date.now() + askFor;
    let failures = 0;
    for (;;) {
      const now = await refresh();
      if (closed.current) {
        return undefined;
      }
      // A failed request says nothing about the reply.
      if (now === null) {
        failures += 1;
        if (failures >= askFailures) {
          return { status: 'unreachable', failure: null };
        }
      } else {
        failures = 0;
        if (!now.writing) {
          const status = now.turns.length > turnCount ? 'saved' : 'none';
          return { status, failure: now.failure };
        }
      }
      if (Date.now() >= end) {
        return { status: 'writing', failure: null };
      }
      await new Promise((resolve) => {
        setTimeout(resolve, askEvery);
      });
    }
  }

  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) {
      return;
    }
    if (text.trim() === '') {
      setAlert(emptyMessage);
    } else if (Array.from(text).length > messageLimit) {
      setAlert(tooLongMessage);
    } else {
      void reply(text, turns.length);
    }
  }

  async function answerOffer(accept: boolean) {
    setBusy(true);
    setAlert(null);
    try {
      const answer = await answerQuizOffer(materialId, accept);
      if (answer.ok) {
        setTeaching(answer.value);
      } else {
        setAlert(answer.message);
        await refresh();
      }
    } catch {
      setAlert(noAnswer);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="teaching">
      <header className="teaching-top">
        <h1>Suro</h1>
        <button
          type="button"
          aria-expanded={panelOpen}
          aria-controls="concept-panel"
          onClick={() => setPanelOpen((open) => !open)}
        >
          Concepts
        </button>
      </header>
      <div className="teaching-body">
        <main className="conversation" inert={!isWide && panelOpen}>
          <div className="log" role="log" aria-label="Conversation" ref={log}>
            {turns.map((turn, index) => (
              <Message key={index} turn={turn} />
            ))}
            {pending !== null && pending.said !== null && (
              <Message turn={{ role: 'learner', text: pending.said }} />
            )}
            {pending !== null && pending.text !== '' && (
              <Message turn={{ role: 'tutor', text: pending.text }} />
            )}
            {pending !== null && pending.text === '' && <p className="writing">Suro is writing.</p>}
          </div>
          {state === 'not_started' && !busy && (
            <p className="next">
              <button type="button" onClick={() => void reply(null, turns.length)}>
                Start learning
              </button>
            </p>
          )}
          {state === 'offer_open' && (
            <section className="next offer" aria-labelledby="offer-title">
              <h2 id="offer-title">The quiz</h2>
              <p>You can take the quiz on this objective now, or go on learning first.</p>
              <button type="button" disabled={busy} onClick={() => void answerOffer(true)}>
                Take the quiz now
              </button>
              <button type="button" disabled={busy} onClick={() => void answerOffer(false)}>
                Go on learning
              </button>
            </section>
          )}
          {state === 'ended' && (
            <p className="next notice">
              The teaching of this objective is done. The quiz is the next step, but Suro cannot
              give the quiz yet.
            </p>
          )}
          {alert !== null && (
            <p className="next problem" role="alert">
              {alert}
            </p>
          )}
          {(state === 'teaching' || state === 'offer_open') && (
            <form className="composer" onSubmit={send}>
              <label htmlFor="message" className="visually-hidden">
                Your message
              </label>
              <textarea
                id="message"
                rows={3}
                value={text}
                readOnly={busy}
                onChange={(event) => setText(event.target.value)}
              />
              <button type="submit" disabled={busy}>
                Send
              </button>
            </form>
          )}
        </main>
        <ConceptPanel
          id="concept-panel"
          open={panelOpen}
          objectives={teaching?.objectives ?? noObjectives}
        />
      </div>
    </div>
  );
}
