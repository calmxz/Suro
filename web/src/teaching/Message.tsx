import { memo } from 'react';
import type { Teaching } from '../api.ts';
import { boldParts } from './bold.ts';

export type Turn = Teaching['turns'][number];

/** The tutor's words, with its bold parts. */
export function TutorText({ text }: { text: string }) {
  return boldParts(text).map((part, index) =>
    index % 2 === 1 ? <strong key={index}>{part}</strong> : part,
  );
}

// Memo: each piece of streamed text renders the conversation again, but not the earlier turns.
export const Message = memo(function Message({ turn }: { turn: Turn }) {
  return (
    <article className={`turn ${turn.role}`} aria-label={turn.role === 'tutor' ? 'Suro' : 'You'}>
      <p>{turn.role === 'tutor' ? <TutorText text={turn.text} /> : turn.text}</p>
    </article>
  );
});
