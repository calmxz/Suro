# Development

To install and start Suro, follow [Run Suro on your computer](../README.md#run-suro-on-your-computer) in the README. To put a version online, see [Deployment](deployment.md).

## Folders

| Folder | Content |
|---|---|
| `server/` | The server: Python with FastAPI, and a Postgres database |
| `web/` | The learner app: React with TypeScript |
| `ocr/` | The OCR service, which reads the text of scans and photos: see ADR 0031 |
| `docs/adr/` | The decisions, one file for each |

`server/suro/` has one folder for each feature. What no single feature owns, such as `models.py` with most of the tables, is at the top. `server/tests/` uses the same folder names, and keeps its shared helpers and the tests of the whole app and of the tools at the top. Start with `app.py`, which puts the routes together.

| Folder in `server/suro/` | Content |
|---|---|
| `sessions/` | The list of sessions, and the name, the archive, and the deletion of one |
| `material/` | From a new material to its saved objectives: the checks, the reading, and the split. Also the claim of the learner's step and the check of the budget, which other features use |
| `review/` | The learner reviews the objectives, asks for a change, and answers the questions on a reading |
| `teaching/` | The conversation on an objective, what its screen shows, and the handoff after a pause |
| `tutor/` | The tutor's model call, and what runs and saves each reply |
| `quiz/` | The quiz of an objective |
| `gap/` | The work on a gap, and "Try again" on an unavailable concept |
| `assessment/` | The final assessment, with its tables and the question writer |
| `judge/` | The judge's model call, and the record of each concept's state |
| `doubt/` | The check for doubted statements, and its report |
| `outside/` | The outside services and the clock: see ADR 0011 |

## Settings

The server reads the key from its environment only. Without a key, the server starts, but each material fails, and the server log says that the key is not set.

Five settings change the server. `SURO_DATABASE_URL` is the address of the database that the server uses (`alembic` and `migrate.py` ignore it), and `SURO_WEB_ORIGIN` is the address of the learner app. The server refuses a request from any other site. `SURO_ALLOWED_HOSTS` lists the names by which the server can be reached, separated by commas. Its default is `localhost,127.0.0.1`, and a deployment adds its own name. `SURO_MATERIAL_FOLDER` is the folder for Suro's own copy of each material. Its default is `server/materials/`, which git ignores. For the learner app, `VITE_API_URL` is the address of the server. `VITE_ASK_EVERY_MS` is the time in milliseconds between two requests while the learner app waits for Suro. Its default is 2000, and only the browser tests set it. Each one has a default that works on your own computer.

`SURO_OCR_URL` is the address of the OCR service. Its default is `http://127.0.0.1:8050`, and Suro online needs its own.

These settings are for Suro online. On your own computer, leave them out. On Cloud Run, the server does not start when one of them is missing, or when `SURO_DATABASE_URL`, `SURO_WEB_ORIGIN`, `SURO_ALLOWED_HOSTS`, or `SURO_OCR_URL` is. On your own computer, the server does not start with only one of the two `SURO_ACCESS_` settings, or with only one of `ANTHROPIC_FEDERATION_RULE_ID` and `ANTHROPIC_ORGANIZATION_ID`.

- `SURO_MATERIAL_BUCKET` is the Google Cloud bucket for Suro's own copy of each material. It replaces `SURO_MATERIAL_FOLDER`.
- `SURO_ACCESS_TEAM` is the team domain of Cloudflare Access, such as `example.cloudflareaccess.com`, and `SURO_ACCESS_AUD` is the AUD tag of its application. With them, the server refuses each request that has no valid token of Cloudflare Access.
- `SURO_JOB_ACCOUNT` is the email address of the service account of the scheduled job. The job sends a request to `/jobs/awake`, so that Supabase does not pause the database.
- `ANTHROPIC_FEDERATION_RULE_ID` and `ANTHROPIC_ORGANIZATION_ID` name the rule and the organization in the Claude Console. Online, the server has no Anthropic key: its service account at Google signs in with Workload Identity Federation. When the rule is set, the server ignores `ANTHROPIC_API_KEY`. `ANTHROPIC_SERVICE_ACCOUNT_ID` is optional.

Online, the learner app and the server have one address for the browser. The code in `web/functions/` runs at Cloudflare, and passes each request under `/api` on to the server at `SURO_SERVER_URL`. Build the learner app with an empty `VITE_API_URL` for this.

One more setting chooses how a new tutor conversation runs, for the trial of ADR 0014. It is off by default. To give the tutor the advisor tool, set `SURO_TUTOR_ADVISOR` to `on`. The server reads the setting when it starts, and a conversation keeps the setting that it started with.

## Start the OCR service

Suro needs this service only for scans, photos, and pages with broken text. Without it, Suro reads such a page with the AI alone, and says that it could not check the page.

1. Open a terminal in `ocr/`.
2. Run `uv run uvicorn service:app --port 8050`.

The service reads one page at a time, on one core. To give it more cores, set `OCR_THREADS`. Do not set it higher than the number of cores. The threads then wait for each other, and a page takes 10 times as long.

## The AI budget

The server uses the owner's budget of $20 a month, which starts again on the 11th. When the ledger of AI calls reaches it, Suro starts no new reading until the next reset. A reading that already started can finish, and can pass the limit.

## Run the checks and the tests

1. Start Docker.
2. Run `uv run check.py` in the repo root.

This command runs the formatters, the linters, the type checkers, the behavior tests, and the browser tests. It takes about 4 minutes. On each pull request, CI runs the same checks in parts at the same time, and also the random orders below, which this command leaves out. CI skips the parts that a change cannot affect: see `server/ci_parts.py`. A pull request can be merged when its check "all checks" is green.

Before you push, run `uv run check.py --part fast`. It takes less than 30 seconds, and needs no Docker. It runs every check, and the fast tests of the server. A new test that needs the database and does not use the fixture `database` fails there: mark it with `@pytest.mark.database`. Mark a test that takes seconds with `@pytest.mark.slow`. Both still run in the full check.

The learner app has no unit test runner. A browser test checks each function of the learner app: see ADR 0011.

The tests delete and make their own databases, whose names end with `_test`. They do not touch the database of a normal start. The tests replace the AI with a scripted one, and they get no API key, so they make no paid call.

### Look for faults with random orders

`npm run test:orders`, in `web/`, makes up orders of clicks and answers on the teaching screen, and checks four rules on the way. The rules are at the top of `web/browser-tests/order.ts`, and the steps are in `web/browser-tests/steps.ts`. CI runs new orders for 30 seconds on a pull request, for 60 seconds on `main`, and for 5 minutes each night. When the nightly run fails, it opens an issue. To look for longer, set `ORDERS_SECONDS`, such as `ORDERS_SECONDS=600 npm run test:orders`. It uses the ports of the browser tests, so the two cannot run at the same time.

A failure prints the shortest order that it found, the rule that the order breaks, and a command with `ORDERS_AGAIN` that repeats it. The command works only until `steps.ts` changes. When you fix the fault, add the order as a normal test, so that it always runs: `runOrder` in `web/browser-tests/steps.ts` takes the steps as they are printed.

### Look for faults with random orders of requests

`uv run pytest tests/teaching/random_orders.py -rP --show-capture=stdout`, in `server/`, makes up orders of requests of one learner, and sends some of them at the same moment. The rules that it checks are at the top of `server/tests/order_support.py`. It uses the library Hypothesis and a scripted AI, and it needs no browser. CI runs them as often and as long as the ones above, and `ORDERS_SECONDS` changes that.

A failure prints an order, the rule that the order breaks, and a command with `ORDERS_AGAIN`. When the order fails each time, Hypothesis cuts it down first. When it fails only sometimes, as in a race, Hypothesis often reports `FlakyFailure` and prints the order uncut, so look for a shorter one yourself. Two requests at once do not always meet in the same way, so the command runs the order up to 50 times and says how often it fails. When you fix the fault, add a normal test that sends the same requests.

## Change the structure of the database

The database `suro` holds your materials and the ledger. Make and try each migration on `suro_dev`, which is a copy. Plain `alembic` commands reach only the copy: see ADR 0023.

1. Run `uv run migrate.py copy` in `server/`. This command writes a dump of `suro_dev` to `docs/local/backups/`, and then makes it again from `suro`. It keeps the newest 10 of these dumps.
2. Run `uv run alembic upgrade head`.
3. Change the models in `server/suro/models.py`, in `server/suro/assessment/assessment_models.py` for the final assessment, in `server/suro/gap/gap_models.py` for the new tries, in `server/suro/material/reading_questions.py` for the questions on a reading, or in `server/suro/material/ocr_models.py` for the OCR.
4. Run `uv run alembic revision --autogenerate -m "<what changes>"`.
5. Read the new file in `server/migrations/versions/`, and correct it.
6. Run `uv run alembic upgrade head`.
7. Examine the changed rows in `suro_dev`. Do this before step 8, because a downgrade can change rows too.
8. Run `uv run alembic downgrade -1`, then `uv run alembic upgrade head`.
9. Wait until the reviews are done and the file will not change again. `suro` never runs a corrected file a second time.
10. Stop the server. A line that it saves after the dump is not in the dump.
11. Run `uv run migrate.py apply suro`. This command writes a dump to `docs/local/backups/`, and then changes `suro`.

### Go back to a dump

Use Git Bash, in the repo root. Do not continue after a step that fails. Step 3 deletes everything that `suro` holds.

A dump also holds each session that was deleted after it. A restore brings such a session back without its files, so delete it again after the restore.

1. Stop the server.
2. Run `docker compose exec -T database pg_dump -U suro -Fc suro > docs/local/backups/before-restore-$(date +%Y%m%d-%H%M%S).dump`.
3. Run `docker compose exec -T database psql -U suro -d postgres -c 'DROP DATABASE suro WITH (FORCE)' -c 'CREATE DATABASE suro'`.
4. Run `docker compose exec -T database pg_restore -U suro -d suro --exit-on-error < docs/local/backups/<file>`.
5. Run `uv run migrate.py apply suro` in `server/`, if the code has a newer migration than the dump. If that migration was the fault, correct it first.

## Change the server's API

The learner app gets its types from the schema that the server publishes. After a change to the API, run `npm run types` in `web/`, and commit the changed file. If you do not, the check "Generated types are up to date" fails.

## See the doubted statements

To see the doubted statements, run `uv run python -m suro.doubt.doubt_report` in `server/`. The report reads the database of `SURO_DATABASE_URL`. For each objective with a tutor conversation, it gives the state of the check, the count of its doubts, and the count of the tutor's marks. It counts apart the marks on pages that the check does not read, such as the pages of a concept that the objective builds on. If the check is done, it also counts the marks on the objective's own pages that the check did not name, and lists each one. Two statements with the same page and the same words count once, with no regard to case, spaces, or punctuation. For each material, it gives the totals and the cost of the check. The totals of the marks that the check did not name leave out each objective whose check is not done. See ADR 0016.
