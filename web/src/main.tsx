import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App.tsx';
import { LostAnswers } from './review/LostAnswers.tsx';

const root = document.querySelector('#root');
if (root === null) {
  throw new Error('index.html has no #root element.');
}

createRoot(root).render(
  <StrictMode>
    <LostAnswers>
      <App />
    </LostAnswers>
  </StrictMode>,
);
