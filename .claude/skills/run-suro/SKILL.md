---
name: run-suro
description: Start Suro with its scripted server or with real saved sessions, drive it, and take screenshots with no paid call. Use to run, look at, or screenshot the app, or to check a screen after a change.
---

# Run Suro

Use the scripted server of the browser tests to go through steps and states. Its replies are short and always the same, so also use "Look at real replies" to check long text, other languages, and how a real conversation reads. Do not use "Start Suro" in `README.md` for a check: that start uses the real key, and each material costs money. For a run with the real AI, follow `docs/agents/paid-run.md`.

Each scripted server uses its own database, whose name has the port of the server, such as `suro_browser_8010_test`. The server makes it again at each start. It never touches `suro` or `suro_dev`. Only "Look at real replies" uses `suro_dev`.

## Before you start

1. Run `docker compose up --detach --wait` in the repo root. If Docker is not running, run `docker desktop start` first.
2. Do not take screenshots while the browser tests or `uv run check.py` run. Each of the three starts the browser tests, and only one run of them can go at a time. A second one stops with an error that names port 4182, and the first one goes on. "Click through the app" uses other ports, so it can run beside them.

## Take screenshots

This is the default way. The test starts both servers and stops them.

1. Write a temporary test, `web/browser-tests/look.spec.ts`. Go to the screen with the helpers of `support.ts`:

   ```ts
   import { startQuiz } from './support.ts';
   import { test } from './worker.ts';

   for (const [name, width] of [
     ['wide', 1280],
     ['narrow', 390],
   ] as const) {
     test(`look ${name}`, async ({ page }) => {
       await page.setViewportSize({ width, height: 844 });
       await startQuiz(page);
       await page.screenshot({ path: `${process.env['LOOK_FOLDER']}/quiz-${name}.png`, fullPage: true });
     });
   }
   ```

2. Run it in `web/`, in Git Bash: `LOOK_FOLDER="$(cygpath -m "$TEMP")/suro-look" npm run test:browser -- look.spec.ts`. Do not save to `web/test-results/`, because Playwright empties that folder at each run.
3. Open each screenshot and look at it.
4. Delete `look.spec.ts`. The full check runs every file in that folder.

The layout changes at a width of 48rem (768 px), so one width on each side shows both layouts.

## Click through the app

Use this way to explore, or when the owner wants to try the app.

1. Start the server in the background, in `server/`: `PORT=8030 SURO_WEB_ORIGIN=http://127.0.0.1:4203 uv run python -m tests.browser_server`
2. Start the learner app in the background, in `web/`: `VITE_API_URL=http://127.0.0.1:8030 npm run dev -- --host 127.0.0.1 --port 4203 --strictPort`
3. Open `http://127.0.0.1:4203`. Do not use `localhost`, because the server accepts only this origin.
4. Paste a text, such as `Cells make energy from food.`, and wait for "Start learning". The app asks the server every 2 seconds.
5. Stop both servers. On Windows, a stop of `uv` can leave its Python process running, so make sure that port 8030 is free. Then delete the folder `.playwright-mcp/` if the browser tool made it.

## Look at real replies

The database `suro_dev` holds the sessions of the paid runs, with the real replies. This way shows them with no key, so no call can cost money.

1. Start the server in the background, in `server/`, in Git Bash. The empty folder keeps the files of the materials safe, because `suro` uses the same files: `env -u ANTHROPIC_API_KEY SURO_DATABASE_URL=postgresql+asyncpg://suro:suro@127.0.0.1:54329/suro_dev SURO_MATERIAL_FOLDER="$(cygpath -m "$(mktemp -d)")" SURO_WEB_ORIGIN=http://127.0.0.1:4205 uv run uvicorn suro.main:app --port 8040`
2. Start the learner app in the background, in `web/`: `VITE_API_URL=http://127.0.0.1:8040 npm run dev -- --host 127.0.0.1 --port 4205 --strictPort`
3. Open `http://127.0.0.1:4205`, and choose a session under "Your sessions" that shows the changed screen. `http://127.0.0.1:4205/?material=<id>` opens one directly.
4. Look at it at a wide and at a narrow width. Only read. Do not send an answer or start a step, because the call fails without a key, and the failure stays in the session.
5. Stop both servers, and make sure that port 8040 is free.

If the server reports a missing column, `suro_dev` does not have the migration of the branch: run `uv run alembic upgrade head` in `server/`.

`uv run migrate.py copy` makes `suro_dev` again from `suro`, so the sessions of earlier paid runs are then only in the dumps of the old copies, `docs/local/backups/suro_dev-*.dump`. Only the newest 10 dumps stay. To look at such a session, restore its dump to a database of its own, in Git Bash in the repo root, and use the name `suro_replies` in step 1:

1. Run `docker compose exec -T database createdb -U suro suro_replies`.
2. Run `docker compose exec -T database pg_restore -U suro -d suro_replies --exit-on-error < docs/local/backups/<file>`.
3. When you are done, run `docker compose exec -T database dropdb -U suro suro_replies`.

A dump from before the newest migration can miss a column that the code needs. Then choose a newer dump. `alembic` does not reach this database.

Do not post these screenshots in an issue or a pull request without the owner's approval. `suro_dev` is a copy of the owner's own materials, and the repo is public.

## Reach a special state

The words of a material or an answer choose what the scripted AI does. For example, the answer `Suro rates this strong` moves the teaching on, and `Suro judges this reteach` gives a gap. The docstrings in `server/tests/browser_server.py` list all of them, and the tests in `web/browser-tests/` show how to reach each screen.
