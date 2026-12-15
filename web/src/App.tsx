import { useState } from 'react';
import { createGreeting } from './api.ts';
import type { Greeting } from './api.ts';

type View =
  | { name: 'start' }
  | { name: 'waiting' }
  | { name: 'answered'; greeting: Greeting }
  | { name: 'failed' };

export function App() {
  const [view, setView] = useState<View>({ name: 'start' });

  async function sayHello() {
    setView({ name: 'waiting' });
    try {
      setView({ name: 'answered', greeting: await createGreeting() });
    } catch {
      setView({ name: 'failed' });
    }
  }

  return (
    <main>
      <h1>Suro</h1>
      <button type="button" disabled={view.name === 'waiting'} onClick={() => void sayHello()}>
        Say hello
      </button>
      <div role="status">
        {view.name === 'waiting' && <p>Waiting for Suro...</p>}
        {view.name === 'answered' && (
          <p>
            {view.greeting.text}{' '}
            <time dateTime={view.greeting.created_at}>
              {new Date(view.greeting.created_at).toLocaleString()}
            </time>
          </p>
        )}
      </div>
      {view.name === 'failed' && <p role="alert">Suro did not answer. Try again.</p>}
    </main>
  );
}
