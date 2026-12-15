# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision.
- **Pending work:** GitHub Issues.
- **Technical reference:** `docs/local/reference.md`.
- **Handoff context:** `HANDOFF.md`, overwritten each session.

## Checks and tests

- Run every check and every test with `uv run check.py` from the repo root. Docker must be running.
- Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.
- After a change to the server's API, run `npm run types` in `web/`, and commit `src/api.gen.ts`.
- Reach every outside service, and the clock, through `server/suro/outside.py`. No test makes a paid call.
- Never wait for an outside service inside a database transaction. See `docs/adr/0010-async-database-access-with-short-transactions.md`.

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
