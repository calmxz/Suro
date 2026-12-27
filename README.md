# Suro

Suro is a tutor that teaches a learner from the learner's own material. In this version, the owner gives Suro one PDF or one pasted text. Suro keeps its own copy and reads the text of each page. When it cannot read some pages, it lists them, and the owner gives a corrected file or continues without them. Suro then sends the material to Anthropic's Files API. One AI call writes an index of the pages, which code checks against their text. If they disagree, a second call reads those pages again. The last call splits the material into objectives and concepts, and the screen shows them. The start page lists the sessions, and the owner can open, rename, archive, or delete each one. A material that the owner gives again continues its session. A deletion removes the records, Suro's copy, and the files at Anthropic: see ADR 0024. When a model refuses a request, Suro says so and offers a way forward: see ADR 0026. Before the teaching starts, the owner can change the order of the objectives, remove one, ask Suro for a change, prefer some types of practice question, or go straight to the quiz of one. A request for a change is a paid call that reads the whole material again: see ADR 0020.

The server uses the owner's budget of $20 a month, which starts again on the 11th. When the ledger of AI calls reaches it, Suro starts no new reading until the next reset. A reading that already started can finish, and can pass the limit.

| Folder | Content |
|---|---|
| `server/` | The server: Python with FastAPI, and a Postgres database |
| `web/` | The learner app: React with TypeScript |
| `docs/adr/` | The decisions, one file for each |

`server/suro/` has one folder for each feature. What no single feature owns, such as `models.py` with most of the tables, is at the top. `server/tests/` uses the same folder names, and keeps its shared helpers and the tests of the whole app and of the tools at the top. Start with `app.py`, which puts the routes together.

| Folder in `server/suro/` | Content |
|---|---|
| `sessions/` | The list of sessions, and the name, the archive, and the deletion of one |
| `material/` | From a new material to its saved objectives: the checks, the reading, and the split. Also the claim of the learner's step and the check of the budget, which other features use |
| `review/` | The learner reviews the objectives and asks for a change |
| `teaching/` | The conversation on an objective, what its screen shows, and the handoff after a pause |
| `tutor/` | The tutor's model call, and what runs and saves each reply |
| `quiz/` | The quiz of an objective |
| `gap/` | The work on a gap, and "Try again" on an unavailable concept |
| `assessment/` | The final assessment, with its tables and the question writer |
| `judge/` | The judge's model call, and the record of each concept's state |
| `doubt/` | The check for doubted statements, and its report |
| `outside/` | The outside services and the clock: see ADR 0011 |

## Set up

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 26, and [Docker](https://www.docker.com/). uv installs the correct Python version.

1. Start Docker.
2. Run `uv sync` in `server/`.
3. Run `npm ci` in `web/`.
4. Run `npx playwright install chromium` in `web/`.

## Start Suro

A normal start calls the real AI. Each material that you give Suro costs money from the Anthropic account of the key.

1. Put your key in the file `.env` in the repo root, as `ANTHROPIC_API_KEY=...`. Git ignores this file.
2. Run `docker compose up --detach --wait` in the repo root.
3. Run `uv run migrate.py apply suro` in `server/`.
4. Run `uv run --env-file ../.env uvicorn suro.main:app --reload` in `server/`.
5. Open a second terminal.
6. Run `npm run dev` in `web/`.
7. Open `http://localhost:5173`.

The server reads the key from its environment only. Without a key, the server starts, but each material fails, and the server log says that the key is not set.

Four settings change the server. `SURO_DATABASE_URL` is the address of the database that the server uses (`alembic` and `migrate.py` ignore it), and `SURO_WEB_ORIGIN` is the address of the learner app. The server refuses a request from any other site. `SURO_ALLOWED_HOSTS` lists the names by which the server can be reached, separated by commas. Its default is `localhost,127.0.0.1`, and a deployment adds its own name. `SURO_MATERIAL_FOLDER` is the folder for Suro's own copy of each material. Its default is `server/materials/`, which git ignores. For the learner app, `VITE_API_URL` is the address of the server. `VITE_ASK_EVERY_MS` is the time in milliseconds between two requests while the learner app waits for Suro. Its default is 2000, and only the browser tests set it. Each one has a default that works on your own computer.

These settings are for Suro online. On your own computer, leave them out. On Cloud Run, the server does not start when one of them is missing, or when `SURO_DATABASE_URL`, `SURO_WEB_ORIGIN`, or `SURO_ALLOWED_HOSTS` is.

- `SURO_MATERIAL_BUCKET` is the Google Cloud bucket for Suro's own copy of each material. It replaces `SURO_MATERIAL_FOLDER`.
- `SURO_ACCESS_TEAM` is the team domain of Cloudflare Access, such as `example.cloudflareaccess.com`, and `SURO_ACCESS_AUD` is the AUD tag of its application. With them, the server refuses each request that has no valid token of Cloudflare Access.
- `SURO_JOB_ACCOUNT` is the email address of the service account of the scheduled job. The job sends a request to `/jobs/awake`, so that Supabase does not pause the database.
- `ANTHROPIC_FEDERATION_RULE_ID` and `ANTHROPIC_ORGANIZATION_ID` name the rule and the organization in the Claude Console. Online, the server has no Anthropic key: its service account at Google signs in with Workload Identity Federation. When the rule is set, the server ignores `ANTHROPIC_API_KEY`. `ANTHROPIC_SERVICE_ACCOUNT_ID` is optional.

Online, the learner app and the server have one address for the browser. The code in `web/functions/` runs at Cloudflare, and passes each request under `/api` on to the server at `SURO_SERVER_URL`. Build the learner app with an empty `VITE_API_URL` for this.

One more setting chooses how a new tutor conversation runs, for the trial of ADR 0014. It is off by default. To give the tutor the advisor tool, set `SURO_TUTOR_ADVISOR` to `on`. The server reads the setting when it starts, and a conversation keeps the setting that it started with.

To see the doubted statements, run `uv run python -m suro.doubt.doubt_report` in `server/`. The report reads the database of `SURO_DATABASE_URL`. For each objective with a tutor conversation, it gives the state of the check, the count of its doubts, and the count of the tutor's marks. It counts apart the marks on pages that the check does not read, such as the pages of a concept that the objective builds on. If the check is done, it also counts the marks on the objective's own pages that the check did not name, and lists each one. Two statements with the same page and the same words count once, with no regard to case, spaces, or punctuation. For each material, it gives the totals and the cost of the check. The totals of the marks that the check did not name leave out each objective whose check is not done. See ADR 0016.

## Run the checks and the tests

1. Start Docker.
2. Run `uv run check.py` in the repo root.

This command runs the formatters, the linters, the type checkers, the behavior tests, and the browser tests. On each pull request, CI runs the same checks in three jobs at the same time.

The learner app has no unit test runner. A browser test checks each function of the learner app: see ADR 0011.

The tests delete and make their own databases, whose names end with `_test`. They do not touch the database of a normal start. The tests replace the AI with a scripted one, and they get no API key, so they make no paid call.

## Put a new version online

The server runs on Google Cloud Run, the learner app on Cloudflare Pages, and the database at Supabase: see ADR 0030. The service, its settings, the bucket, the scheduled job, and the Pages project exist already, and a new version keeps them. You need Docker, `gcloud`, and a sign-in with `gcloud auth login` and `npx wrangler login`. `.env` holds the address of the database online, as `SURO_ONLINE_DATABASE_URL=postgresql+asyncpg://...:5432/postgres?ssl=require`. It is the session pooler of Supabase.

Do not deploy while Suro reads a material or writes a reply. The old server stops, and the work is lost.

Use Git Bash. In Windows PowerShell, step 6 makes a learner app that asks `localhost`, because PowerShell cannot set an empty variable. Set `IMAGE` to `asia-southeast1-docker.pkg.dev/<project>/suro/server:<short commit>`.

1. Run `gcloud auth print-access-token | docker login -u oauth2accesstoken --password-stdin https://asia-southeast1-docker.pkg.dev`.
2. Run `docker build --platform linux/amd64 --provenance=false -t $IMAGE server` in the repo root.
3. Run `docker push $IMAGE`.
4. If the version has a new migration, run `docker compose up --detach --wait` in the repo root, and then `uv run --env-file ../.env migrate.py apply online` in `server/`. This command writes a dump to `docs/local/backups/` first. Then do step 5 immediately. Until step 5, the old server runs on the changed database.
5. Run `gcloud run services update suro --region asia-southeast1 --image $IMAGE`.
6. Run `VITE_API_URL= npm run build` in `web/`.
7. Run `npx wrangler pages deploy dist --project-name suro-learn --branch main` in `web/`.
8. Open the learner app, sign in, and open a session.

### Backups of the database online

Every night at 3:00 in Singapore, the job `suro-backup` copies Suro's tables to the private bucket `<project>-backups`. Google deletes each copy after 30 days. To see the copies, run `gcloud storage ls -l gs://<project>-backups`. To make a copy now, run `gcloud run jobs execute suro-backup --region asia-southeast1 --wait`. When a copy fails, the alert "Suro: the nightly backup failed" in Cloud Monitoring sends the owner an email.

After a change of `server/backup-job.yaml`, run this command in Git Bash, in the repo root:

`sed "s/PROJECT/<project>/" server/backup-job.yaml | gcloud run jobs replace - --region asia-southeast1`

### Go back to a backup of the database online

Use Git Bash, in the repo root, with Docker running. Do not continue after a step that fails. Step 7 replaces everything that the database online holds.

A copy also holds each session that was deleted after it. A restore brings such a session back without its files, so delete it again after the restore.

`<address>` is the value of `SURO_ONLINE_DATABASE_URL`, with `postgresql://` in place of `postgresql+asyncpg://`, and `sslmode=` in place of `ssl=`. The file of step 4 deletes every table first, because the database can have a table that the copy does not have. It keeps the function `rls_auto_enable`, which belongs to Supabase. On 2026-12-27, steps 4 to 6 were tried on local databases, also on one with a newer table and the function of Supabase. Steps 1, 7, and 9 were not tried online.

1. Stop the server: run `gcloud run services update suro --region asia-southeast1 --scaling=0`. The server finishes the requests that it already has, so wait until no reply is on its way. An answer that arrives after step 2 is lost.
2. Make a copy of the database online as it is now, with the command above.
3. Run `gcloud storage cp gs://<project>-backups/<file> docs/local/backups/`.
4. Make the file `docs/local/backups/restore.sql`:

   ```bash
   {
     cat <<'SQL'
   SET client_min_messages = warning;
   DO $$ DECLARE name text; BEGIN
     FOR name IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
       EXECUTE format('DROP TABLE public.%I CASCADE', name);
     END LOOP;
   END $$;
   SQL
     docker compose exec -T database pg_restore --schema=public --no-owner --no-acl -f - < docs/local/backups/<file> > docs/local/backups/restore.part &&
       sed 's/^CREATE FUNCTION/CREATE OR REPLACE FUNCTION/' docs/local/backups/restore.part
   } > docs/local/backups/restore.sql
   ```

5. Run `docker compose exec -T database psql -U suro -d postgres -c 'CREATE DATABASE suro_online_restore'`.
6. Run `docker compose exec -T database psql -U suro -d suro_online_restore --single-transaction -v ON_ERROR_STOP=1 -q -o /dev/null < docs/local/backups/restore.sql`. This tries the file on your computer first.
7. Run `docker compose exec -T database psql '<address>' --single-transaction -v ON_ERROR_STOP=1 -q -o /dev/null < docs/local/backups/restore.sql`. If this step fails, the database stays as it was.
8. Run `uv run --env-file ../.env migrate.py apply online` in `server/`, if the code has a newer migration than the copy. If that migration was the fault, correct it first.
9. Start the server: run `gcloud run services update suro --region asia-southeast1 --scaling=auto`. Then run `gcloud run services describe suro --region asia-southeast1`, and make sure that the service still has at most one instance.
10. Run `docker compose exec -T database psql -U suro -d postgres -c 'DROP DATABASE suro_online_restore'`, and delete the files of steps 3 and 4, `restore.part` too.

## Change the structure of the database

The database `suro` holds your materials and the ledger. Make and try each migration on `suro_dev`, which is a copy. Plain `alembic` commands reach only the copy: see ADR 0023.

1. Run `uv run migrate.py copy` in `server/`. This command writes a dump of `suro_dev` to `docs/local/backups/`, and then makes it again from `suro`. It keeps the newest 10 of these dumps.
2. Run `uv run alembic upgrade head`.
3. Change the models in `server/suro/models.py`, or in `server/suro/assessment/assessment_models.py` for the final assessment.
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
