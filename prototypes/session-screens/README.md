# PROTOTYPE: session screens

Throwaway code. It answers one question: what does a tutoring session look like on screen?
The ticket is https://github.com/calmxz/Suro/issues/10.

Three variants of the tutoring session, on one page, switched with `?variant=A|B|C|D`.
All data is made up in `src/fixture.ts`. Nothing calls an AI model, and nothing is stored.

## Run it

```
npm install
npm run dev
```

Open the "Local" address on this computer, or the "Network" address on a phone on the same Wi-Fi.

## The dark bar at the bottom

- The arrows change the variant. The arrow keys do the same.
- The first menu jumps to a screen. `?screen=` holds it.
- The second menu compares the full quiz of 12 questions with a limit of 8. `?limit=` holds it.

## The variants

- **A (Conversation)**: every step is a message in one thread. The quiz asks one question at a time in the thread.
- **B (One step at a time)**: each step fills the screen. The quiz shows one question on each screen.
- **C (Outline and workspace)**: the concept states are always in view. The quiz is one page with every question.

- **D (Conversation with a concept panel)**: the owner's mix after round 1. It is A, with the outline of C as a panel on the right that closes. The quiz asks about one concept at a time.

The session list, the upload, and the "other screens" page have one plain version each.
