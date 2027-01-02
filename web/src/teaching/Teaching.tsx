import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent, KeyboardEvent } from 'react';
import {
  answerAssessment,
  answerGap,
  answerQuiz,
  answerQuizOffer,
  knowObjective,
  leaveGap,
  readAssessmentAgain,
  readQuizAgain,
  startQuiz,
  takeBreak,
  workOnGap,
} from '../api.ts';
import type { PanelConcept, Teaching as TeachingView } from '../api.ts';
import type { Drafts } from '../box.ts';
import { SessionReadings } from '../review/SessionReadings.tsx';
import { Skeleton } from '../Skeleton.tsx';
import { FinalAssessment } from './Assessment.tsx';
import { ConceptPanel } from './ConceptPanel.tsx';
import { GapWork, LeaveTryAgain } from './Gap.tsx';
import { Message } from './Message.tsx';
import { WhatNext } from './Next.tsx';
import { canTryAgain, isAfterQuiz, isBetween } from './progress.ts';
import { OpenQuestion, QuizOffer, QuizResults, QuizStart, Results } from './Quiz.tsx';
import { ReadAgain } from './ReadAgain.tsx';
import { useTeaching } from './useTeaching.ts';
import '../base.css';
import './teaching.css';

// The server's limit and messages. The server is the real check: this one only answers fast.
// The limit counts code points, as the server does.
const messageLimit = 5000;
const emptyMessage = 'The message is empty. Write a message first.';
const tooLongMessage = 'This message is longer than 5,000 characters. Write a shorter message.';
// From this width on, the panel is a column beside the conversation, and it starts open.
// Below it, the panel starts closed, and it slides over the conversation. 48rem is 768 px.
// The panel opens or closes when the width crosses this line.
const wide = '(min-width: 48rem)';
// A finger is the main pointer, as on a phone. Its keyboard has no Shift+Enter for a new line. A
// laptop with a touch screen has a mouse or a touchpad as the main pointer. A tablet counts as a
// phone, also with a keyboard attached, because the browser does not tell of the keyboard.
const touch = '(pointer: coarse)';

// One empty list, so that the panel keeps the same props while the teaching loads.
const noObjectives: TeachingView['objectives'] = [];

/** On a computer, Enter sends, as a click on "Send" does, and Shift+Enter makes a new line. */
function sendOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
  // Enter can also end a word that a keyboard for another language composes. Safari ends the word
  // before it reports the key, and then only the key code 229 shows this.
  const isComposing = event.nativeEvent.isComposing || event.keyCode === 229;
  // On a Mac, Option+Enter makes a new line too.
  const isNewLine = event.shiftKey || event.altKey || window.matchMedia(touch).matches;
  if (event.key !== 'Enter' || isComposing || isNewLine) {
    return;
  }
  event.preventDefault();
  // A key that stays down repeats. It must not send a refused message again.
  if (!event.repeat) {
    event.currentTarget.form?.requestSubmit();
  }
}

/** The conversation with the tutor on each objective in turn, with the concept panel. */
export function Teaching({
  materialId,
  start,
  drafts,
  notice,
  lost,
  onLost,
  onSessions,
  onReview,
}: {
  materialId: number;
  start: boolean;
  drafts: Drafts;
  /** What Suro says about the material that the learner gave again. */
  notice: string | null;
  /** What Suro says about an answer on a reading that failed after the learner left. */
  lost: string | null;
  onLost: (id: number, words: string | null) => void;
  onSessions: () => void;
  /** Back to the objectives, which stay open to a change until the teaching has started. */
  onReview: () => void;
}) {
  const [isWide, setWide] = useState(() => window.matchMedia(wide).matches);
  const [panelOpen, setPanelOpen] = useState(isWide);
  const log = useRef<HTMLDivElement>(null);
  const {
    teaching,
    pending,
    unsavedMessage,
    busy,
    alert,
    setAlert,
    text,
    setText,
    reply,
    ask,
    replyAgain,
    replyAssessment,
    replyCheck,
    act,
  } = useTeaching(materialId, start, drafts);
  const turns = teaching?.turns ?? [];
  const state = teaching?.state;
  const quiz = teaching?.quiz ?? null;
  const question = quiz?.question ?? null;
  const gap = teaching?.gap ?? null;
  const assessment = teaching?.assessment ?? null;
  const assessed = assessment?.question ?? null;
  // The results of the final assessment take the place of those of the quizzes.
  const afterQuiz = isAfterQuiz(teaching);
  const isAssessed = assessment?.started === true;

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
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [turns.length, pending, state, quiz?.reading, assessment?.results.length]);

  /** The box holds a text that Suro takes. Otherwise it says why not. */
  function canSend(): boolean {
    if (busy) {
      return false;
    }
    if (text.trim() === '') {
      setAlert(emptyMessage);
      return false;
    }
    if (Array.from(text).length > messageLimit) {
      setAlert(tooLongMessage);
      return false;
    }
    return true;
  }

  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSend()) {
      return;
    }
    if (question !== null) {
      const questionId = question.id;
      void act((id) => answerQuiz(materialId, id, questionId, text), text);
    } else if (assessed !== null) {
      const questionId = assessed.id;
      void act((id) => answerAssessment(materialId, id, questionId, text), text);
    } else if (gap !== null && gap.question_id !== null) {
      const questionId = gap.question_id;
      void act((id) => answerGap(materialId, id, questionId, text), text);
    } else {
      void reply(text, gap?.concept_id);
    }
  }

  // The panel keeps the same callback while a reply streams: the view does not change then.
  // On a narrow screen, the panel covers what the learner starts, so it closes.
  const workOn = useCallback(
    ({ id, can_try_again: isAgain }: PanelConcept) => {
      setPanelOpen((open) => open && isWide);
      void (isAgain ? replyAgain(id) : act(() => workOnGap(materialId, id)));
    },
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- Both, with no text, need only the view.
    [materialId, teaching, isWide],
  );
  const checkOn = useCallback(
    ({ id }: PanelConcept) => {
      setPanelOpen((open) => open && isWide);
      void replyCheck(id);
    },
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- As above.
    [materialId, teaching, isWide],
  );
  // The box is the answer of a quiz question, of one of the final assessment, or of a try, a side
  // question, what is unclear, or a message.
  const answering = question !== null || assessed !== null || state === 'gap_question';
  const askingUnclear = state === 'gap_unclear';
  // The question of a try that has no answer yet: only here, the learner can ask something first.
  const tryId = gap?.answered === false ? gap.question_id : null;
  const sendMeaning =
    tryId !== null
      ? '“Send” counts as your answer. “Ask Suro first” uses no try.'
      : question !== null || assessed !== null
        ? 'Everything that you send here counts as your answer.'
        : null;
  // A side question and its reply move the open question up in the conversation.
  const lastTurn = turns.at(-1);
  const isQuestionLast =
    pending === null && lastTurn?.role === 'tutor' && lastTurn.text.endsWith(gap?.question ?? '');

  return (
    <div className="teaching">
      <header className="teaching-top">
        <h1>Suro</h1>
        <button type="button" onClick={onSessions}>
          Your sessions
        </button>
        <button
          type="button"
          aria-expanded={panelOpen}
          aria-controls="concept-panel"
          onClick={() => setPanelOpen((open) => !open)}
        >
          Concepts
        </button>
        {teaching !== null && teaching.late_readings !== null && (
          <SessionReadings
            materialId={materialId}
            teaching={teaching}
            busy={busy}
            drafts={drafts}
            lost={lost}
            onLost={onLost}
          />
        )}
      </header>
      {lost !== null && (
        <p className="next notice problem lost" role="alert">
          {lost}
        </p>
      )}
      {notice !== null && (
        <p className="next notice" role="status">
          {notice}
        </p>
      )}
      <div className="teaching-body">
        <main className="conversation" inert={!isWide && panelOpen}>
          <div className="log" role="log" aria-label="Conversation" ref={log}>
            {teaching === null && alert === null && (
              <>
                <p className="visually-hidden">Suro is opening your session.</p>
                <Skeleton />
              </>
            )}
            {turns.map((turn, index) => (
              <Message key={index} turn={turn} />
            ))}
            {unsavedMessage !== null && (
              <Message turn={{ role: 'learner', text: unsavedMessage }} />
            )}
            {pending !== null && pending.text !== '' && (
              <Message turn={{ role: 'tutor', text: pending.text }} />
            )}
            {pending !== null && pending.text === '' && <p className="writing">Suro is writing.</p>}
            {afterQuiz && !isAssessed && quiz !== null && pending === null && (
              <QuizResults
                quiz={quiz}
                busy={busy}
                onReadAgain={() => void act(() => readQuizAgain(materialId))}
              />
            )}
            {assessment !== null && assessment.results.length > 0 && pending === null && (
              <Results results={assessment.results} />
            )}
            {afterQuiz && isAssessed && quiz !== null && pending === null && (
              <ReadAgain
                quiz={quiz}
                busy={busy}
                onReadAgain={() => void act(() => readQuizAgain(materialId))}
              />
            )}
          </div>
          {teaching !== null && assessment !== null && pending === null && gap === null && (
            <FinalAssessment
              teaching={teaching}
              assessment={assessment}
              busy={busy}
              onStart={() => void replyAssessment()}
              onReadAgain={() => void act(() => readAssessmentAgain(materialId))}
              onWork={workOn}
            />
          )}
          {teaching !== null && teaching.next !== null && pending === null && (
            <WhatNext
              teaching={teaching}
              next={teaching.next}
              busy={busy}
              onWork={workOn}
              onGoOn={() => void reply(null)}
              onKnow={(objectiveId) => void act(() => knowObjective(materialId, objectiveId))}
              onBreak={() => void act(() => takeBreak(materialId))}
            />
          )}
          {gap !== null && state !== undefined && (
            <GapWork
              state={state}
              gap={gap}
              showQuestion={!isQuestionLast}
              busy={busy}
              onExplain={() => void reply(null, gap.concept_id)}
              onReadAgain={() => void act(() => readQuizAgain(materialId))}
              onTryAgain={() => void replyAgain(gap.concept_id)}
              onLater={() => void act(() => leaveGap(materialId))}
            />
          )}
          {teaching !== null && teaching.try_again_on !== null && (
            <LeaveTryAgain
              concept={teaching.try_again_on}
              busy={busy}
              onLater={() => void act(() => leaveGap(materialId))}
            />
          )}
          {state === 'not_started' && !busy && (
            <p className="next">
              <button type="button" onClick={() => void reply(null)}>
                Start learning
              </button>{' '}
              <button type="button" onClick={onReview}>
                Back to the objectives
              </button>
            </p>
          )}
          {state === 'offer_open' && (
            <QuizOffer
              busy={busy}
              onAnswer={(accept) => void act(() => answerQuizOffer(materialId, accept))}
            />
          )}
          {state === 'ended' && !isBetween(teaching) && (
            <QuizStart
              busy={busy}
              waits={teaching !== null && canTryAgain(teaching)}
              onStart={() => void act(() => startQuiz(materialId))}
            />
          )}
          {question !== null && <OpenQuestion question={question} />}
          {alert !== null && (
            <p className="next problem" role="alert">
              {alert}
            </p>
          )}
          {(state === 'teaching' ||
            state === 'offer_open' ||
            state === 'ended' ||
            question !== null ||
            assessed !== null ||
            askingUnclear ||
            tryId !== null) && (
            <form className="composer" onSubmit={send}>
              {sendMeaning !== null && <p id="send-meaning">{sendMeaning}</p>}
              <label htmlFor="message" className="visually-hidden">
                {answering
                  ? 'Your answer'
                  : askingUnclear
                    ? 'What is unclear to you'
                    : 'Your message'}
              </label>
              <textarea
                id="message"
                rows={3}
                value={text}
                readOnly={busy}
                aria-describedby={sendMeaning === null ? undefined : 'send-meaning'}
                onChange={(event) => setText(event.target.value)}
                onKeyDown={sendOnEnter}
              />
              <div className="composer-buttons">
                <button type="submit" disabled={busy}>
                  Send
                </button>
                {tryId !== null && (
                  <button
                    type="button"
                    // Not disabled, which would take the focus of the keyboard away.
                    aria-disabled={busy}
                    onClick={() => {
                      if (canSend()) {
                        void ask(text, tryId);
                      }
                    }}
                  >
                    Ask Suro first
                  </button>
                )}
              </div>
            </form>
          )}
        </main>
        <ConceptPanel
          id="concept-panel"
          open={panelOpen}
          objectives={teaching?.objectives ?? noObjectives}
          inWork={gap?.concept_id ?? null}
          assessing={assessment?.running === true ? assessment.objective : null}
          busy={busy}
          onWork={workOn}
          onCheck={checkOn}
        />
      </div>
    </div>
  );
}
