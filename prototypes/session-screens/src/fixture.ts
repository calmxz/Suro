// PROTOTYPE. Made-up data for the session screens. No AI call writes any of this.

export type CState = 'not-checked' | 'gap' | 'explained' | 'skipped'
export type QType = 'Explain' | 'Apply' | 'Choose and give the reason' | 'Work a problem'

export interface Question {
  id: string
  type: QType
  text: string
  options?: string[]
  shown: boolean // the verdict after the quiz: true is Move on
  answer?: string // a sample learner answer, for the gaps
  missing?: string // the judge's short reason
}

export interface Concept {
  id: string
  objective: number
  name: string
  kind: 'fact' | 'idea' | 'procedure'
  fixed?: CState
  date?: string
  questions: Question[]
}

export interface Objective {
  n: number
  title: string
  concepts: Concept[]
}

const q = (id: string, type: QType, text: string, extra: Partial<Question> = {}): Question => ({
  id,
  type,
  text,
  shown: true,
  ...extra,
})

export const SESSION_NAME = 'Photosynthesis'
export const MATERIAL = 'Biology module 4: Photosynthesis (38 pages)'
export const RESET_DATE = '1 January 2027'

export const OBJECTIVES: Objective[] = [
  {
    n: 1,
    title: 'Say what photosynthesis needs and what it makes',
    concepts: [
      { id: 'a1', objective: 1, name: 'The inputs and the outputs', kind: 'fact', fixed: 'explained', date: '1 Dec', questions: [] },
      { id: 'a2', objective: 1, name: 'Where photosynthesis happens', kind: 'fact', fixed: 'explained', date: '1 Dec', questions: [] },
      { id: 'a3', objective: 1, name: 'Why leaves look green', kind: 'idea', fixed: 'skipped', questions: [] },
    ],
  },
  {
    n: 2,
    title: 'Explain the light reactions',
    concepts: [
      {
        id: 'c1', objective: 2, name: 'Light gives energy to electrons in chlorophyll', kind: 'idea', date: '3 Dec',
        questions: [
          q('c1a', 'Explain', 'In your own words, what does light do to chlorophyll?'),
          q('c1b', 'Apply', 'A plant gets green light only. What happens to the light reactions, and why?'),
        ],
      },
      {
        id: 'c2', objective: 2, name: 'The plant splits water to replace the electrons', kind: 'idea', date: '3 Dec',
        questions: [
          q('c2a', 'Explain', 'Why does the plant split water during the light reactions?'),
          q('c2b', 'Choose and give the reason', 'Where does the oxygen that a plant releases come from? Choose one, then give your reason.', {
            options: ['Carbon dioxide', 'Water', 'Glucose'],
          }),
        ],
      },
      {
        id: 'c3', objective: 2, name: 'The electron transport chain moves protons', kind: 'idea',
        questions: [
          q('c3a', 'Explain', 'What does the electron transport chain do with the energy of the electrons?'),
          q('c3b', 'Apply', 'A poison stops the electron transport chain. What happens to the protons on each side of the membrane?', {
            shown: false,
            answer: 'The chain stops, so the electrons do not move and the plant cannot continue.',
            missing: 'Your answer said that the chain stops. It did not say what happens to the difference in protons across the membrane.',
          }),
        ],
      },
      {
        id: 'c4', objective: 2, name: 'ATP synthase makes ATP', kind: 'idea',
        questions: [
          q('c4a', 'Explain', 'How does ATP synthase make ATP?', {
            shown: false,
            answer: 'ATP synthase is an enzyme in the membrane that produces ATP for the plant.',
            missing: 'Your answer named ATP synthase. It did not link the flow of protons through it to the making of ATP.',
          }),
          q('c4b', 'Apply', 'A chemical makes holes in the membrane, so protons leak through. What happens to ATP production, and why?', {
            shown: false,
            answer: 'ATP production continues because ATP synthase is still there.',
            missing: 'Your answer did not say that the leak removes the difference in protons that ATP synthase needs.',
          }),
        ],
      },
      {
        id: 'c5', objective: 2, name: 'NADP+ takes the electrons and becomes NADPH', kind: 'idea', date: '3 Dec',
        questions: [
          q('c5a', 'Explain', 'What is the job of NADP+ at the end of the chain?'),
          q('c5b', 'Apply', 'A cell has no NADP+ left. What happens to the electrons?'),
        ],
      },
      {
        id: 'c6', objective: 2, name: 'The path of one electron, from water to NADPH', kind: 'procedure', date: '3 Dec',
        questions: [
          q('c6a', 'Work a problem', 'Follow one electron from a water molecule to NADPH. Name each stop in order.'),
          q('c6b', 'Apply', 'A plant still releases oxygen, but it makes no NADPH. At which stop is the problem likely? Give your reason.'),
        ],
      },
    ],
  },
  {
    n: 3,
    title: 'Explain how the Calvin cycle builds sugar',
    concepts: [
      { id: 'd1', objective: 3, name: 'Carbon dioxide joins a 5-carbon molecule', kind: 'idea', date: '5 Dec', questions: [] },
      { id: 'd2', objective: 3, name: 'ATP and NADPH supply the energy', kind: 'idea', date: '5 Dec', questions: [] },
      { id: 'd3', objective: 3, name: 'The cycle makes its starting molecule again', kind: 'procedure', date: '5 Dec', questions: [] },
    ],
  },
]

export const CURRENT = OBJECTIVES[1]
export const TEACH_CONCEPT = CURRENT.concepts[3] // ATP synthase

const AFTER_QUIZ = ['result', 'progress', 'paused']
const DONE = ['complete', 'final', 'complete-final']

// The state of a concept depends on which screen the prototype shows.
export function stateOf(c: Concept, screen: string): CState {
  if (screen === 'final' && c.id === 'c4') return 'gap'
  if (DONE.includes(screen)) return 'explained'
  if (c.fixed) return c.fixed
  if (c.objective === 2 && AFTER_QUIZ.includes(screen)) return c.questions.every((x) => x.shown) ? 'explained' : 'gap'
  return 'not-checked'
}

export const dateOf = (c: Concept, screen: string) => (stateOf(c, screen) === 'explained' ? c.date ?? '5 Dec' : undefined)

export const shownOf = (c: Concept) => c.questions.filter((x) => x.shown).length

// The quiz for the current objective. With a limit of 8, the quiz has two parts.
export function quizFor(limit: number) {
  const all = CURRENT.concepts.flatMap((c) => c.questions.map((question, i) => ({ concept: c, question, nth: i + 1 })))
  return { questions: all.slice(0, limit), total: all.length, parts: all.length > limit ? 2 : 1 }
}

export const TEACHING = {
  page: 'From your material, page 12',
  text: [
    'The light reactions move protons to the inside of the thylakoid. Now the inside has many protons, and the outside has few.',
    'The protons can go back only through one door: a protein named ATP synthase. Each proton that passes turns a part of the protein, like water that turns a wheel.',
    'That turn gives the energy to join ADP and phosphate. The result is ATP.',
  ],
  practice: {
    text: 'Practice: what makes ATP synthase turn?',
    options: ['Light that hits the protein', 'Protons that pass through the protein', 'Electrons that pass through the protein'],
    replies: [
      'Light starts the whole process, but it does not touch ATP synthase. Look again at what passes through the door.',
      'Yes. The protons pass through, and that flow turns the protein.',
      'The electrons travel along the chain, not through ATP synthase. Look again at what passes through the door.',
    ],
  },
}

export const SOURCED = {
  question: 'Do animals have ATP synthase too?',
  answer: 'Yes. Animal cells have ATP synthase in the inner membrane of the mitochondria. It works in the same way: protons pass through it, and it makes ATP.',
  site: 'NCBI Bookshelf',
  url: 'https://www.ncbi.nlm.nih.gov/books/NBK26894/',
  quote: 'The ATP synthase is of ancient origin; the same enzyme occurs in the mitochondria of animal cells, the chloroplasts of plants and algae, and in the plasma membrane of bacteria.',
  read: 'Suro read this page on 3 December 2026',
}

export const UNSOURCED = {
  question: 'How fast does it turn?',
  answer: 'ATP synthase can turn more than 100 times each second.',
}

export const WARNING = {
  page: 'Page 13 of your material',
  text: 'Page 13 says that the oxygen comes from carbon dioxide. This part of your material may be inaccurate. Page 11 says that the oxygen comes from water.',
}

export const SCREENS: [string, string][] = [
  ['sessions', 'Session list (plain)'],
  ['upload', 'Upload (plain)'],
  ['review', 'Objectives review'],
  ['teach', 'Teaching and a practice question'],
  ['beyond', 'Beyond the material: sources'],
  ['quiz', 'Quiz'],
  ['result', 'Quiz result with gaps'],
  ['progress', 'Concept states'],
  ['paused', 'Paused by a limit'],
  ['complete', 'Complete from the quizzes'],
  ['final', 'Final assessment: result of part 1'],
  ['complete-final', 'Complete with the final assessment'],
  ['other', 'Other screens (plain)'],
]
