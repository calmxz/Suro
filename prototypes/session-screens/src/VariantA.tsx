// PROTOTYPE. Variant A: one conversation. Every step is a message in one thread.
// The concept states are behind a button at the top.
import { ReactNode, useState } from 'react'
import { CURRENT, OBJECTIVES, SESSION_NAME, SOURCED, TEACHING, TEACH_CONCEPT, UNSOURCED, quizFor, stateOf } from './fixture'
import { Allowance, Chip, MaterialWarning, SUGGESTION, SharedBody, SourcedFact, UnsourcedFact, countOf, useNav } from './shared'

export const nameA = 'Conversation'

const Tutor = ({ children, wide }: { children: ReactNode; wide?: boolean }) => (
  <div className={`a-msg a-tutor${wide ? ' a-wide' : ''}`}>{children}</div>
)
const Me = ({ children }: { children: ReactNode }) => <div className="a-msg a-me">{children}</div>
const Divider = ({ children }: { children: ReactNode }) => <div className="a-divider">{children}</div>

function Teach() {
  const { go } = useNav()
  const [pick, setPick] = useState<number | null>(null)
  const p = TEACHING.practice
  return (
    <>
      <Divider>Objective 2 · concept 4 of 6 · {TEACH_CONCEPT.name}</Divider>
      <Tutor>
        <small className="tag">{TEACHING.page}</small>
        {TEACHING.text.map((t) => <p key={t}>{t}</p>)}
      </Tutor>
      <Tutor>
        <small className="tag">Practice · Suro does not record this answer</small>
        <p>{p.text}</p>
        <div className="a-options">
          {p.options.map((o, i) => (
            <button key={o} className={pick === i ? 'on' : ''} onClick={() => setPick(i)}>{o}</button>
          ))}
        </div>
      </Tutor>
      {pick !== null && (
        <>
          <Me>{p.options[pick]}</Me>
          <Tutor>{p.replies[pick]}</Tutor>
        </>
      )}
      <div className="a-quick">
        <button onClick={() => go('beyond')}>Ask a question</button>
        <button>Explain it another way</button>
        <button onClick={() => go('quiz')}>I know this objective. Go to the quiz.</button>
      </div>
    </>
  )
}

function Beyond() {
  return (
    <>
      <Divider>Objective 2 · concept 4 of 6 · {TEACH_CONCEPT.name}</Divider>
      <Me>{SOURCED.question}</Me>
      <Tutor><SourcedFact /></Tutor>
      <Me>{UNSOURCED.question}</Me>
      <Tutor><UnsourcedFact /></Tutor>
      <Tutor><MaterialWarning /></Tutor>
    </>
  )
}

function Quiz({ answers, i, grouped }: { answers: string[]; i: number; grouped?: boolean }) {
  const { limit } = useNav()
  const quiz = quizFor(limit)
  return (
    <>
      <Divider>Quiz · objective 2 · {CURRENT.title}</Divider>
      <Tutor>
        This quiz has {quiz.questions.length} questions{quiz.parts > 1 ? `, and it is part 1 of 2` : ''}. A concept that is an
        idea or a procedure gets 2 questions: one to explain, one to apply. Answer in your own words.
        {grouped && ' Suro asks about one concept at a time. You can stop between concepts, and Suro keeps your answers.'}
      </Tutor>
      {quiz.questions.slice(0, i + 1).map(({ concept, question, nth }, k) => (
        <div key={question.id} className="a-pair">
          {grouped && nth === 1 && (
            <Divider>
              Concept {CURRENT.concepts.indexOf(concept) + 1} of {new Set(quiz.questions.map((x) => x.concept)).size} · {concept.name} ·{' '}
              {concept.questions.length} questions
            </Divider>
          )}
          <Tutor>
            <small className="tag">
              Question {k + 1} of {quiz.questions.length} · {concept.name} · {nth} of {concept.questions.length}: {question.type}
            </small>
            <p>{question.text}</p>
            {question.options && k === i && (
              <div className="a-options">{question.options.map((o) => <button key={o}>{o}</button>)}</div>
            )}
          </Tutor>
          {k < i && <Me>{answers[k] || '(your answer)'}</Me>}
        </div>
      ))}
      <div className="a-quick">
        <button>Ask for a different question type</button>
        <button>Come back to this concept later</button>
      </div>
    </>
  )
}

function Result() {
  const { go, screen } = useNav()
  return (
    <>
      <Divider>Quiz result · objective 2</Divider>
      <Tutor wide>
        <p><b>What your answers showed</b></p>
        <ul className="plain-list">
          {CURRENT.concepts.map((c) => (
            <li key={c.id}>
              {c.name} <Chip c={c} />
              {stateOf(c, screen) === 'gap' &&
                c.questions.filter((x) => !x.shown).map((x) => (
                  <small key={x.id} className="missing">{x.type}: {x.missing}</small>
                ))}
            </li>
          ))}
        </ul>
      </Tutor>
      <Tutor wide>
        <p><b>{SUGGESTION.title}</b></p>
        <p>{SUGGESTION.why}</p>
        <p className="muted">You have 2 more tries for each concept. You choose.</p>
        <div className="a-options">
          <button className="on" onClick={() => go('teach')}>Work on a gap now</button>
          <button onClick={() => go('complete')}>Go on to objective 3</button>
          <button onClick={() => go('paused')}>Take a break</button>
        </div>
        <small className="muted">{SUGGESTION.goOnWarning}</small>
      </Tutor>
    </>
  )
}

function Progress() {
  const { go, screen } = useNav()
  return (
    <div className="a-sheet">
      <div className="a-sheet-head">
        <b>Your concepts</b>
        <button onClick={() => go('teach')}>Close</button>
      </div>
      {OBJECTIVES.map((o) => (
        <section key={o.n}>
          <h3>
            {o.n}. {o.title} <small>{countOf(o.concepts, screen, 'explained')} of {o.concepts.length}</small>
          </h3>
          <ul className="plain-list">
            {o.concepts.map((c) => (
              <li key={c.id}>
                {c.name} <Chip c={c} />
                {stateOf(c, screen) === 'gap' && <button className="link" onClick={() => go('teach')}>Return to this</button>}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}

export const nameD = 'Conversation with a concept panel'
export const VariantD = () => <VariantA panel />

// The concept panel of variant D: the outline of variant C, on the right, and it closes.
function Panel({ onClose }: { onClose: () => void }) {
  const { go, screen } = useNav()
  return (
    <aside className="d-panel">
      <div className="a-sheet-head">
        <b>Your concepts</b>
        <button onClick={onClose}>Close</button>
      </div>
      <Allowance />
      {OBJECTIVES.map((o) => (
        <section key={o.n}>
          <h3>
            {o.n}. {o.title} <small>{countOf(o.concepts, screen, 'explained')} of {o.concepts.length}</small>
          </h3>
          {o.concepts.map((c) => (
            <div key={c.id} className="d-item">
              <span>{c.name}</span>
              <Chip c={c} />
              {stateOf(c, screen) === 'gap' && (
                <>
                  {c.questions.filter((x) => !x.shown).map((x) => <small key={x.id} className="missing">{x.type}: {x.missing}</small>)}
                  <button className="link" onClick={() => go('teach')}>Return to this</button>
                </>
              )}
            </div>
          ))}
        </section>
      ))}
    </aside>
  )
}

export function VariantA({ panel = false }: { panel?: boolean }) {
  const { screen: realScreen, go, limit } = useNav()
  const [open, setOpen] = useState(window.innerWidth > 900 || realScreen === 'progress')
  // In variant D the concept states are the panel, so that screen shows the quiz result with the panel open.
  const screen = panel && realScreen === 'progress' ? 'result' : realScreen
  const [answers, setAnswers] = useState<string[]>([])
  const [i, setI] = useState(0)
  const [draft, setDraft] = useState('')
  const total = quizFor(limit).questions.length
  const send = () => {
    if (screen !== 'quiz') return
    setAnswers([...answers, draft])
    setDraft('')
    if (i + 1 >= total) go('result')
    else setI(i + 1)
  }
  return (
    <div className={`a-shell${panel ? ' d-shell' : ''}`}>
      <header className="a-top">
        <button className="link" onClick={() => go('sessions')}>← Sessions</button>
        <b>{SESSION_NAME}</b>
        <button onClick={() => (panel ? setOpen(!open) : go('progress'))}>
          Concepts · {countOf(CURRENT.concepts, screen, 'explained')} of {CURRENT.concepts.length}
        </button>
      </header>
      {screen === 'progress' ? (
        <Progress />
      ) : (
        <div className="d-body">
        <div className="d-main">
          <div className="a-thread">
            {screen === 'teach' && <Teach />}
            {screen === 'beyond' && <Beyond />}
            {screen === 'quiz' && <Quiz answers={answers} i={i} grouped={panel} />}
            {screen === 'result' && <Result />}
            {['review', 'paused', 'complete', 'final', 'complete-final'].includes(screen) && (
              <Tutor wide><SharedBody screen={screen} /></Tutor>
            )}
          </div>
          <footer className="a-composer">
            <textarea
              rows={2}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={screen === 'quiz' ? `Your answer to question ${i + 1}` : 'Ask Suro about this concept'}
              disabled={screen === 'paused'}
            />
            <button className="primary" onClick={send} disabled={screen === 'paused'}>Send</button>
          </footer>
        </div>
        {panel && open && <Panel onClose={() => setOpen(false)} />}
        </div>
      )}
    </div>
  )
}
