// PROTOTYPE. Variant B: one step at a time. Each step fills the screen.
// A row of marks at the top shows the concepts of the objective. No conversation history is in view.
import { useState } from 'react'
import { CURRENT, OBJECTIVES, SESSION_NAME, SOURCED, TEACHING, TEACH_CONCEPT, UNSOURCED, quizFor, stateOf } from './fixture'
import { Chip, MaterialWarning, SUGGESTION, SharedBody, SourcedFact, UnsourcedFact, countOf, useNav } from './shared'

export const nameB = 'One step at a time'

function Marks() {
  const { screen, go } = useNav()
  return (
    <button className="b-marks" onClick={() => go('progress')} aria-label="See the concepts">
      {CURRENT.concepts.map((c) => (
        <i key={c.id} className={`mark mark-${stateOf(c, screen)}${c === TEACH_CONCEPT && screen === 'teach' ? ' mark-now' : ''}`} />
      ))}
    </button>
  )
}

function Teach() {
  const { go } = useNav()
  const [step, setStep] = useState(0)
  const [pick, setPick] = useState<number | null>(null)
  const p = TEACHING.practice
  return (
    <>
      <main className="b-main">
        <small className="tag">Objective 2 · concept 4 of 6</small>
        <h2>{TEACH_CONCEPT.name}</h2>
        {step === 0 ? (
          <>
            <small className="tag">{TEACHING.page}</small>
            {TEACHING.text.map((t) => <p key={t} className="b-big">{t}</p>)}
          </>
        ) : (
          <>
            <small className="tag">Practice · Suro does not record this answer</small>
            <p className="b-big">{p.text}</p>
            <div className="b-choices">
              {p.options.map((o, i) => (
                <button key={o} className={pick === i ? 'on' : ''} onClick={() => setPick(i)}>{o}</button>
              ))}
            </div>
            {pick !== null && <p className="b-reply">{p.replies[pick]}</p>}
          </>
        )}
      </main>
      <footer className="b-foot">
        <button onClick={() => go('beyond')}>Ask Suro</button>
        <button onClick={() => go('quiz')}>I know this. Go to the quiz.</button>
        {step === 0 ? (
          <button className="primary" onClick={() => setStep(1)}>Next</button>
        ) : (
          <button className="primary" onClick={() => go('quiz')}>Next concept</button>
        )}
      </footer>
    </>
  )
}

function Beyond() {
  const { go } = useNav()
  return (
    <>
      <main className="b-main">
        <small className="tag">Your questions about: {TEACH_CONCEPT.name}</small>
        <h3>{SOURCED.question}</h3>
        <SourcedFact />
        <h3>{UNSOURCED.question}</h3>
        <UnsourcedFact />
        <h3>A note about your material</h3>
        <MaterialWarning />
        <label className="field">
          Ask another question
          <input placeholder="Type your question" />
        </label>
      </main>
      <footer className="b-foot">
        <button className="primary" onClick={() => go('teach')}>Back to the concept</button>
      </footer>
    </>
  )
}

function Quiz() {
  const { go, limit } = useNav()
  const quiz = quizFor(limit)
  const [i, setI] = useState(0)
  const [answers, setAnswers] = useState<string[]>([])
  const { concept, question, nth } = quiz.questions[i]
  const next = () => (i + 1 >= quiz.questions.length ? go('result') : setI(i + 1))
  return (
    <>
      <main className="b-main">
        <div className="b-segments">
          {quiz.questions.map((x, k) => <i key={x.question.id} className={k < i ? 'done' : k === i ? 'now' : ''} />)}
        </div>
        <small className="tag">
          Quiz{quiz.parts > 1 ? ' · part 1 of 2' : ''} · question {i + 1} of {quiz.questions.length}
        </small>
        <h3>{concept.name}</h3>
        <small className="tag">
          {concept.questions.length} questions for this concept: {concept.questions.map((x) => x.type.toLowerCase()).join(', then ')}. This is number {nth}.
        </small>
        <p className="b-big">{question.text}</p>
        {question.options && (
          <div className="b-choices">{question.options.map((o) => <button key={o}>{o}</button>)}</div>
        )}
        <textarea
          rows={6}
          placeholder={question.options ? 'Your reason, in your own words' : 'Your answer, in your own words'}
          value={answers[i] ?? ''}
          onChange={(e) => setAnswers(Object.assign([...answers], { [i]: e.target.value }))}
        />
        <div className="b-under">
          <button className="link">Ask for a different question type</button>
          <button className="link" onClick={next}>Come back to this concept later</button>
        </div>
      </main>
      <footer className="b-foot">
        <button disabled={i === 0} onClick={() => setI(i - 1)}>Back</button>
        <button className="primary" onClick={next}>{i + 1 >= quiz.questions.length ? 'Hand in' : 'Next question'}</button>
      </footer>
    </>
  )
}

function Result() {
  const { go, screen } = useNav()
  const gaps = CURRENT.concepts.filter((c) => stateOf(c, screen) === 'gap')
  const rest = CURRENT.concepts.filter((c) => stateOf(c, screen) !== 'gap')
  return (
    <>
      <main className="b-main">
        <small className="tag">Quiz result · objective 2</small>
        <h2>What your answers showed</h2>
        {gaps.map((c) => (
          <div key={c.id} className="b-gapcard">
            <b>{c.name}</b>
            <Chip c={c} />
            {c.questions.map((x) => (
              <div key={x.id} className="b-part">
                <span>{x.type}</span>
                <span>{x.shown ? 'Shown' : x.missing}</span>
              </div>
            ))}
            <small className="muted">Try 1 of 3</small>
          </div>
        ))}
        <details className="b-rest">
          <summary>{rest.length} concepts explained</summary>
          <ul className="plain-list">
            {rest.map((c) => <li key={c.id}>{c.name} <Chip c={c} /></li>)}
          </ul>
        </details>
        <div className="suggest">
          <b>{SUGGESTION.title}</b>
          <p>{SUGGESTION.why}</p>
        </div>
      </main>
      <footer className="b-foot b-foot-stack">
        <button className="primary" onClick={() => go('teach')}>Work on a gap now</button>
        <button onClick={() => go('complete')}>
          Go on to objective 3<small>{SUGGESTION.goOnWarning}</small>
        </button>
        <button onClick={() => go('paused')}>Take a break</button>
      </footer>
    </>
  )
}

function Progress() {
  const { go, screen } = useNav()
  return (
    <>
      <main className="b-main">
        <h2>Your concepts</h2>
        {OBJECTIVES.map((o) => (
          <section key={o.n} className="b-obj">
            <div className="b-obj-head">
              <b>{o.n}. {o.title}</b>
              <span>{countOf(o.concepts, screen, 'explained')} of {o.concepts.length}</span>
            </div>
            {o.concepts.map((c) => (
              <button key={c.id} className="b-row" onClick={() => go('teach')}>
                <i className={`mark mark-${stateOf(c, screen)}`} />
                <span>{c.name}</span>
                <Chip c={c} />
              </button>
            ))}
          </section>
        ))}
      </main>
      <footer className="b-foot">
        <button className="primary" onClick={() => go('teach')}>Back to the session</button>
      </footer>
    </>
  )
}

export function VariantB() {
  const { screen, go } = useNav()
  return (
    <div className="b-shell">
      <header className="b-top">
        <button className="link" onClick={() => go('sessions')} aria-label="Leave the session">✕</button>
        <Marks />
        <span className="b-name">{SESSION_NAME}</span>
      </header>
      {screen === 'teach' && <Teach />}
      {screen === 'beyond' && <Beyond />}
      {screen === 'quiz' && <Quiz />}
      {screen === 'result' && <Result />}
      {screen === 'progress' && <Progress />}
      {['review', 'paused', 'complete', 'final', 'complete-final'].includes(screen) && (
        <main className="b-main"><SharedBody screen={screen} /></main>
      )}
    </div>
  )
}
