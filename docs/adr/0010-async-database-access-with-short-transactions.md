---
status: accepted
---

# Use async database access, and hold no connection during a slow wait

Suro's server reaches its Postgres database with SQLAlchemy 2, in its async form, over the `asyncpg` driver. Alembic changes the structure of the database. The server never waits for an outside service while it holds a database connection. We chose async because a tutor's reply can stream for minutes, and the service runs at most one copy at a time: see ADR 0002. An async server can wait for many replies at once.

The owner decided this on 2026-12-15, at the start of the work on [Build a walking skeleton with the three test seams](https://github.com/calmxz/Suro/issues/54). The agent proposed sync calls. The owner chose async, and added the rule that no connection stays open during a tutor's reply. The agent then proposed `asyncpg`, and the owner approved it.

## The rule for connections

1. Read what the request needs.
2. End the transaction.
3. Wait for the AI, or for another outside service.
4. Open a new transaction.
5. Save the result.

A behavior test holds this rule. It gives the server one connection, and it sends two requests that wait for the AI at the same moment. Since 2026-12-15, the scripted AI also refuses a call inside a transaction, so the test of each later endpoint holds the rule too.

## The limit for a command

A database command that gets no answer for 10 seconds fails, and so does the opening of a connection. The owner decided this on 2027-01-01, in [the ticket on a database connection that hangs](https://github.com/calmxz/Suro/issues/250). Before, a connection that went silent held its request for ever, and with it the turn to claim a step: see ADR 0025. The limit covers every command of the server, but not the migrations. Its cost is that a valid command that takes longer than 10 seconds fails too. The closing of the silent connection can add about 2 seconds.

- **The driver has the limit,** as the `command_timeout` of `asyncpg`. `asyncio.timeout` around the transaction is not enough: in a trial, it ended a wait for a query, but a wait for the commit still hung after 20 seconds.
- **Postgres has a limit too.** It may not learn that Suro gave a connection up. Then it keeps the transaction and its locks, and the next claim waits for the lock of the learner. So `idle_in_transaction_session_timeout` is also 10 seconds.
- **A new connection ends what that limit misses.** The driver sends a command in two parts. When only the first part arrives, the transaction is not idle for Postgres, and a trial showed that `statement_timeout` does not end it either. So each new connection ends the connections of Suro that wait for the rest of a command for more than 10 seconds. After a command reached the limit, the pool opens every connection again before its next use.
- **Suro checks a connection before it uses it.** Connections can go silent while nobody uses Suro. When the check gets no answer, the pool opens every connection again, and the request goes on with a new one, about 12 seconds late. Each other dead connection can make a later use of the database about 2 seconds late. The pool gives out the last used connection first, so that few requests meet a dead one. When the new connection gives no answer either, the request fails. A request that waits for a free connection fails after 10 seconds, so a sixth one at that moment fails.
- **A claim whose commit fails is undone.** The commit can be saved and still report a failure. So `claim_step` leaves with its transaction what ends exactly that step, and `Database.transaction` runs it before the failure goes on to the request. Postgres can still work on that commit, so the undo first waits for the lock of the learner. In an outage, the request waits for up to 4 tries of the undo, and other tutor requests get the refusal of ADR 0025. This covers each route that claims a step. A material that the same request marked as in work expires at once, so the learner can go on. It then shows what a server stop leaves: a reading that waited for the decision on unreadable pages has failed, and the learner gives the material again. If the database stays away for longer than the tries of the undo, the step expires by itself after 2 hours.
- **Suro sets these with `SET`, after a connection opens.** [Another project reports](https://github.com/sss97133/nuke/pull/4256) that the session pooler of Supabase drops settings that a client sends at the start. [Supabase documents `SET`](https://supabase.com/docs/guides/database/postgres/timeouts) for session mode. When Postgres refuses one of them, the connection still opens, and the log has a warning. On 2027-01-02, a check through the session pooler of the database online confirmed the limit, the end of a stuck connection, and that another program gets none of these settings. It imitated the silent network on the computer of the owner.

We rejected a limit for claims only, because the save of a paid reply could then still hang. We rejected `transaction_timeout` of Postgres, because it also ends a slow transaction whose commands each stay inside the limit.

## Considered options

- **Ordinary, sync calls.** The code is simpler to read. We rejected them because each request in progress holds a thread, and a long reply then holds it for minutes.
- **The `psycopg` driver.** It works in both forms. We rejected it because its async form does not work with Python's default event loop on Windows, where Suro is built. Its documentation said so on 2026-12-15.
- **SQLite for the tests.** It needs no Docker. We rejected it because a test can then pass on SQLite and fail on Postgres. The tests run on Postgres 17, in Docker, and the migrations make each test database.

## Consequences

- Every function that reaches the database is async. A later change to sync calls rewrites each one.
- A record can change between step 1 and step 5. Code that saves a result must check again what it depends on.
- `asyncpg` uses prepared statements. Supabase's shared pooler supports them in session mode, and not in transaction mode, as extracts of its documentation said on 2026-12-15. The first deployment uses session mode or a direct connection.
- A migration is written by Alembic from the models, and a person reads it before the commit. It is made and tried on a copy of the database: see ADR 0023.
- The code says "transaction" for work on the database. "Session" keeps its meaning from `GLOSSARY.md`.
