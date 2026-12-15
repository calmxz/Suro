# Suro

Suro is a tutor that teaches a learner from the learner's own material. This version is a walking skeleton: the learner app sends a request to the server, and the server saves a greeting in the database and sends it back. The AI reply is scripted, so nothing here makes a paid call.

| Folder | Content |
|---|---|
| `server/` | The server: Python with FastAPI, and a Postgres database |
| `web/` | The learner app: React with TypeScript |
| `docs/adr/` | The decisions, one file for each |

## Set up

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 26, and [Docker](https://www.docker.com/). uv installs the correct Python version.

1. Start Docker.
2. Run `uv sync` in `server/`.
3. Run `npm ci` in `web/`.
4. Run `npx playwright install chromium` in `web/`.

## Start Suro

1. Run `docker compose up --detach --wait` in the repo root.
2. Run `uv run alembic upgrade head` in `server/`.
3. Run `uv run uvicorn suro.main:app --reload` in `server/`.
4. Open a second terminal.
5. Run `npm run dev` in `web/`.
6. Open `http://localhost:5173`.

Two settings change the server. `SURO_DATABASE_URL` is the address of the database, and `SURO_WEB_ORIGIN` is the address of the learner app. For the learner app, `VITE_API_URL` is the address of the server. Each one has a default that works on your own computer.

## Run the checks and the tests

1. Start Docker.
2. Run `uv run check.py` in the repo root.

This command runs the formatters, the linters, the type checkers, the behavior tests, and the browser tests. The same command runs on each pull request.

The tests delete and make their own databases, whose names end with `_test`. They do not touch the database of a normal start.

## Change the server's API

The learner app gets its types from the schema that the server publishes. After a change to the API, run `npm run types` in `web/`, and commit the changed file. If you do not, the check "Generated types are up to date" fails.
