---
status: accepted
---

# Use async database access, and hold no connection during a slow wait

Suro's server reaches its Postgres database with SQLAlchemy 2, in its async form, over the `asyncpg` driver. Alembic changes the structure of the database. The server never waits for an outside service while it holds a database connection. We chose async because a tutor's reply can stream for minutes, and the service runs at most one copy at a time: see ADR 0002. An async server can wait for many replies at once.

The owner decided this on 2026-12-15, in [Build a walking skeleton with the three test seams](https://github.com/calmxz/Suro/issues/54).

## The rule for connections

1. Read what the request needs, and end the transaction.
2. Wait for the AI, or for another outside service.
3. Open a new transaction, and save the result.

A behavior test holds this rule. It gives the server one connection, and it sends two requests that wait for the AI at the same moment.

## Considered options

- **Ordinary, sync calls.** The code is simpler to read. We rejected them because each request in progress holds a thread, and a long reply then holds it for minutes.
- **The `psycopg` driver.** It works in both forms. We rejected it because its async form needs a different event loop on Windows, where Suro is built.
- **SQLite for the tests.** It needs no Docker. We rejected it because a test can then pass on SQLite and fail on Postgres. The tests run on Postgres 17, in Docker, and the migrations make each test database.

## Consequences

- Every function that reaches the database is async. A later change to sync calls rewrites each one.
- A record can change between step 1 and step 3. Code that saves a result must check again what it depends on.
- `asyncpg` uses prepared statements. Supabase's shared pooler supports them in session mode, and not in transaction mode, as its documentation said on 2026-12-15. The first deployment uses session mode or a direct connection. Nothing was tested on Supabase.
- A migration is written by Alembic from the models, and a person reads it before the commit.
- The code says "transaction" for work on the database. "Session" keeps its meaning from `GLOSSARY.md`.
