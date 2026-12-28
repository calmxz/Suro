import { useEffect, useEffectEvent, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  askEvery,
  askFailures,
  continueMaterial,
  getMaterial,
  getTeaching,
  givePdf,
  givePhotos,
  giveText,
  noAnswer,
  splitAgain,
  wakeFailures,
  whenAwake,
} from './api.ts';
import type { Answer, Material } from './api.ts';
import type { Drafts } from './box.ts';
import { isPdfName, problemOfChoice } from './photos/chosen.ts';
import { isPhotoName, photoTypes } from './photos/photo.ts';
import { PhotoList } from './photos/PhotoList.tsx';
import { usePhotos } from './photos/usePhotos.ts';
import { Review } from './review/Review.tsx';
import { Skeleton } from './Skeleton.tsx';
import { Sessions } from './sessions/Sessions.tsx';
import { Teaching } from './teaching/Teaching.tsx';
import { pageNames, UnreadablePages } from './UnreadablePages.tsx';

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
const notAFileName =
  'Suro cannot open this type of file. Choose a PDF, or JPG, PNG, or WebP photos, or paste the text.';
const notTaken = 'Suro did not take the material that you gave.';
const lostMaterial =
  'Suro did not answer about the material that you gave. Look for it in your sessions, or give it again.';
const givenBefore = 'You gave Suro this material before. This is your session on it.';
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
  if (!isPdfName(file.name)) {
    return notAFileName;
  }
  return file.size > sizeLimit ? tooLargeFile : null;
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
  const photos = usePhotos();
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
  const [fileProblem, setFileProblem] = useState<string | null>(null);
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

  const emptyForm = useEffectEvent(() => {
    setText('');
    clearFile();
    photos.clear();
  });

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
            emptyForm();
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

  /** One PDF stays in the box. Photos go to their own list, and the box is free for more. */
  async function onFiles(files: Array<File>) {
    if (files.length === 0) {
      onEdit();
      return;
    }
    const problem = problemOfChoice(files, photos.list.length > 0);
    setFileProblem(problem);
    if (problem !== null) {
      clearFile();
      return;
    }
    onEdit();
    if (files.some((file) => isPhotoName(file.name))) {
      clearFile();
      // A text stays until a photo takes its place.
      if (await photos.add(files)) {
        setText('');
      }
    } else {
      setText('');
      photos.clear();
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
    setFileProblem(null);
    photos.clearProblem();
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
      const answer = await (photos.list.length > 0
        ? givePhotos(photos.list.map((photo) => photo.data))
        : file === null
          ? giveText(text)
          : givePdf(file));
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
          Give Suro one PDF, up to 20 photos of pages, or the text of your material. A PDF or a text
          can be up to 25 MB. Suro does not read handwriting.
        </p>
        <label>
          Upload a file or photos (PDF, JPG, PNG, or WebP){' '}
          <input
            ref={fileInput}
            type="file"
            disabled={busy || photos.preparing}
            name="pdf"
            multiple
            accept={['.pdf', ...photoTypes].join(',')}
            onChange={(event) => void onFiles([...(event.target.files ?? [])])}
          />
        </label>
        {fileProblem !== null && <p role="alert">{fileProblem}</p>}
        {photos.problem !== null && <p role="alert">{photos.problem}</p>}
        {photos.list.length > 0 && (
          <PhotoList
            photos={photos}
            disabled={busy}
            onChange={() => {
              onEdit();
              setFileProblem(null);
            }}
          />
        )}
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
              photos.clear();
              setFileProblem(null);
              onEdit();
            }}
          />
        </label>
        <p id="word-count">
          {words} {words === 1 ? 'word' : 'words'}
        </p>
        <button type="submit" disabled={busy || photos.preparing}>
          Give Suro this material
        </button>
      </form>
      {/* Not atomic, so that a screen reader reads only the text that changed. */}
      <div role="status" aria-atomic="false">
        {notice !== null && <p>{notice}</p>}
        {photos.preparing && <p>Your browser is checking the photos.</p>}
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
          Suro could not read any page of this material, so it cannot teach it. It can have broken
          characters or empty pages. Give another file, clearer photos, or another text.
        </p>
      )}
      {view.name === 'unreadable_pages' && (
        <UnreadablePages
          material={view.material}
          message={view.message}
          onContinue={(useAsPictures) =>
            void goOn(view, (id) => continueMaterial(id, useAsPictures))
          }
        />
      )}
      {view.name === 'refused' && <p role="alert">{view.message}</p>}
      {view.name === 'unreachable' && <p role="alert">{noAnswer}</p>}
      {view.name === 'ready' && (
        <>
          {view.message !== undefined && <p role="alert">{view.message}</p>}
          {view.material.unreadable_pages.length > 0 && (
            <p>
              Suro could not read{' '}
              {pageNames(view.material.unreadable_pages.map((page) => page.number))}. It does not
              teach or check{' '}
              {view.material.unreadable_pages.length === 1 ? 'that page' : 'those pages'}.
            </p>
          )}
          {view.material.unchecked_pages.length > 0 && (
            <p>
              Suro read {pageNames(view.material.unchecked_pages)} only as{' '}
              {view.material.unchecked_pages.length === 1 ? 'a picture' : 'pictures'}, and could not
              check its reading against a text. Compare what it says about{' '}
              {view.material.unchecked_pages.length === 1 ? 'that page' : 'those pages'} with your
              material.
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
