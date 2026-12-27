# Suro

An AI tutor that teaches you from your own material, and checks that you understand it.

You give Suro a PDF or a pasted text. Suro splits it into objectives and concepts, teaches them one at a time, and asks you to explain each one in your own words. A separate AI judge reads each quiz answer. When an answer is vague or wrong, Suro names what to think about, teaches that gap, and asks again.

![Quiz results in Suro. Three vague answers about supply are marked "Not yet", each with a hint, and Suro suggests which concept to work on next.](docs/images/quiz-results.png)

*A session on section 3.1 of [Principles of Economics 2e](https://openstax.org/details/books/principles-economics-2e) by OpenStax, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).*

**Status:** Suro runs online, but it is still being tested and is not open to visitors yet. You can [run it on your computer](#run-suro-on-your-computer) with your own Anthropic API key.

## Why Suro

After you read something, it is hard to tell which ideas you understand and which you only recognize. A tutor that only explains does not answer that question, and neither does one that accepts "I understand" as proof. Suro counts a concept as understood only when you explain or apply it.

## How a session works

1. **Read.** Suro reads each page, lists the pages that it cannot read, and splits the material into objectives and concepts.
2. **Review.** You reorder or remove objectives, or ask Suro for a change.
3. **Learn.** The tutor explains one concept at a time, and adapts to your answers to its practice questions.
4. **Quiz.** At the end of an objective, each answer gets one of three verdicts: move on, probe, or reteach.
5. **Close the gaps.** Suro teaches the concepts that you have not shown yet, and asks new questions.
6. **Final assessment.** New questions cover every concept that you kept, and have the last word.

You can stop after any step and continue on another day.

## How it is built

```mermaid
flowchart LR
    app["Learner app<br/>React, TypeScript"] --> server["Server<br/>Python, FastAPI"]
    server --> db[("Postgres")]
    server --> files[("Copies of<br/>the materials")]
    server --> split["Split<br/>objectives, concepts, quiz"]
    server --> tutor["Tutor<br/>explains and asks"]
    server --> judge["Judge<br/>gives a verdict"]
    server --> writer["Question writer<br/>final assessment"]
    subgraph claude["Claude API: separate jobs"]
        split
        tutor
        judge
        writer
    end
```

Some decisions that shape the code:

- **Models write and judge, and plain code decides.** A model returns text or a verdict. Only code changes the record of what you understand, so an answer cannot talk its way into a pass. [ADR 0004](docs/adr/0004-plain-code-decides-and-records-models-write-and-judge.md)
- **The judge has its own test set.** It has 351 answers with known verdicts. In the [run of 2026-12-24](server/judge_set/runs/2026-12-24-5/report.gen.md), the judge's current model and effort level wrongly passed or held back 2 of them. [ADR 0027](docs/adr/0027-one-set-of-answers-tests-the-judge-in-a-batch.md)
- **The tutor reads only what it needs.** It gets the pages of the current objective and an index, because the whole material on every call costs too much. [ADR 0008](docs/adr/0008-the-tutor-reads-the-pages-of-the-objective-and-an-index.md)
- **A lost connection does not cost twice.** Each message has an ID, so Suro does not pay for a repeated request. [ADR 0025](docs/adr/0025-the-screen-gives-each-request-an-id-and-a-repeat-is-not-paid-twice.md)
- **There is no Anthropic key online.** The server signs in with a short-lived pass, and answers only signed requests. [ADR 0030](docs/adr/0030-suro-online-answers-only-signed-requests.md)

All decisions, with the options that were rejected, are in [`docs/adr/`](docs/adr/). [`GLOSSARY.md`](GLOSSARY.md) defines the terms.

| Part | Built with |
|---|---|
| Server | Python, FastAPI, SQLAlchemy, Alembic, Postgres |
| Learner app | React, TypeScript, Vite |
| AI | Claude, through the Anthropic API |
| Hosting | Google Cloud Run, Cloudflare Pages and Access, Supabase |
| Checks | pytest, Playwright, Ruff, ty, Oxlint, GitHub Actions |

## Run Suro on your computer

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 26, [Docker](https://www.docker.com/), and an [Anthropic API key](https://platform.claude.com/). uv installs the correct Python version.

### Set up

1. Start Docker.
2. Run `uv sync` in `server/`.
3. Run `npm ci` in `web/`.
4. Run `npx playwright install chromium` in `web/`. Only the tests need it.

### Start Suro

A normal start calls the real AI. Each material that you give Suro costs money from the Anthropic account of the key. Suro starts no new reading after its calls reach $20 in a month: see [The AI budget](docs/development.md#the-ai-budget).

1. Put your key in the file `.env` in the repo root, as `ANTHROPIC_API_KEY=...`. Git ignores this file.
2. Run `docker compose up --detach --wait` in the repo root.
3. Run `uv run migrate.py apply suro` in `server/`.
4. Run `uv run --env-file ../.env uvicorn suro.main:app --reload` in `server/`.
5. Open a second terminal.
6. Run `npm run dev` in `web/`.
7. Open `http://localhost:5173`.

### Run the tests

With Docker running, run `uv run check.py` in the repo root. It runs every check and test. The tests use a scripted AI, so they need no key and cost nothing.

## What is not built yet

- Sign-in and accounts for learners
- Checked sources for facts from outside the material
- Photos and scans of pages

The plan is in the [open issues](https://github.com/calmxz/Suro/issues).

## More documentation

- [Development](docs/development.md): the folders, the settings, the tests, and the database
- [Deployment](docs/deployment.md): new versions, backups, and restores
- [The test set of the judge](server/judge_set/README.md)

## License

Copyright (c) 2026 Edward Andrew Alverde. All rights reserved. This is not an open source project. You can read the code, and run an unmodified copy on your own computer to evaluate it. [`LICENSE`](LICENSE) has the terms, and the exception for text from other works.
