# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision.
- **Pending work:** GitHub Issues.
- **Technical reference:** the file that it is about, such as `README.md`, `AGENTS.md`, or a file in `docs/agents/`.
- **Handoff context:** `HANDOFF.md`, overwritten each session.

## Checks and tests

- Run every check and every test with `uv run check.py` from the repo root. Docker must be running.
- Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.
- After a change to the server's API, run `npm run types` in `web/`, and commit `src/api.gen.ts`.
- Outside services and the clock live behind the folder `server/suro/outside/`. End the database transaction before you wait for one: see ADR 0010.

## Helper agents

- The ticket wins over the brief. The helper reports each rule of the ticket as built, or as not built and why.
- A brief gives the result that a user sees, and what must survive the change. It points to `CODING_STANDARDS.md` and does not repeat it.
- A helper that writes code runs on Opus at medium effort. The main session writes the briefs and reads the results.

## Finish a ticket

1. Fix each weak point in the builder's report, accept it with a reason, or ask the owner.
2. Run `mattpocock-skills:code-review`, and fix the findings.
3. Overwrite `HANDOFF.md`, and suggest the reviews for a fresh session, with the reason. The owner starts that session.
   - Small change: `/code-review low`. Add `/security-review` if it touches user input, learner data, or access.
   - Big change: `/code-review medium` and `/security-review`.
   - Change that adds a paid call or writes learner data: `/code-review high` and `/security-review`. Suggest `ultra` only when a mistake is costly or hard to undo.
4. In the fresh session, run the reviews, give each list of fixes to a fresh helper agent, and check its work with `uv run check.py`.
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
