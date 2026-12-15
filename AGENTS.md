# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision.
- **Pending work:** GitHub Issues.
- **Technical reference:** `docs/local/reference.md`.
- **Handoff context:** `HANDOFF.md`, overwritten each session.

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
