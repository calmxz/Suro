---
status: accepted
---

# The tests run on workers, and both test steps run at the same time

Each run of `pytest` uses `-n auto`, from `pytest-xdist`. `pytest.ini` sets it, and caps the workers at 12. The cap was 16 before 2026-12-25. Playwright runs the browser tests on up to 6 workers. Each worker has its own test databases, and each browser worker also has its own scripted server. The behavior tests and the browser tests run at the same time, after the quick steps. We chose this because the two test steps took about 95% of the check, and a ticket runs the check two or three times.

The agent decided this on 2026-12-21, in [Make the behavior tests faster, and run both test steps at the same time](https://github.com/calmxz/Suro/issues/133). The owner asked for a quicker check that stays safe, so the agent dropped a change to the disk settings of the database. That change also gave no gain.

The agent added the workers of the browser tests on 2026-12-25, in [Make the browser tests faster](https://github.com/calmxz/Suro/issues/153). The browser tests had grown from 55 to 193 in three days, and they took 433 s of a check of 444 s. No slow wait explained it: a test takes 1.8 s at the median, in many small requests.

## The decision

1. **One database for each worker.** `prepare_test_database` puts the worker's name before `_test`, so `suro_behavior_test` becomes `suro_behavior_gw0_test`. The same rule covers the database of the connection test and of the migration test. Without workers, as in `uv run pytest -n 0 <file>`, the names stay as they were.
2. **Both test steps at the same time.** They already used their own databases and ports. `check.py` keeps the output of each step, and prints it under the step's own heading after both steps have ended, so the two outputs never mix. A failed step prints all of its output. A passed step prints its last line.
3. **The quick steps still come first.** If one fails, the test steps do not run. `--part fast` of point 15 is the exception.
4. **The check prints its full time** as the last line of the time table.
5. **One scripted server for each browser worker.** The fixture in `web/browser-tests/worker.ts` starts the server, and builds the app with the address of that server. The index of the worker gives the ports, and the port gives the name of the database, such as `suro_browser_8010_test`. The tests of one file can run on different workers, so a test must not need an earlier test.
6. **The server stops when its input closes.** On Windows, a stop of the `uv` process leaves its Python process running, and that process holds the port. The input also closes when a worker crashes.
7. **CI runs up to 12 parts at the same time.** `uv run check.py --part server-1-of-4` runs every fourth behavior test, `--part browser-1-of-5` one fifth of the browser tests, `--part orders` and `--part server-orders` the random orders of points 12 and 13, and `--part rest` everything else. Without `--part`, the script runs everything but the random orders, so the list of checks stays in one place. The list of the parts is in `server/ci_parts.py`, and a test fails when a part is missing. Changed on 2026-12-27, from three jobs to six, and on 2026-12-30, to eight. The repo is public since then, so GitHub counts no minutes. On 2027-01-01, the owner chose four parts of the behavior tests and five of the browser tests, with a target of about 2 minutes: see "The times".
8. **A run takes its ports before it changes anything that another run can use.** A run of the browser tests holds port 4182 from the moment that it reads `web/playwright.config.ts` until its process ends. A worker takes the port of its app before it builds the app, and the scripted server takes its port before it makes its database again. When a port is in use, the run, the worker, or the server stops with an error that names the port, and the other one goes on. Added on 2026-12-26, in [A second run of the browser tests can disturb the first one](https://github.com/calmxz/Suro/issues/159).
9. **A run of pytest holds a lock in Postgres until it ends.** It takes the lock before it deletes a database. A second run stops at once, with a message that names the cause, unless it has a slot of its own: see point 10. With workers, only the run that starts them takes the lock. All runs without a slot share one lock, with workers or without them, because a test of the migrations uses the same database in both. The lock belongs to the database that `SURO_DATABASE_URL` names, so two runs with different values do not stop each other, although their test databases have the same names. Postgres frees the lock when the process of the run ends, also when it is killed. Two limits came out of a trial on Windows. A stop of `uv` alone leaves the run and its lock in place, until the tests end. When only the process that started the workers is killed, a worker goes on for about 5 s after the lock is free. Added on 2026-12-26, in [Make the tests and the size check fail only for a real fault](https://github.com/calmxz/Suro/issues/161).
10. **A run of pytest with a slot works beside another one.** The variable `SURO_TEST_SLOT`, a digit from 1 to 9, puts the slot in the name of the lock and of each test database, so `suro_behavior_gw0_test` becomes `suro_behavior_slot1_gw0_test`. Two runs with different slots use different databases, and so do a run with a slot and a run without one. A second run in the same slot stops as in point 9, and its message names the slot. Without the variable, the names and the lock stay as they were. Slots are for two verifiers at the same time, and since 2026-12-31 also for two subagents that build or review prototypes: see `docs/agents/verifier.md` and `docs/agents/choose-approach.md`. Added on 2026-12-26, in [Let two test runs of the server work at the same time](https://github.com/calmxz/Suro/issues/180).
11. **The full check of a ticket runs only in CI.** On the computer of the owner, an agent runs the quick checks and the tests that the change touched, and then it pushes. The branch rule of `main` needs the job "all checks", which passes only when every other job passes. The owner can still push to `main`, and code that goes there directly gets the full check on the computer first. The owner decided this on 2026-12-27, because the full check takes 4 minutes and the whole computer, and CI takes 2. Since 2026-12-31, `server/plant_bugs.py` is an exception, only when the owner asks for it: it runs all behavior tests on the computer for each planted bug that the closest tests miss.
12. **CI tries random orders of clicks and answers, for 30 seconds on a pull request, 60 seconds on `main`, and 5 minutes each night.** The library `fast-check` makes up the orders on the teaching screen, and cuts a failing one down to a few steps. The test decides when each request arrives and how it ends, and checks four rules on the way: see `web/browser-tests/order.ts`. Each run uses new orders. A failure prints what repeats it, and the fix adds that order as a normal test. The full check on a computer leaves this part out, because it needs time of its own after the browser tests, and CI also runs it on `main`. A longer run is started by hand. Added on 2026-12-30, in [Try random orders of clicks and answers on the teaching screen](https://github.com/calmxz/Suro/issues/217). The owner chose the 60 seconds and the new orders on 2026-12-29, and the 30 seconds and the nightly run on 2027-01-01. A rare fault is now more likely to show up only after the merge. When the nightly run in `orders.yml` fails, it opens an issue, or adds a comment to the open one.
13. **CI tries random orders of requests, for as long as in point 12.** The library Hypothesis makes up orders of the requests of the teaching, and sends some of them at the same moment. The test checks six rules after each order: see `server/tests/order_support.py`. Each run uses new orders. A failure prints the order, which is often not cut down for a race, and a command that runs it up to 50 times, because two requests at once do not always meet in the same way. The full check on a computer leaves this part out. Added on 2026-12-30, in [Try random orders of requests at the same moment on the server](https://github.com/calmxz/Suro/issues/228). The owner chose the 60 seconds and the fifth rule on that day, after a trial with 766 orders in a minute. The sixth rule, the side questions, and a pause after a claim came on 2026-12-31, in [A repeated side question can get "still working" in place of its reply](https://github.com/calmxz/Suro/issues/243). The pause opens the short moment between a claim and its reply, which about 370 orders without it did not hit.
14. **CI runs only the parts that a change can affect.** The first job of `check.yml` runs `server/ci_parts.py`, which compares the changed files, and not the title of the pull request, so a wrong title cannot skip a test. `--part rest` runs each time. A change of only documents, `prototypes/`, or `ocr/` runs nothing else, because no other test reads those files. A change of only `web/` leaves out the behavior tests and the random orders of requests. A change on the server runs every part, because the browser tests use the real server. This is a simple rule: it also runs them for a change of one server test. A Python file in which only comments differ needs no test. In a TypeScript file, this holds only for whole lines with `//` above the first template text and the first block comment of several lines, because the script does not parse TypeScript. When it is not sure, it runs the tests. The rule for documents came on 2026-12-30, and the others on 2027-01-01. The owner approved them on those days.
15. **`uv run check.py --part fast` needs no Docker.** It runs the checks and the fast behavior tests at the same time. `pytest --fast` leaves out each test that uses the fixture `database`, or that has the mark `database` or `slow`. Such a run has an address of a database that nothing answers, so a test that lacks its mark fails, and cannot delete a database of another run. It takes no lock either. Added on 2027-01-01.
16. **A behavior test that hangs fails after 60 s.** `pytest.ini` sets the limit with `faulthandler_timeout`, which pytest has built in, so it needs no package. Pytest prints where the test hangs and ends its worker. A new worker goes on with the other tests, but with `-n 0` the whole run ends. The limit also stops a loop that never gives control back, which a time limit inside the test cannot. The random orders of point 13 turn it off, because they run for longer on purpose. Added on 2027-01-01, after two runs with broken code hung for 30 and about 25 minutes in [List the tests that Suro can lose, and delete the ones that the owner approves](https://github.com/calmxz/Suro/issues/254).

## The times

All times are from the owner's computer, with 16 logical cores. The first table is from 2026-12-21.

| Step | Before | After |
|---|---|---|
| Behavior tests | 236 s, in one process | 49–65 s, on 16 workers |
| Browser tests | 104 s | 117–121 s, beside the behavior tests |
| The full check | 351 s | 128–132 s |

The behavior tests alone took 84 s on 4 workers, 63 s on 8, 46 s on 12, and 49 s on 16. The browser tests were then the longer step. They take 13–17 s more than when they run alone, because both steps share the computer.

On 2026-12-25, with 193 browser tests and 816 behavior tests, both steps ran at the same time with these workers:

| Browser workers | Behavior workers | Browser tests | Behavior tests |
|---|---|---|---|
| 8 | 10 | 139 s | 199 s |
| **6** | **12** | 163 s | 193 s |
| 4 | 14 | 205 s | 180 s |

The browser tests alone, on one worker, took 448 s. We chose 6 and 12, because the longer step decides the time of the check. With them, the full check took 191–214 s in four runs, and 444 s before.

A runner of CI has few cores, so more workers alone did not help there. The owner set the target of less than 5 minutes on 2026-12-25. These are the times of one run each, with the setup:

| Jobs in CI | Time | Minutes that GitHub counts |
|---|---|---|
| One, before the workers | 7 min 57 s | 8 |
| One, with the workers | 7 min 46 s | 8 |
| Two: the browser tests, and the rest | 5 min 20 s | 10 |
| **Three: two halves of the browser tests, and the rest** | 3 min 59 s | 11 |

On 2026-12-27, with 252 browser tests and 1,062 behavior tests, the owner set a target of 1 to 3 minutes for a run of CI. The check on the computer of the owner took 290 to 320 s, and a run of CI 183 to 203 s. A profile showed that a test of the gaps asked for the view of the teaching 44 times, at about 17 statements each, and that Playwright recorded a trace of every test. The helpers of the tests now wait for the judge and use the view that they have, each test empties the database in one statement, and the check records no trace.

| Run | Before | After |
|---|---|---|
| The full check, one run | 290–320 s | 228 s |
| CI, from the push to the end | 183–203 s | 115 s |

On 2027-01-01, with 327 browser tests and 1,587 behavior tests, a run of CI with eight parts took 153 to 193 s. With 12 parts, the first run took 122 s. On the computer of the owner, `--part fast` took 20.5 s.

## Considered options

- **Turn off the disk safety of the database:** `fsync=off`, `synchronous_commit=off`, and `full_page_writes=off`. We rejected it. It made no clear difference to the check: 127.8 s with it, and 131.2 s without it. On the behavior tests alone, it saved 0 s in one process and about 13 s on 16 workers. The same Docker database also holds the data of a normal start, and a crash of Docker could then lose or break it.
- **One process for `uv run pytest <file>`.** We chose this at first, because the start of the workers cost more than it saved for one file. The owner changed it on 2026-12-26. By then, `test_refused_verdict.py` took 45 s in one process and 15 s on workers, and only small files were slower: `test_guardrails.py` took 11 s and 16 s. A session had also lost 10 minutes to a run of many files in one process.
- **A list of servers in `playwright.config.ts`.** We rejected it. The config cannot see how many workers a run needs, so a run of one test would start every server.
- **Only the ports of the workers, with no port for the whole run.** We rejected it after a trial on 2026-12-26. Playwright empties `web/test-results` before any setup of ours, while the first run still writes there. Tests of the first run failed, their workers started again, and the second run took the ports that were free for that moment. The first run then failed 171 of 194 tests.
- **19 jobs in CI.** We tried it on 2026-12-27. A run took 72 s, but each job spent about 30 s on its setup, and the owner prefers fewer jobs.
- **Nix, to skip what did not change.** We rejected it on 2027-01-01. The setup of a part takes 7 to 25 s, and the tests take most of the rest. Nix also has no version for Windows without a Linux layer.
- **A test filter in which a model chooses the tests, as in e2e.** We rejected it on 2027-01-01. It can leave out the test that finds the fault, and it needs a key for a model in CI.

## Consequences

- A check makes one behavior database for each worker in Docker, plus a database for the connection test and for each test of the migrations, on the workers that run them. A later check with the same workers deletes and makes them again. A later check with fewer workers leaves the extra ones in Docker. The browser tests leave one database for each port in the same way.
- `-n auto` follows the computer, up to 12 workers, and the browser tests follow it up to 6. CI gets as many workers as its runner has cores. Each worker of both steps holds up to 5 connections, and Postgres allows 100. The two caps together allow 90, and the few other connections of the tests and of a normal start come on top, so a change of one cap needs a look at the other. The cap of the behavior tests is in `pytest.ini` and not in `check.py`, so that it also covers `uv run pytest` by hand. With `-n 0`, it does nothing.
- Two tests that run at the same time on different workers share nothing but Docker and the computer. A test that needs a fixed port or a fixed file would break this. The browser tests take their ports from the index of the worker, so two runs of them cannot go at the same time: the second one stops at its start. The same holds for two runs of pytest in the same slot, or without a slot.
- Slots separate the databases, but not the connections. Two runs with 12 workers each could need 120 connections, and Postgres allows 100. So `server/tests/conftest.py` limits a run with a slot to 6 workers, also when `-n` asks for more. `uv run check.py` runs alone, and nothing enforces that. A test that uses a database without `prepare_test_database` must take its name from `name_for_this_run`. The test of the first copy adds only `slot_suffix()`, so that its name without a slot stays as it was. No other test can use that name.
- The databases of a slot stay in Docker after the run, as the others do.
- When a test closes its client, it waits until every background task of the app has ended, on workers too. After 5 s, it cancels the tasks and fails. Each worker runs its tests one after the other, on its own database. Changed on 2026-12-22, in [ticket #128](https://github.com/calmxz/Suro/issues/128): before that, a judge call that still ran could save while the next test emptied the database.
