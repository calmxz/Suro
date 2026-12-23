---
status: accepted
---

# The behavior tests run on workers, and both test steps run at the same time

`uv run check.py` runs the behavior tests with `pytest -n auto`, from `pytest-xdist`. `pytest.ini` caps the workers at 16. Each worker has its own test databases. The behavior tests and the browser tests run at the same time, after the quick steps. We chose this because the two test steps took about 95% of the check, and a ticket runs the check two or three times.

The agent decided this on 2026-12-21, in [Make the behavior tests faster, and run both test steps at the same time](https://github.com/calmxz/Suro/issues/133). The owner asked for a quicker check that stays safe, so the agent dropped a change to the disk settings of the database. That change also gave no gain.

## The decision

1. **One database for each worker.** `prepare_test_database` puts the worker's name before `_test`, so `suro_behavior_test` becomes `suro_behavior_gw0_test`. The same rule covers the database of the connection test and of the migration test. Without workers, as in `uv run pytest <file>`, the names stay as they were.
2. **Both test steps at the same time.** They already used their own databases and ports. `check.py` keeps the output of each step, and prints it under the step's own heading after both steps have ended, so the two outputs never mix. A failed step prints all of its output. A passed step prints its last line.
3. **The quick steps still come first.** If one fails, the test steps do not run.
4. **The check prints its full time** as the last line of the time table.

## The times

All times are from the owner's computer, with 16 logical cores, on 2026-12-21.

| Step | Before | After |
|---|---|---|
| Behavior tests | 236 s, in one process | 49–65 s, on 16 workers |
| Browser tests | 104 s | 117–121 s, beside the behavior tests |
| The full check | 351 s | 128–132 s |

The behavior tests alone took 84 s on 4 workers, 63 s on 8, 46 s on 12, and 49 s on 16. The browser tests are now the longer step. They take 13–17 s more than when they run alone, because both steps share the computer.

## Considered options

- **Turn off the disk safety of the database:** `fsync=off`, `synchronous_commit=off`, and `full_page_writes=off`. We rejected it. It made no clear difference to the check: 127.8 s with it, and 131.2 s without it. On the behavior tests alone, it saved 0 s in one process and about 13 s on 16 workers. The same Docker database also holds the data of a normal start, and a crash of Docker could then lose or break it.
- **`-n auto` in `pytest.ini`.** We rejected it, so that `uv run pytest <file>` stays one process. For one file, the start of 16 workers costs more than it saves.

## Consequences

- A check makes one behavior database for each worker in Docker, plus a database for the connection test and for each test of the migrations, on the workers that run them. A later check with the same workers deletes and makes them again. A later check with fewer workers leaves the extra ones in Docker.
- `-n auto` follows the computer, up to 16 workers. CI gets as many workers as its runner has cores. Each worker holds up to 5 connections, and Postgres allows 100, so the cap keeps the check under that limit on a larger computer. The cap is in `pytest.ini` and not in `check.py`, so that it also covers `uv run pytest -n auto` by hand. Without `-n`, it does nothing.
- Two tests that run at the same time on different workers share nothing but Docker and the computer. A test that needs a fixed port or a fixed file would break this. No test needs one today.
- When a test closes its client, it waits until every background task of the app has ended, on workers too. After 5 s, it cancels the tasks and fails. Each worker runs its tests one after the other, on its own database. Changed on 2026-12-22, in [ticket #128](https://github.com/calmxz/Suro/issues/128): before that, a judge call that still ran could save while the next test emptied the database.
