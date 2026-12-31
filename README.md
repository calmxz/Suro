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

The design decisions, with the options that were rejected, are in [`docs/adr/`](docs/adr/). [`GLOSSARY.md`](GLOSSARY.md) defines the terms.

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

Start Docker, and then run these commands:

```bash
git clone https://github.com/calmxz/Suro.git
cd Suro/server
uv sync
cd ../web
npm ci
cd ..
```

### Start Suro

A normal start calls the real AI. Each material that you give Suro costs money from the Anthropic account of the key. Suro starts no new reading after its calls reach $20 in a month: see [The AI budget](docs/development.md#the-ai-budget).

1. Make a file named `.env` in the repo root, with your key. Git ignores this file.

   ```bash
   ANTHROPIC_API_KEY=your-key
   ```

2. Start the database and the server from the repo root.

   ```bash
   docker compose up --detach --wait
   cd server
   uv run migrate.py apply suro
   uv run --env-file ../.env uvicorn suro.main:app --reload
   ```

3. Open a second terminal in the repo root, and start the learner app.

   ```bash
   cd web
   npm run dev
   ```

4. Open `http://localhost:5173`.

### Run the tests

The tests use a scripted AI, so they need no key and cost nothing. With Docker running, install the test browser once, and then run every check and test from the repo root:

```bash
cd web
npx playwright install chromium
cd ..
uv run check.py
```

## What is not built yet

- Sign-in and accounts for learners
- Checked sources for facts from outside the material

The plan is in the [open issues](https://github.com/calmxz/Suro/issues).

## More documentation

- [Development](docs/development.md): the folders, the settings, the tests, and the database
- [Deployment](docs/deployment.md): new versions, backups, and restores
- [The test set of the judge](server/judge_set/README.md)
- [The test set of the tutor](server/tutor_set/README.md)

## Contact

Edward Andrew Alverde, [@calmxz](https://github.com/calmxz) on GitHub.

## License

Copyright (c) 2026-2027 Edward Andrew Alverde. All rights reserved. This is not an open source project. You can read the code, and run an unmodified copy on your own computer to evaluate it. [`LICENSE`](LICENSE) has the terms, and the exception for text from other works.
