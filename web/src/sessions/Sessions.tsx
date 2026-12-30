import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { archiveSession, deleteSession, listSessions, noAnswer, renameSession } from '../api.ts';
import type { Answer, Session } from '../api.ts';
import { askServer, wakeFailures } from '../asking.ts';
import { Skeleton } from '../Skeleton.tsx';
import '../base.css';
import './sessions.css';

const notTheName = 'This is not the name of the session. Suro deleted nothing.';
const noList = 'Suro could not show your sessions. Reload the page later.';

const stateWords: Record<Session['state'], string> = {
  reading: 'Suro is reading the material.',
  failed: 'Suro could not finish reading the material.',
  too_long: 'The material is too long for Suro.',
  refused: 'Suro could not split the material.',
  unreadable: 'Suro could not read any page.',
  unreadable_pages: 'Suro waits for your choice about some pages.',
  ready: '',
};

const dates = new Intl.DateTimeFormat('en', { dateStyle: 'long' });

/**
 * What must be the same in the typed name and in the name of the session. A keyboard types straight
 * quotes and short dashes, and a phone starts with a capital letter.
 */
function sameName(name: string): string {
  return (
    name
      // Before NFKC, which makes two single marks of a double one.
      .replaceAll(/[“”„‟″«»]/g, '"')
      .normalize('NFKC')
      // The characters that nobody sees: see session_name.py on the server.
      .replaceAll(/[\u00AD\u061C\u200B-\u200F\u202A-\u202E\u2060-\u2064\u2066-\u2069\uFEFF]/gu, '')
      .replaceAll(/[‘’‚‛′‹›]/g, "'")
      .replaceAll(/[‐-―−]/g, '-')
      .trim()
      .replaceAll(/\s+/g, ' ')
      .toLowerCase()
  );
}

/** The form that is open under a session. Only one is open at a time, with its typed text. */
type Open = { id: number; form: 'rename' | 'delete'; text: string };

/**
 * The learner's sessions, the newest first, and the archived ones apart. The learner opens,
 * renames, archives, or deletes one. Each reply of the server is the whole list.
 */
export function Sessions({
  age,
  disabled,
  onOpen,
  onDeleted,
  toDelete,
}: {
  /** Another age loads the list again. */
  age: number;
  /** The page sends a material now. */
  disabled: boolean;
  onOpen: (id: number) => void;
  onDeleted: (id: number) => void;
  /** The page asks to delete this session. A new object asks again. */
  toDelete: { id: number } | null;
}) {
  const [sessions, setSessions] = useState<Array<Session> | null>(null);
  // The first list has not come yet, and Suro still asks for it.
  const [loading, setLoading] = useState(true);
  // The ID is that of the session that the learner acted on, or null for the whole list.
  const [alert, setAlert] = useState<{ id: number | null; message: string } | null>(null);
  const [open, setOpen] = useState<Open | null>(null);
  const [sending, setSending] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  // The acts that ended. A list from before one of them is out of date.
  const acts = useRef(0);
  // The times that the whole list was asked for.
  const loads = useRef(0);
  const [reloads, setReloads] = useState(0);
  const busy = disabled || sending;
  const [asked, setAsked] = useState(toDelete);
  if (toDelete !== asked) {
    setAsked(toDelete);
    if (toDelete !== null) {
      setAlert(null);
      setOpen({ id: toDelete.id, form: 'delete', text: '' });
    }
  }

  useEffect(() => {
    const before = acts.current;
    loads.current += 1;
    let current = true;
    const isNeeded = () => current && before === acts.current;
    // Only the first list waits for a server that sleeps. Later, the learner must read a failure.
    askServer(listSessions, isNeeded, { failures: loading ? wakeFailures : 1 }).then(
      (answer) => {
        if (answer === undefined) {
          return;
        }
        setLoading(false);
        if (answer.ok) {
          setSessions(answer.value);
          setAlert((now) => (now?.id === null ? null : now));
        } else {
          setAlert({ id: null, message: answer.message });
        }
      },
      () => {
        setLoading(false);
        setAlert({ id: null, message: noList });
      },
    );
    return () => {
      current = false;
    };
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- Only a new age or an old answer loads the list again.
  }, [age, reloads]);

  useEffect(() => {
    // The button that the learner used is gone. A learner who moved on keeps their place.
    if (acts.current > 0 && document.activeElement === document.body) {
      heading.current?.focus();
    }
  }, [sessions]);

  /**
   * Sends one request about a session. A refusal keeps the open form and its text, and so does an
   * act on another session.
   */
  async function act(id: number, request: () => Promise<Answer<Array<Session>>>) {
    setSending(true);
    setAlert(null);
    const before = loads.current;
    try {
      const answer = await request();
      if (answer.ok) {
        acts.current += 1;
        if (loads.current === before) {
          setSessions(answer.value);
        } else {
          // The list was asked for during the act, so the answer of the act can miss a new material.
          // It is sure only about its own session.
          const mine = answer.value.filter((session) => session.id === id);
          setSessions(
            (now) => now?.flatMap((session) => (session.id === id ? mine : session)) ?? null,
          );
          setReloads((count) => count + 1);
        }
        setOpen((now) => (now?.id === id ? null : now));
        return true;
      }
      setAlert({ id, message: answer.message });
    } catch {
      setAlert({ id, message: noAnswer });
    } finally {
      setSending(false);
    }
    return false;
  }

  async function remove(id: number) {
    if (await act(id, () => deleteSession(id))) {
      onDeleted(id);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>, session: Session, now: Open) {
    event.preventDefault();
    if (now.form === 'rename') {
      void act(session.id, () => renameSession(session.id, now.text));
    } else if (sameName(now.text) === sameName(session.session_name)) {
      void remove(session.id);
    } else {
      setAlert({ id: session.id, message: notTheName });
    }
  }

  function toggle(session: Session, form: Open['form']) {
    setAlert(null);
    setOpen((now) =>
      now?.id === session.id && now.form === form
        ? null
        : { id: session.id, form, text: form === 'rename' ? session.session_name : '' },
    );
  }

  function row(session: Session) {
    const { id, session_name: name, archived } = session;
    const mine = open?.id === id ? open : null;
    const title = `session-${id}`;
    return (
      <li key={id} aria-labelledby={title}>
        <h3 id={title}>{name}</h3>
        <p className="about">
          Started on {dates.format(new Date(session.created_at))}.{' '}
          {session.complete ? 'Complete.' : stateWords[session.state]}
        </p>
        <div className="actions">
          {!archived && (
            <button className="main" type="button" disabled={busy} onClick={() => onOpen(id)}>
              Open
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={() => void act(id, () => archiveSession(id, !archived))}
          >
            {archived ? 'Bring back' : 'Archive'}
          </button>
          <button
            type="button"
            disabled={busy}
            aria-expanded={mine?.form === 'rename'}
            onClick={() => toggle(session, 'rename')}
          >
            Rename
          </button>
          <button
            className="delete"
            type="button"
            disabled={busy}
            aria-expanded={mine?.form === 'delete'}
            onClick={() => toggle(session, 'delete')}
          >
            Delete
          </button>
        </div>
        {mine !== null && (
          <form key={mine.form} onSubmit={(event) => submit(event, session, mine)}>
            {mine.form === 'delete' && (
              <p>
                Suro deletes the material, the objectives, the conversation, and your answers. You
                cannot undo this. To delete the session, type its name:{' '}
                <span className="name">{name}</span>
              </p>
            )}
            <label htmlFor={`${title}-text`}>
              {mine.form === 'rename' ? 'New name' : 'Name of the session'}
            </label>
            <input
              id={`${title}-text`}
              type="text"
              autoComplete="off"
              autoFocus
              value={mine.text}
              readOnly={busy}
              onChange={(event) => setOpen({ ...mine, text: event.target.value })}
            />
            {alert?.id === id && (
              <p className="problem" role="alert">
                {alert.message}
              </p>
            )}
            <div className="actions">
              <button
                className={mine.form === 'delete' ? 'delete' : 'main'}
                type="submit"
                disabled={busy}
              >
                {mine.form === 'rename' ? 'Save the name' : 'Delete for good'}
              </button>
              <button type="button" disabled={busy} onClick={() => toggle(session, mine.form)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </li>
    );
  }

  const current = sessions?.filter((session) => !session.archived) ?? [];
  const archived = sessions?.filter((session) => session.archived) ?? [];
  return (
    <section className="sessions" aria-labelledby="sessions-title">
      <h2 id="sessions-title" ref={heading} tabIndex={-1}>
        Your sessions
      </h2>
      {alert !== null && (open === null || alert.id !== open.id) && (
        <p className="problem" role="alert">
          {alert.message}
        </p>
      )}
      {loading && (
        <>
          <p className="visually-hidden">Suro is loading your sessions.</p>
          <Skeleton />
        </>
      )}
      {sessions !== null && current.length === 0 && (
        <p>
          {archived.length === 0
            ? 'You have no session yet. Each material that you give starts one.'
            : 'Every session is in the archive.'}
        </p>
      )}
      <ul>{current.map(row)}</ul>
      {archived.length > 0 && (
        <details>
          <summary>Archived ({archived.length})</summary>
          <ul>{archived.map(row)}</ul>
        </details>
      )}
    </section>
  );
}
