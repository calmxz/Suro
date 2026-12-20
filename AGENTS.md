# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision.
- **Pending work:** GitHub Issues.
- **Technical reference:** the file that it is about, such as `README.md`, `AGENTS.md`, or a file in `docs/agents/`.
- **Handoff context:** `HANDOFF.md`, overwritten each session. Git ignores it. It names the ticket and the pull request. For the state of the branch, the next session runs `git fetch` and `git status -sb`. "Good to know" holds only what the next session needs and no file of the repo says.

## Checks and tests

- Run every check and every test with `uv run check.py` from the repo root. Docker must be running.
- Before `uv run check.py`, run the test files that the change touched, and fix what fails: `uv run pytest <files>` in `server/`, and `npm run test:browser -- <file>` in `web/`. The full check takes four minutes.
- Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.
- After a change to the server's API, run `npm run types` in `web/`, and commit `src/api.gen.ts`.
- Outside services and the clock live behind the folder `server/suro/outside/`. End the database transaction before you wait for one: see ADR 0010.

## Helper agents

- The ticket wins over the brief. The helper reports each rule of the ticket as built, or as not built and why.
- A brief gives the result that a user sees, and what must survive the change. It also gives what the main session already found: the rules of the ticket, the files to change, and the decisions. The helper does not look for them again. The brief points to `CODING_STANDARDS.md` and does not repeat it.
- When the work splits into files that do not overlap, give each part to its own helper, and start the helpers in one message. Use one helper when the work does not split.
- A helper checks its work with the format, lint, and type steps, on its own files only. It runs `uv run pytest` on the tests that it touched only when no other helper is running. The main session runs `uv run check.py` once, as "Finish a ticket" says.
- A helper that builds runs on Opus at medium effort. The main session writes the briefs and reads the results.
- A helper that applies a closed list of fixes runs on Sonnet. The list is closed when the brief names each file and each fix, quotes the code that each fix changes, gives the check that shows each fix, and leaves no decision open. A list that touches a paid call, learner data, or a transaction goes to Opus.
- When a Sonnet helper fails its checks, start a fresh Opus helper with the same brief and the report of the failure.
- A reviewer of `/simplify` runs on Opus. A reviewer of correctness, standards, the spec, or security runs on the model of the main session.
- When the main session passes on the review of a helper, it says that the helper read the code, and it lists each changed file that nobody read.

## Finish a ticket

1. Fix each weak point in the builder's report, accept it with a reason, or ask the owner.
2. Run `mattpocock-skills:code-review` before the full check, and fix the findings. Then run `uv run check.py` once.
   - A fix that changes what the code does gets a test that fails without it.
   - A finding that asks for more than the ticket says goes to the owner, or is accepted with a reason.
3. Overwrite `HANDOFF.md`, and suggest the commands for a fresh session, with the reason: `/simplify` first, then the reviews. Write each command on its own line, because the owner sends one command in one message.
   - Small change: `/code-review low`. Add `/security-review` if it touches user input, learner data, or access.
   - Big change: `/code-review medium` and `/security-review`.
   - Change that adds a paid call or writes learner data: `/code-review high` and `/security-review`. Suggest `ultra` only when a mistake is costly or hard to undo.
4. In the fresh session, run `/simplify`, and then the reviews. Give each list of fixes to fresh helper agents, and run `uv run check.py` once after them. `/code-review` hands back `(none)` when it finds nothing.
5. If the ticket adds or changes a paid call, ask the owner for one paid run, after the last code change. See `docs/agents/paid-run.md`.

## Pull requests

- Merge a feature branch into `main` with **Squash and merge**. This is the default.
- Use a **merge commit** only for a long-lived branch, or for a branch whose separate commits are deliberate and worth keeping for debugging.

## Agent skills

### Issue tracker

Issues live in GitHub Issues on `calmxz/Suro`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
