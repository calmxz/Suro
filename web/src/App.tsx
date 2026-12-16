import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { getMaterial, givePdf, giveText } from './api.ts';
import type { Answer, Material } from './api.ts';

type View =
  | { name: 'start' }
  | { name: 'sending' }
  | { name: 'reading'; id: number; wait: number }
  | { name: 'ready'; material: Material }
  | { name: 'failed' }
  | { name: 'refused'; message: string }
  | { name: 'unreachable' };

const pollEvery = 2000;

function firstView(): View {
  // The address holds the material, so a reload finds it again.
  const id = Number(new URLSearchParams(window.location.search).get('material'));
  return id > 0 ? { name: 'reading', id, wait: 0 } : { name: 'start' };
}

function viewOf(answer: Answer<Material>): View {
  if (!answer.ok) {
    return { name: 'refused', message: answer.message };
  }
  const material = answer.value;
  if (material.state === 'reading') {
    return { name: 'reading', id: material.id, wait: pollEvery };
  }
  return material.state === 'ready' ? { name: 'ready', material } : { name: 'failed' };
}

export function App() {
  const [view, setView] = useState<View>(firstView);
  const busy = view.name === 'sending' || view.name === 'reading';

  useEffect(() => {
    if (view.name !== 'reading') {
      return undefined;
    }
    const timer = setTimeout(() => {
      getMaterial(view.id).then(
        (answer) => setView(viewOf(answer)),
        () => setView({ name: 'unreachable' }),
      );
    }, view.wait);
    return () => clearTimeout(timer);
  }, [view]);

  async function give(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = form.get('pdf');
    setView({ name: 'sending' });
    try {
      const answer =
        typeof file !== 'string' && file !== null && file.size > 0
          ? await givePdf(file)
          : await giveText(String(form.get('text') ?? ''));
      if (answer.ok) {
        window.history.replaceState(null, '', `?material=${answer.value.id}`);
        setView({ name: 'reading', id: answer.value.id, wait: 0 });
      } else {
        setView({ name: 'refused', message: answer.message });
      }
    } catch {
      setView({ name: 'unreachable' });
    }
  }

  return (
    <main>
      <h1>Suro</h1>
      <form onSubmit={(event) => void give(event)}>
        <p>
          Give Suro one PDF, or paste the text of your material. A PDF or a text can be up to 25 MB.
          Suro does not read handwriting.
        </p>
        <label>
          PDF file <input type="file" name="pdf" accept="application/pdf,.pdf" />
        </label>
        <label>
          Or paste the text <textarea name="text" rows={8} />
        </label>
        <button type="submit" disabled={busy}>
          Give Suro this material
        </button>
      </form>
      <div role="status">
        {busy && <p>Suro is reading your material. This can take a few minutes.</p>}
        {view.name === 'ready' && <p>Suro has read your material.</p>}
      </div>
      {view.name === 'failed' && (
        <p role="alert">
          Suro could not finish reading this material. The problem is on Suro&apos;s side. You can
          give the material again.
        </p>
      )}
      {view.name === 'refused' && <p role="alert">{view.message}</p>}
      {view.name === 'unreachable' && <p role="alert">Suro did not answer. Try again.</p>}
      {view.name === 'ready' && (
        <section aria-labelledby="session-name">
          <h2 id="session-name">{view.material.session_name}</h2>
          <ol>
            {view.material.objectives.map((objective, index) => (
              <li key={index}>
                <h3>{objective.title}</h3>
                <ol>
                  {objective.concepts.map((concept, position) => (
                    <li key={position}>{concept.name}</li>
                  ))}
                </ol>
              </li>
            ))}
          </ol>
        </section>
      )}
    </main>
  );
}
