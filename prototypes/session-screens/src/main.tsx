// PROTOTYPE. Three variants of the tutoring session, on one page, switched with ?variant=A|B|C|D.
// ?screen= jumps to a state. ?limit=8 compares a quiz limit of 8 with the full 12 questions.
import { useEffect, useReducer } from 'react'
import { createRoot } from 'react-dom/client'
import { SCREENS } from './fixture'
import { LABEL_SETS, Nav, useLabelSet } from './shared'
import { VariantA, VariantD, nameA, nameD } from './VariantA'
import { VariantB, nameB } from './VariantB'
import { VariantC, nameC } from './VariantC'
import { Other, Sessions, Upload } from './Plain'
import './style.css'

const VARIANTS: [string, string][] = [['A', nameA], ['B', nameB], ['C', nameC], ['D', nameD]]
const params = () => new URLSearchParams(location.search)

function App() {
  const [, redraw] = useReducer((x: number) => x + 1, 0)
  const p = params()
  const variant = VARIANTS.some(([k]) => k === p.get('variant')) ? p.get('variant')! : 'A'
  const screen = SCREENS.some(([k]) => k === p.get('screen')) ? p.get('screen')! : 'review'
  const limit = p.get('limit') === '8' ? 8 : 12
  const embed = p.get('embed') === '1' // this copy runs inside a frame of the side-by-side view
  const view = ['phone', 'both'].includes(p.get('view') ?? '') ? p.get('view')! : 'fit'
  const labels = Math.min(Math.max(Number(p.get('labels')) || 2, 1), LABEL_SETS.length)
  useLabelSet(labels)
  const frameSrc = `?variant=${variant}&screen=${screen}&limit=${limit}&labels=${labels}&embed=1`

  const set = (key: string, value: string) => {
    const next = params()
    next.set(key, value)
    history.replaceState(null, '', `?${next}`)
    redraw()
  }
  const cycle = (d: number) => {
    const i = VARIANTS.findIndex(([k]) => k === variant)
    set('variant', VARIANTS[(i + d + VARIANTS.length) % VARIANTS.length][0])
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (t.closest('input, textarea, select, [contenteditable]')) return
      if (e.key === 'ArrowLeft') cycle(-1)
      if (e.key === 'ArrowRight') cycle(1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const plain = ['sessions', 'upload', 'other'].includes(screen)
  return (
    <Nav.Provider value={{ screen, limit, go: (s) => set('screen', s) }}>
      {!embed && view !== 'fit' ? (
        <div className="frames">
          {view === 'both' && (
            <figure className="frame-desktop">
              <figcaption>Computer</figcaption>
              <iframe key={frameSrc} src={frameSrc} title="Computer layout" />
            </figure>
          )}
          <figure className="frame-phone">
            <figcaption>Phone</figcaption>
            <iframe key={frameSrc} src={frameSrc} title="Phone layout" />
          </figure>
        </div>
      ) : (
      <div className="stage" key={`${variant}-${screen}-${limit}-${labels}`}>
        {screen === 'sessions' && <Sessions />}
        {screen === 'upload' && <Upload />}
        {screen === 'other' && <Other />}
        {!plain && variant === 'A' && <VariantA />}
        {!plain && variant === 'B' && <VariantB />}
        {!plain && variant === 'C' && <VariantC />}
        {!plain && variant === 'D' && <VariantD />}
      </div>
      )}
      {!embed && (
      <nav className="protobar" aria-label="Prototype controls">
        <span className="protobar-variant">
          <button onClick={() => cycle(-1)} aria-label="Previous variant">←</button>
          <b>{variant} ({VARIANTS.find(([k]) => k === variant)![1]})</b>
          <button onClick={() => cycle(1)} aria-label="Next variant">→</button>
        </span>
        <select value={screen} onChange={(e) => set('screen', e.target.value)} aria-label="Screen">
          {SCREENS.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
        </select>
        <select value={limit} onChange={(e) => set('limit', e.target.value)} aria-label="Quiz length">
          <option value={12}>Quiz: all 12 questions</option>
          <option value={8}>Quiz: limit of 8</option>
        </select>
        <select value={labels} onChange={(e) => set('labels', e.target.value)} aria-label="Labels">
          {LABEL_SETS.map((l, i) => <option key={i} value={i + 1}>Labels {i + 1}: {l.explained} / {l.gap}</option>)}
        </select>
        <select value={view} onChange={(e) => set('view', e.target.value)} aria-label="View">
          <option value="fit">View: this screen</option>
          <option value="both">View: computer and phone</option>
          <option value="phone">View: phone only</option>
        </select>
      </nav>
      )}
    </Nav.Provider>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
