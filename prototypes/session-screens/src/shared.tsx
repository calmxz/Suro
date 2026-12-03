// PROTOTYPE. Small parts and screen bodies that the three variants share.
// Each variant has its own layout. Only content that must read the same is here.
import { createContext, useContext, useState } from 'react'
import {
  CState, Concept, OBJECTIVES, CURRENT, RESET_DATE, SESSION_NAME, MATERIAL, SOURCED, UNSOURCED, WARNING,
  stateOf, dateOf, shownOf,
} from './fixture'

export const Nav = createContext<{ screen: string; limit: number; go: (s: string) => void }>(null as any)
export const useNav = () => useContext(Nav)

// Four sets of words for the concept states. The prototype bar switches them with ?labels=1..4.
export const LABEL_SETS: Record<CState, string>[] = [
  { explained: 'Explained', gap: 'Not yet shown', 'not-checked': 'Not checked', skipped: 'Skipped' },
  { explained: 'Explained', gap: 'Not yet', 'not-checked': 'Not asked yet', skipped: 'Skipped' },
  { explained: 'Got it', gap: 'Not yet', 'not-checked': 'Not asked yet', skipped: 'Skipped' },
  { explained: 'Done', gap: 'Try again', 'not-checked': 'Not started', skipped: 'Skipped' },
]
export const STATE_LABEL: Record<CState, string> = { ...LABEL_SETS[0] }
let labelSet = 1
export function useLabelSet(n: number) {
  labelSet = n
  Object.assign(STATE_LABEL, LABEL_SETS[n - 1])
}

export function Chip({ c }: { c: Concept }) {
  const { screen } = useNav()
  const s = stateOf(c, screen)
  const date = dateOf(c, screen)
  const part = s === 'gap' && shownOf(c) > 0 ? ` · ${shownOf(c)} of ${c.questions.length} ${labelSet === 1 ? 'parts shown' : 'answers'}` : ''
  return (
    <span className={`chip chip-${s}`}>
      <i />
      {STATE_LABEL[s]}
      {part}
      {date ? ` · ${date}` : ''}
    </span>
  )
}

export const countOf = (cs: Concept[], screen: string, s: CState) => cs.filter((c) => stateOf(c, screen) === s).length

export function Allowance({ used = 62, note }: { used?: number; note?: string }) {
  return (
    <div className="allowance">
      <small><b>Usage</b></small>
      <div className="allowance-bar">
        <div style={{ width: `${used}%` }} />
      </div>
      <small>{note ?? `About 1 session left this month. Resets on ${RESET_DATE}.`}</small>
    </div>
  )
}

// The three displays for teaching that does not come from the material.
export function SourcedFact() {
  return (
    <div className="src src-yes">
      <div className="src-tag">From outside your material · source checked</div>
      <p>{SOURCED.answer}</p>
      <blockquote>“{SOURCED.quote}”</blockquote>
      <a href={SOURCED.url} target="_blank" rel="noreferrer">
        {SOURCED.site} ↗
      </a>
      <small>{SOURCED.read}</small>
    </div>
  )
}

export function UnsourcedFact() {
  return (
    <div className="src src-no">
      <div className="src-tag">From outside your material · not sourced</div>
      <p>{UNSOURCED.answer}</p>
      <small>Suro found no source that it could check for this. Verify it before you rely on it.</small>
    </div>
  )
}

export function MaterialWarning() {
  return (
    <div className="src src-warn">
      <div className="src-tag">{WARNING.page} · may be inaccurate</div>
      <p>{WARNING.text}</p>
      <small>Ask your teacher which one is correct.</small>
    </div>
  )
}

export function ReviewBody() {
  const { go } = useNav()
  const [objs, setObjs] = useState(OBJECTIVES)
  const [name, setName] = useState(SESSION_NAME)
  const move = (i: number, d: number) => {
    const next = [...objs]
    ;[next[i], next[i + d]] = [next[i + d], next[i]]
    setObjs(next)
  }
  return (
    <div className="body">
      <h2>Here is the plan for your session</h2>
      <p className="muted">Suro read {MATERIAL}. It could not read page 22.</p>
      <label className="field">
        Session name
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <h3>Objectives</h3>
      <ol className="review-list">
        {objs.map((o, i) => (
          <li key={o.n}>
            <div>
              <b>{o.title}</b>
              <small>{o.concepts.length} concepts</small>
            </div>
            <span className="row-actions">
              <button disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up">↑</button>
              <button disabled={i === objs.length - 1} onClick={() => move(i, 1)} aria-label="Move down">↓</button>
              <button onClick={() => setObjs(objs.filter((x) => x !== o))}>Remove</button>
            </span>
          </li>
        ))}
      </ol>
      <label className="field">
        Ask Suro for a change
        <input placeholder="For example: join the first two objectives" />
      </label>
      <h3>Question types you prefer</h3>
      <div className="checks">
        {['Explain', 'Apply', 'Choose and give the reason', 'Work a problem'].map((t) => (
          <label key={t}>
            <input type="checkbox" defaultChecked /> {t}
          </label>
        ))}
      </div>
      <h3>What this session uses</h3>
      <Allowance used={35} note="This session takes about one third of your usage for this month." />
      <button className="primary" onClick={() => go('teach')}>Start the session</button>
    </div>
  )
}

export function PausedBody() {
  const { screen } = useNav()
  const all = OBJECTIVES.flatMap((o) => o.concepts)
  const gaps = all.filter((c) => stateOf(c, screen) === 'gap')
  return (
    <div className="body">
      <h2>This session is paused</h2>
      <p>You reached your usage limit for this month. It resets on {RESET_DATE}. Suro kept your place: objective 2, after the quiz.</p>
      <Allowance used={100} note={`Limit reached. Resets on ${RESET_DATE}.`} />
      <div className="tally">
        <span><b>{countOf(all, screen, 'explained')}</b> explained</span>
        <span><b>{gaps.length}</b> not yet shown</span>
        <span><b>{countOf(all, screen, 'not-checked')}</b> not checked</span>
        <span><b>{countOf(all, screen, 'skipped')}</b> skipped</span>
      </div>
      <h3>Come back to these</h3>
      <ul className="plain-list">
        {gaps.map((c) => (
          <li key={c.id}>
            {c.name} <Chip c={c} />
          </li>
        ))}
      </ul>
      <button className="primary" disabled>Continue on {RESET_DATE}</button>
      <button>Read the conversation so far</button>
    </div>
  )
}

export function CompleteBody() {
  const { go } = useNav()
  return (
    <div className="body">
      <span className="badge">Complete from the quizzes</span>
      <h2>You explained every concept in this session</h2>
      <p className="muted">12 concepts, between 1 December and 5 December. Each date is the day of the answer. Suro does not claim what you know today.</p>
      <div className="suggest">
        <b>Suro suggests the final assessment</b>
        <p>
          Why: you answered each quiz soon after you studied the objective. The final assessment asks about all 12 concepts
          together, with no teaching before the questions. It shows what stayed.
        </p>
        <p className="muted">
          Before you start: if an answer there shows a gap, this session is in progress again. It has 12 questions, in 2 parts.
        </p>
        <button className="primary" onClick={() => go('final')}>Take the final assessment</button>
        <button>Not now</button>
      </div>
      <button>Read the whole conversation</button>
      <button>Ask for a new check of a concept</button>
    </div>
  )
}

export function FinalBody() {
  const { go, screen } = useNav()
  const firstTen = OBJECTIVES.flatMap((o) => o.concepts).slice(0, 10)
  return (
    <div className="body">
      <span className="badge">Final assessment · part 1 of 2</span>
      <h2>What part 1 showed</h2>
      <div className="note-warn">One answer showed a gap. This session is in progress again.</div>
      <ul className="plain-list">
        {firstTen.map((c) => (
          <li key={c.id}>
            {c.name} <Chip c={c} />
            {stateOf(c, screen) === 'gap' && (
              <small className="missing">Your answer did not link the flow of protons to the making of ATP.</small>
            )}
          </li>
        ))}
      </ul>
      <button className="primary" onClick={() => go('complete-final')}>Continue to part 2</button>
      <button onClick={() => go('teach')}>Work on this gap now</button>
    </div>
  )
}

export function CompleteFinalBody() {
  return (
    <div className="body">
      <span className="badge">Complete with the final assessment</span>
      <h2>You explained every concept again in the final assessment</h2>
      <p className="muted">12 concepts on 6 December. Each date is the day of the answer. Suro does not claim what you know today.</p>
      <button>Read the whole conversation</button>
      <button>Ask for a new check of a concept</button>
    </div>
  )
}

export function SharedBody({ screen }: { screen: string }) {
  if (screen === 'review') return <ReviewBody />
  if (screen === 'paused') return <PausedBody />
  if (screen === 'complete') return <CompleteBody />
  if (screen === 'final') return <FinalBody />
  if (screen === 'complete-final') return <CompleteFinalBody />
  return null
}

// The suggestion after a quiz with gaps. Every variant uses the same words.
export const SUGGESTION = {
  title: 'Suro suggests: stay with this objective',
  why: 'Why: the next objective, the Calvin cycle, uses ATP. How ATP is made is one of the two concepts that your answers did not yet show.',
  goOnWarning: `Objective 3 builds on “${CURRENT.concepts[3].name}”.`,
}
