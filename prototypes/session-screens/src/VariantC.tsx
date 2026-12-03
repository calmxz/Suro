// PROTOTYPE. Variant C: outline and workspace. The concept states are always in view.
// On a desktop the outline is a column. On a phone it is a bar that opens.
// The quiz is one page with every question.
import { useState } from 'react'
import { CURRENT, OBJECTIVES, SESSION_NAME, SOURCED, TEACHING, TEACH_CONCEPT, UNSOURCED, quizFor, stateOf } from './fixture'
import { Allowance, Chip, MaterialWarning, STATE_LABEL, SUGGESTION, SharedBody, SourcedFact, UnsourcedFact, countOf, useNav } from './shared'

export const nameC = 'Outline and workspace'

function Outline() {
  const { screen, go } = useNav()
  const [open, setOpen] = useState(false)
  return (
    <aside className={`c-outline${open ? ' open' : ''}`}>
      <button className="c-outline-bar" onClick={() => setOpen(!open)}>
        <b>{SESSION_NAME}</b>
        <span>
          Objective 2 · {countOf(CURRENT.concepts, screen, 'explained')} of {CURRENT.concepts.length} {open ? '▴' : '▾'}
        </span>
      </button>
      <div className="c-outline-body">
        <button className="link" onClick={() => go('sessions')}>← Sessions</button>
        <h2>{SESSION_NAME}</h2>
        <Allowance />
        {OBJECTIVES.map((o) => (
          <section key={o.n}>
            <h3>
              {o.n}. {o.title}
              <small>{countOf(o.concepts, screen, 'explained')} of {o.concepts.length}</small>
            </h3>
            {o.concepts.map((c) => {
              const s = stateOf(c, screen)
              return (
                <button
                  key={c.id}
                  className={`c-item${c === TEACH_CONCEPT && ['teach', 'beyond'].includes(screen) ? ' now' : ''}`}
                  onClick={() => go(s === 'gap' ? 'progress' : 'teach')}
                >
                  <i className={`mark mark-${s}`} />
                  <span>
                    {c.name}
                    <small>{STATE_LABEL[s]}</small>
                  </span>
                </button>
              )
            })}
          </section>
        ))}
      </div>
    </aside>
  )
}

function Teach() {
  const { go, screen } = useNav()
  const [pick, setPick] = useState<number | null>(null)
  const p = TEACHING.practice
  return (
    <article className="c-doc">
      <small className="tag">Objective 2 · {CURRENT.title}</small>
      <h1>{TEACH_CONCEPT.name}</h1>
      <small className="tag">{TEACHING.page}</small>
      {TEACHING.text.map((t) => <p key={t}>{t}</p>)}
      <section className="c-practice">
        <small className="tag">Practice · Suro does not record this answer</small>
        <p>{p.text}</p>
        {p.options.map((o, i) => (
          <label key={o}>
            <input type="radio" name="practice" onChange={() => setPick(i)} /> {o}
          </label>
        ))}
        {pick !== null && <p className="c-reply">{p.replies[pick]}</p>}
      </section>
      {screen === 'beyond' && (
        <section className="c-qa">
          <h3>Your questions</h3>
          <p className="c-q">{SOURCED.question}</p>
          <SourcedFact />
          <p className="c-q">{UNSOURCED.question}</p>
          <UnsourcedFact />
          <MaterialWarning />
        </section>
      )}
      <div className="c-ask">
        <input placeholder="Ask about this concept" />
        <button onClick={() => go('beyond')}>Ask</button>
      </div>
      <div className="c-actions">
        <button>Explain it another way</button>
        <button onClick={() => go('quiz')}>I know this objective. Go to the quiz.</button>
        <button className="primary" onClick={() => go('quiz')}>Next concept</button>
      </div>
    </article>
  )
}

function Quiz() {
  const { go, limit } = useNav()
  const quiz = quizFor(limit)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const done = Object.values(answers).filter((a) => a.trim()).length
  const concepts = CURRENT.concepts.filter((c) => quiz.questions.some((x) => x.concept === c))
  return (
    <article className="c-doc">
      <small className="tag">Quiz{quiz.parts > 1 ? ' · part 1 of 2' : ''} · objective 2</small>
      <h1>{CURRENT.title}</h1>
      <p className="muted">
        {quiz.questions.length} questions for {concepts.length} concepts. An idea or a procedure gets 2 questions: explain and
        apply. Answer in your own words, in any order.
      </p>
      {concepts.map((c) => (
        <fieldset key={c.id} className="c-group">
          <legend>
            {c.name} <small>{c.questions.length} questions: {c.questions.map((x) => x.type.toLowerCase()).join(', then ')}</small>
          </legend>
          {c.questions.map((x) => (
            <label key={x.id} className="c-question">
              <small className="tag">{x.type}</small>
              <span>{x.text}</span>
              {x.options && (
                <span className="c-radio">
                  {x.options.map((o) => (
                    <label key={o}>
                      <input type="radio" name={x.id} /> {o}
                    </label>
                  ))}
                </span>
              )}
              <textarea
                rows={3}
                placeholder={x.options ? 'Your reason' : 'Your answer'}
                value={answers[x.id] ?? ''}
                onChange={(e) => setAnswers({ ...answers, [x.id]: e.target.value })}
              />
            </label>
          ))}
          <button className="link">Ask for a different question type</button>
        </fieldset>
      ))}
      <div className="c-handin">
        <span>{done} of {quiz.questions.length} answered</span>
        <button className="primary" onClick={() => go('result')}>Hand in</button>
      </div>
    </article>
  )
}

function Result() {
  const { go } = useNav()
  return (
    <article className="c-doc">
      <small className="tag">Quiz result · objective 2</small>
      <h1>What your answers showed</h1>
      <div className="suggest">
        <b>{SUGGESTION.title}</b>
        <p>{SUGGESTION.why}</p>
        <div className="c-actions">
          <button className="primary" onClick={() => go('teach')}>Work on a gap now</button>
          <button onClick={() => go('complete')}>Go on to objective 3</button>
          <button onClick={() => go('paused')}>Take a break</button>
        </div>
        <small className="muted">{SUGGESTION.goOnWarning}</small>
      </div>
      <table className="c-table">
        <thead>
          <tr><th>Concept</th><th>Question 1</th><th>Question 2</th></tr>
        </thead>
        <tbody>
          {CURRENT.concepts.map((c) => (
            <tr key={c.id}>
              <td>{c.name}<br /><Chip c={c} /></td>
              {c.questions.map((x) => (
                <td key={x.id} className={x.shown ? '' : 'c-not'}>
                  <small className="tag">{x.type}</small>
                  {x.shown ? 'Shown' : <>Not yet shown<small className="missing">{x.missing}</small></>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  )
}

// A gap can show why it is a gap: the question, the answer, and the reason.
function Progress() {
  const { go, screen } = useNav()
  const gaps = CURRENT.concepts.filter((c) => stateOf(c, screen) === 'gap')
  return (
    <article className="c-doc">
      <small className="tag">The outline shows every concept. This page shows the gaps.</small>
      <h1>Not yet shown</h1>
      {gaps.map((c) => (
        <section key={c.id} className="c-gap">
          <h3>{c.name} <Chip c={c} /></h3>
          {c.questions.filter((x) => !x.shown).map((x) => (
            <dl key={x.id}>
              <dt>{x.type} question</dt><dd>{x.text}</dd>
              <dt>Your answer</dt><dd>{x.answer}</dd>
              <dt>What was missing</dt><dd>{x.missing}</dd>
            </dl>
          ))}
          <small className="muted">Try 1 of 3</small>
          <div className="c-actions">
            <button className="primary" onClick={() => go('teach')}>Return to this concept</button>
          </div>
        </section>
      ))}
    </article>
  )
}

export function VariantC() {
  const { screen } = useNav()
  return (
    <div className="c-shell">
      <Outline />
      <section className="c-work">
        {(screen === 'teach' || screen === 'beyond') && <Teach />}
        {screen === 'quiz' && <Quiz />}
        {screen === 'result' && <Result />}
        {screen === 'progress' && <Progress />}
        {['review', 'paused', 'complete', 'final', 'complete-final'].includes(screen) && (
          <article className="c-doc"><SharedBody screen={screen} /></article>
        )}
      </section>
    </div>
  )
}
