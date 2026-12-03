// PROTOTYPE. One plain version of each screen outside the tutoring session.
// These do not change with the variant. They show the content, not a design.
import { ReactNode, useState } from 'react'
import { RESET_DATE, SESSION_NAME } from './fixture'
import { Allowance, useNav } from './shared'

export function Sessions() {
  const { go } = useNav()
  const [del, setDel] = useState(false)
  const [typed, setTyped] = useState('')
  const [archived, setArchived] = useState(false)
  const rows = [
    [SESSION_NAME, 'In progress', '6 of 12 concepts explained · 2 not yet shown'],
    ['The accounting equation', 'In progress', '1 of 9 concepts explained'],
    ['Bill of Rights, Article III', 'Complete', 'Complete from the quizzes · 14 concepts'],
  ]
  return (
    <div className="plain">
      <header className="plain-head">
        <h1>Your sessions</h1>
        <button className="primary" onClick={() => go('upload')}>New session</button>
      </header>
      <Allowance />
      {rows.map(([name, status, detail], i) => (
        <div key={name} className="card">
          <button className="card-main" onClick={() => go(i === 2 ? 'complete' : 'teach')}>
            <b>{name}</b>
            <span className="badge">{status}</span>
            <small>{detail}</small>
          </button>
          <span className="row-actions">
            <button>Rename</button>
            <button>Archive</button>
            <button onClick={() => setDel(true)}>Delete</button>
          </span>
        </div>
      ))}
      <button className="link" onClick={() => setArchived(!archived)}>Archived sessions (1) {archived ? '▴' : '▾'}</button>
      {archived && (
        <div className="card">
          <div className="card-main"><b>Cell division</b><small>Archived on 20 November</small></div>
          <span className="row-actions"><button>Bring back</button></span>
        </div>
      )}
      {del && (
        <div className="card card-danger">
          <b>Delete “{SESSION_NAME}”?</b>
          <p>This removes the material, the conversation, and every record of this session. You cannot get them back.</p>
          <label className="field">
            Type the session name to confirm
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={SESSION_NAME} />
          </label>
          <span className="row-actions">
            <button onClick={() => setDel(false)}>Cancel</button>
            <button className="danger" disabled={typed !== SESSION_NAME}>Delete this session</button>
          </span>
        </div>
      )}
    </div>
  )
}

export function Upload() {
  const { go } = useNav()
  return (
    <div className="plain">
      <button className="link" onClick={() => go('sessions')}>← Sessions</button>
      <h1>New session</h1>
      <div className="drop">
        <b>Add your material</b>
        <p>A PDF, photos of pages, or pasted text. Up to 3 files, and up to 50 pages in total.</p>
        <button>Choose files</button> <button>Paste text</button>
      </div>
      <div className="card"><b>module-4-photosynthesis.pdf</b><small>38 pages · ready</small></div>
      <div className="card card-danger">
        <b>biology-full-book.pdf</b>
        <small>This material has 64 pages. The limit is 50 pages. Suro did not read it.</small>
      </div>
      <button className="primary" onClick={() => go('review')}>Read my material</button>
    </div>
  )
}

const Mock = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="mock">
    <small className="tag">{title}</small>
    <div className="card">{children}</div>
  </section>
)

export function Other() {
  return (
    <div className="plain plain-grid">
      <Mock title="Sign-in">
        <b>Sign in to Suro</b>
        <label className="field">Email<input placeholder="you@example.com" /></label>
        <button className="primary">Send me a code</button>
        <button>Continue with Google</button>
      </Mock>
      <Mock title="Adults-only gate">
        <b>What is your date of birth?</b>
        <span className="row-actions">
          <select><option>Day</option></select>
          <select><option>Month</option></select>
          <select><option>Year</option></select>
        </span>
        <small>You entered: 14 March 1998. Is this correct?</small>
        <label><input type="checkbox" /> I accept the terms</label>
        <label><input type="checkbox" /> I read the privacy notice</label>
        <button className="primary">Continue</button>
      </Mock>
      <Mock title="Answer under 18">
        <b>Suro is for adults</b>
        <p>You cannot use Suro now. If this is a mistake, write to help@suro.example.</p>
      </Mock>
      <Mock title="The server is asleep: skeleton loading, and the page retries by itself">
        <div className="skel" style={{ width: '60%' }} />
        <div className="skel" />
        <div className="skel" />
        <div className="skel" style={{ width: '80%' }} />
      </Mock>
      <Mock title="Limit: Suro is full">
        <b>Suro is full for now</b>
        <p>All 20 places are taken.</p>
        <button className="primary">Tell me when a place is free</button>
      </Mock>
      <Mock title="Limit: already on the waitlist">
        <b>You are on the waitlist</b>
        <p>Suro sends you an email when a place is free.</p>
      </Mock>
      <Mock title="Limit: material too long for the usage left">
        <b>This material is too long for what is left this month</b>
        <p>Your usage resets on {RESET_DATE}. You can start this session then, or use a shorter material now.</p>
      </Mock>
      <Mock title="Limit: usage limit reached">
        <b>You reached your usage limit for this month</b>
        <p>It resets on {RESET_DATE}. Your sessions are paused, and Suro kept your place.</p>
      </Mock>
      <Mock title="Limit: monthly budget for all learners used up">
        <b>Suro is paused for everyone until {RESET_DATE}</b>
        <p>The budget for all learners is used up for this month. Your sessions are paused, and Suro kept your place.</p>
      </Mock>
      <Mock title="Place released">
        <b>Your place was released</b>
        <p>You had no activity for 14 days. A place is free now.</p>
        <button className="primary">Take a place again</button>
      </Mock>
      <Mock title="Refused email">
        <b>This email cannot be used for Suro</b>
        <p>If this is a mistake, write to help@suro.example.</p>
      </Mock>
      <Mock title="Files disagree">
        <b>Your files say different things</b>
        <p>File 1, page 11: the oxygen comes from water. File 2, page 3: the oxygen comes from carbon dioxide.</p>
        <button>Use file 1</button>
        <button>Use file 2</button>
      </Mock>
    </div>
  )
}
