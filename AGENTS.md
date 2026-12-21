# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision.
- **Pending work:** GitHub Issues.
- **Technical reference:** the file that it is about, such as `README.md`, `AGENTS.md`, or a file in `docs/agents/`.
- **Handoff context:** `HANDOFF.md`, overwritten each session. Git ignores it. It names the ticket and the pull request. For the state of the branch, the next session runs `git fetch` and `git status -sb`. "Good to know" holds only what the next session needs and no file of the repo says.

## Checks and tests

- Run every check and every test with `uv run check.py` from the repo root. Docker must be running.
- Before `uv run check.py`, run the test files that the change touched, and fix what fails: `uv run pytest <files>` in `server/`, and `npm run test:browser -- <file>` in `web/`.
- Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.
- After a change to the server's API, run `npm run types` in `web/`, and commit `src/api.gen.ts`.
- Outside services and the clock live behind the folder `server/suro/outside/`. End the database transaction before you wait for one: see ADR 0010.

## Finish a ticket

1. Run `mattpocock-skills:code-review` before the full check, and fix the findings. Then run `uv run check.py` once.
   - A fix that changes what the code does gets a test that fails without it.
   - A finding that asks for more than the ticket says goes to the owner, or is accepted with a reason.
2. Overwrite `HANDOFF.md`, and suggest the commands for a fresh session, with the reason: `/simplify` first, then the reviews. Write each command on its own line, because the owner sends one command in one message.
   - Small change: `/code-review low`. Add `/security-review` if it touches user input, learner data, or access.
   - Big change: `/code-review medium` and `/security-review`.
   - Change that adds a new paid call or a new write of learner data: `/code-review high` and `/security-review`. Suggest `ultra` only when a mistake is costly or hard to undo.
3. In the fresh session, run `/simplify`, and then the reviews. Fix each finding, then run `uv run check.py` once. `/code-review` hands back `(none)` when it finds nothing.
4. If the ticket adds or changes a paid call, ask the owner for one paid run, after the last code change. See `docs/agents/paid-run.md`.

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
