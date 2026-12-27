import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  askEvery,
  askFailures,
  continueMaterial,
  getMaterial,
  getTeaching,
  givePdf,
  giveText,
  noAnswer,
  splitAgain,
  wakeFailures,
  whenAwake,
} from './api.ts';
import type { Answer, Material, UnreadablePage } from './api.ts';
import type { Drafts } from './box.ts';
import { Review } from './review/Review.tsx';
import { Skeleton } from './Skeleton.tsx';
import { Sessions } from './sessions/Sessions.tsx';
import { Teaching } from './teaching/Teaching.tsx';

/** What Suro does with a material that it reads, and whether that can take minutes. */
type Progress = Pick<Material, 'activity' | 'is_long'>;

type View =
  | { name: 'start' }
  // With progress, Suro goes on with an open material. Without it, the learner gives a new one.
  | { name: 'sending'; progress?: Progress }
  // Opening is true until Suro says where a session is that the learner had before. A new
  // material has no progress until Suro says it.
  | { name: 'reading'; id: number; wait: number; opening?: boolean; progress?: Progress }
  // Giving is true while the learner gives another material. The message is why Suro refused it.
  | { name: 'ready'; material: Material; giving?: boolean; message?: string }
  | { name: 'failed' }
  | { name: 'too_long' }
  | { name: 'unreadable' }
  // The message is the server's refusal of a continue.
  | { name: 'unreadable_pages'; material: Material; message?: string }
  // The pages are read, but the split did not end.
  | { name: 'split_refused'; material: Material; message?: string }
  | { name: 'refused'; message: string }
  | { name: 'unreachable' }
  // Start is true when the learner asked to start the teaching on this page.
  | { name: 'teaching'; id: number; start: boolean };

// The server's limit and messages. The server is the real check: this one only answers fast.
const sizeLimit = 25 * 1024 * 1024;
const tooLargeFile = 'This file is larger than 25 MB. Choose a file of 25 MB or less.';
const tooLongText = 'This text is larger than 25 MB. Paste a shorter text.';
const notAPdfName =
  'The name of this file does not end in .pdf. Choose a PDF file, or paste the text.';
const notTaken = 'Suro did not take the material that you gave.';
const lostMaterial =
  'Suro did not answer about the material that you gave. Look for it in your sessions, or give it again.';
const givenBefore = 'You gave Suro this material before. This is your session on it.';
const reasons: Record<UnreadablePage['reason'], string> = {
  picture: 'a picture with no text that Suro can read, such as a scan, a photo, or a drawing',
  broken_text: 'text that Suro cannot read',
};

const activities: Record<NonNullable<Progress['activity']>, string> = {
  checking_pages: 'Suro is checking the pages.',
  writing_objectives: 'Suro is writing the objectives.',
};

function countWords(text: string): number {
  return text.split(/\s+/).filter((word) => word !== '').length;
}

/** The problem of a file or a text. The server checks the content: this only answers fast. */
function problemOf(file: File | null, text: string): string | null {
  if (file === null) {
    return new TextEncoder().encode(text).length > sizeLimit ? tooLongText : null;
  }
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    return notAPdfName;
  }
  return file.size > sizeLimit ? tooLargeFile : null;
}

/** "page 2", "pages 2 and 5", or "pages 2, 3, and 5". */
function pageNames(pages: Array<UnreadablePage>): string {
  const numbers = new Intl.ListFormat('en').format(pages.map((page) => String(page.number)));
  return `${pages.length === 1 ? 'page' : 'pages'} ${numbers}`;
}

/** The material in the address, or 0. A reload finds it again. */
function addressed(): number {
  return Number(new URLSearchParams(window.location.search).get('material'));
}

function firstView(): View {
  const id = addressed();
  return id > 0 ? { name: 'reading', id, wait: 0, opening: true } : { name: 'start' };
}

function viewOf(answer: Answer<Material>): View {
  if (!answer.ok) {
    return { name: 'refused', message: answer.message };
  }
  const material = answer.value;
  if (material.state === 'reading') {
    return { name: 'reading', id: material.id, wait: askEvery, progress: material };
  }
  if (material.state === 'too_long' || material.state === 'unreadable') {
    return { name: material.state };
  }
  if (material.state === 'unreadable_pages') {
    return { name: 'unreadable_pages', material };
  }
  if (material.state === 'refused') {
    return { name: 'split_refused', material };
  }
  return material.state === 'ready' ? { name: 'ready', material } : { name: 'failed' };
}

/** The view after a status request. A teaching that started opens again, also after a reload. */
async function afterReading(answer: Answer<Material>): Promise<View> {
  const next = viewOf(answer);
  if (next.name !== 'ready') {
    return next;
  }
  const teaching = await getTeaching(next.material.id);
  // A reply that Suro still writes can be the first one.
  return teaching.ok && (teaching.value.state !== 'not_started' || teaching.value.writing)
    ? { name: 'teaching', id: next.material.id, start: false }
    : next;
}

export function App() {
  const [view, setView] = useState<View>(firstView);
  const [text, setText] = useState('');
  // What Suro says about the material that the learner gave, also on the screens after it.
  const [notice, setNotice] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  // The material that the form holds, with its session once Suro has taken it. Each edit makes a
  // new object, so a late answer about the old one does not mark what the learner typed after it.
  const inForm = useRef<{ session: number | null }>({ session: null });
  // The view on the screen now, for an answer that comes late.
  const latest = useRef(view);
  // It changes when the list of sessions is out of date.
  const [listAge, setListAge] = useState(0);
  // The session that the learner asked to delete after a split that did not end. Each click on
  // "Delete" makes a new object. It is not in the view, because an older view can come back.
  const [toDelete, setToDelete] = useState<{ id: number } | null>(null);
  // What the learner typed in each session. A session loses its screen when they leave it.
  const [drafts] = useState<Drafts>(() => new Map());
  const words = countWords(text);
  const giving = view.name === 'ready' && view.giving === true;
  const busy = view.name === 'sending' || view.name === 'reading' || giving;
  const progress = view.name === 'sending' || view.name === 'reading' ? view.progress : undefined;
  // A session is open. Otherwise the page shows the list of sessions.
  const isOpen =
    view.name === 'reading' ||
    view.name === 'ready' ||
    view.name === 'unreadable_pages' ||
    (view.name === 'sending' && view.progress !== undefined);

  useEffect(() => {
    latest.current = view;
  }, [view]);

  useEffect(() => {
    if (view.name !== 'reading') {
      return undefined;
    }
    // The learner can go to the list of sessions during a request. Its answer then changes nothing.
    let left = false;
    const timer = setTimeout(() => {
      whenAwake(
        async () => afterReading(await getMaterial(view.id)),
        () => !left,
        view.opening === true ? wakeFailures : askFailures,
      ).then(
        (next) => {
          if (left) {
            return;
          }
          // The form keeps the material until Suro has read it, so a failure needs no new paste.
          const isRead = next.name === 'ready' || next.name === 'teaching';
          if (isRead && inForm.current.session === view.id) {
            setText('');
            clearFile();
          }
          setView(next);
        },
        () => !left && setView({ name: 'unreachable' }),
      );
    }, view.wait);
    return () => {
      left = true;
      clearTimeout(timer);
    };
  }, [view]);

  function clearFile() {
    if (fileInput.current !== null) {
      fileInput.current.value = '';
    }
  }

  function onEdit() {
    inForm.current = { session: null };
  }

  function openSession(id: number, opening = true) {
    window.history.replaceState(null, '', `?material=${id}`);
    setNotice(null);
    setView({ name: 'reading', id, wait: 0, opening });
  }

  function showSessions() {
    window.history.replaceState(null, '', window.location.pathname);
    setNotice(null);
    setView({ name: 'start' });
  }

  /** A deleted session leaves no message about it, and no address that a reload opens. */
  function onDeleted(id: number) {
    if (addressed() !== id) {
      return;
    }
    window.history.replaceState(null, '', window.location.pathname);
    // The learner can have given the next material already. What the screen says is then about it.
    if (['failed', 'split_refused', 'too_long', 'unreadable'].includes(latest.current.name)) {
      showSessions();
    }
  }

  /** Starts the next step of a material that waits for the learner on this view. */
  async function goOn(
    waiting: Extract<View, { name: 'unreadable_pages' | 'split_refused' }>,
    request: (id: number) => Promise<Answer<unknown>>,
  ) {
    const { material } = waiting;
    const progress: Progress = {
      activity: waiting.name === 'split_refused' ? 'writing_objectives' : 'checking_pages',
      is_long: material.is_long,
    };
    setView({ name: 'sending', progress });
    try {
      const answer = await request(material.id);
      if (answer.ok) {
        setView({ name: 'reading', id: material.id, wait: 0, progress });
        return;
      }
      // Suro can have taken an earlier request whose answer was lost: ask where the material is.
      const now = await getMaterial(material.id);
      setView(
        now.ok && now.value.state !== material.state
          ? viewOf(now)
          : { ...waiting, message: answer.message },
      );
    } catch {
      setView({ ...waiting, message: noAnswer });
    }
  }

  /**
   * Gives Suro the material of the form. From the review, the learner can go to the teaching, to
   * the list, or to another session during the request, and give one more material there. So the
   * answer moves the screen only when the screen still shows the view of this request.
   */
  async function give(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const entry = new FormData(event.currentTarget).get('pdf');
    const file = typeof entry !== 'string' && entry !== null && entry.size > 0 ? entry : null;
    // What waits for the learner stays, with the problem beside it: a list of pages, a split
    // that did not end, or the review. The review also stays on the screen while the request
    // runs, with its typed text.
    const before = view;
    const refuse = (message: string, otherwise: View) => {
      if (before.name === 'ready') {
        setView({ ...before, giving: false, message });
      } else {
        const waits = before.name === 'unreadable_pages' || before.name === 'split_refused';
        setView(waits ? { ...before, message } : otherwise);
      }
    };
    setNotice(null);
    const problem = problemOf(file, text);
    if (problem !== null) {
      refuse(problem, { name: 'refused', message: problem });
      return;
    }
    const sent: View =
      before.name === 'ready'
        ? { name: 'ready', material: before.material, giving: true }
        : { name: 'sending' };
    setView(sent);
    const sentForm = inForm.current;
    try {
      const answer = file === null ? await giveText(text) : await givePdf(file);
      const hasLeft = latest.current !== sent;
      if (answer.ok) {
        sentForm.session = answer.value.id;
      }
      if (answer.ok && hasLeft) {
        setListAge((age) => age + 1);
      } else if (answer.ok) {
        openSession(answer.value.id, answer.value.given_before);
        setNotice(answer.value.given_before ? givenBefore : null);
      } else if (hasLeft) {
        setNotice(`${notTaken} ${answer.message}`);
      } else {
        refuse(answer.message, { name: 'refused', message: answer.message });
      }
    } catch {
      if (latest.current === sent) {
        refuse(noAnswer, { name: 'unreachable' });
      } else {
        // Suro can have taken the material.
        setListAge((age) => age + 1);
        setNotice(lostMaterial);
      }
    }
  }

  if (view.name === 'teaching') {
    return (
      <Teaching
        materialId={view.id}
        start={view.start}
        drafts={drafts}
        notice={notice}
        onSessions={showSessions}
        onReview={() => setView({ name: 'reading', id: view.id, wait: 0, opening: true })}
      />
    );
  }

  return (
    <main>
      <h1>Suro</h1>
      {isOpen && view.name !== 'sending' && !giving && (
        <button type="button" onClick={showSessions}>
          Your sessions
        </button>
      )}
      <form onSubmit={(event) => void give(event)}>
        <p>
          Give Suro one PDF, or paste the text of your material. A PDF or a text can be up to 25 MB.
          Suro does not read handwriting.
        </p>
        <label>
          PDF file{' '}
          <input
            ref={fileInput}
            type="file"
            disabled={busy}
            name="pdf"
            accept="application/pdf,.pdf"
            onChange={() => {
              setText('');
              onEdit();
            }}
          />
        </label>
        <label>
          Or paste the text{' '}
          <textarea
            name="text"
            rows={8}
            aria-describedby="word-count"
            value={text}
            disabled={busy}
            onChange={(event) => {
              // One material at a time: a text replaces the chosen file.
              setText(event.target.value);
              clearFile();
              onEdit();
            }}
          />
        </label>
        <p id="word-count">
          {words} {words === 1 ? 'word' : 'words'}
        </p>
        <button type="submit" disabled={busy}>
          Give Suro this material
        </button>
      </form>
      {/* Not atomic, so that a screen reader reads only the text that changed. */}
      <div role="status" aria-atomic="false">
        {notice !== null && <p>{notice}</p>}
        {busy && (
          <p>
            {view.name === 'reading' && view.opening === true
              ? 'Suro is opening your session.'
              : progress?.activity
                ? activities[progress.activity]
                : 'Suro is receiving your material.'}
          </p>
        )}
        {progress?.is_long === true && <p>This can take a few minutes.</p>}
        {view.name === 'ready' && !giving && <p>Suro has read your material.</p>}
      </div>
      {view.name === 'reading' && view.opening === true && <Skeleton />}
      {view.name === 'failed' && (
        <p role="alert">
          Suro could not finish reading this material. The problem is on Suro&apos;s side. You can
          give the material again.
        </p>
      )}
      {view.name === 'split_refused' && (
        <section aria-labelledby="split-refused">
          <h2 id="split-refused">Suro could not prepare this material</h2>
          <p>
            Suro read the pages, but it could not split them into objectives. That is no fault of
            yours, and it does not mean that something is wrong with the material. You can try again
            now or on another day.
          </p>
          <button type="button" onClick={() => void goOn(view, splitAgain)}>
            Try again
          </button>{' '}
          <button type="button" onClick={() => setToDelete({ id: view.material.id })}>
            Delete
          </button>
          {view.message !== undefined && <p role="alert">{view.message}</p>}
        </section>
      )}
      {view.name === 'too_long' && (
        <p role="alert">This material is too long for Suro. Give a shorter part of it.</p>
      )}
      {view.name === 'unreadable' && (
        <p role="alert">
          Suro could not read any page of this material, so it cannot teach it. Suro cannot read
          scans yet, or text with broken characters. Give a clearer PDF with real text, or paste the
          text of the material.
        </p>
      )}
      {view.name === 'unreadable_pages' && (
        <section aria-labelledby="unreadable-pages">
          <h2 id="unreadable-pages">Suro could not read some pages</h2>
          <ul>
            {view.material.unreadable_pages.map((page) => (
              <li key={page.number}>
                Page {page.number}: {reasons[page.reason]}.
              </li>
            ))}
          </ul>
          <p>
            Suro cannot read scans yet, or text with broken characters. You can give a corrected
            file, or paste a corrected text of the whole material, in the form above. Or you can
            continue without these pages: Suro then does not teach or check them.
          </p>
          <button type="button" onClick={() => void goOn(view, continueMaterial)}>
            Continue without these pages
          </button>
          {view.message !== undefined && <p role="alert">{view.message}</p>}
        </section>
      )}
      {view.name === 'refused' && <p role="alert">{view.message}</p>}
      {view.name === 'unreachable' && <p role="alert">{noAnswer}</p>}
      {view.name === 'ready' && (
        <>
          {view.message !== undefined && <p role="alert">{view.message}</p>}
          {view.material.unreadable_pages.length > 0 && (
            <p>
              Suro could not read {pageNames(view.material.unreadable_pages)}. It does not teach or
              check {view.material.unreadable_pages.length === 1 ? 'that page' : 'those pages'}.
            </p>
          )}
          <Review
            key={view.material.id}
            first={view.material}
            drafts={drafts}
            onStart={() => setView({ name: 'teaching', id: view.material.id, start: true })}
            onStarted={() =>
              // The answer can come after the learner left this review.
              setView((now) =>
                now.name === 'ready' && now.material.id === view.material.id
                  ? { name: 'teaching', id: now.material.id, start: false }
                  : now,
              )
            }
          />
        </>
      )}
      {!isOpen && (
        <Sessions
          age={listAge}
          disabled={busy}
          onOpen={(id) => openSession(id)}
          onDeleted={onDeleted}
          toDelete={toDelete}
        />
      )}
    </main>
  );
}
