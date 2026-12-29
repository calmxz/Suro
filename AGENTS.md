# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`. When the owner answers a question about a ticket, also post the answer as a comment on the ticket in the same turn, because the next session cannot see the chat.
- **Pending work:** GitHub Issues.
- **Technical reference:** the file that it is about, such as `docs/development.md`, `docs/deployment.md`, `AGENTS.md`, or a file in `docs/agents/`. `README.md` is for visitors.
- **Handoff context:** `HANDOFF.md`, overwritten each session. When you continue from it, get the state of the branch with `git fetch` and `git status -sb`. Before you write it, and before a session ends, read `docs/agents/write-handoff.md`.

## Checks and tests

- Before you write or review code, a test, or a migration, or add a package, read `CODING_STANDARDS.md`.
- When a change is written, before its review and before you push it, read `docs/agents/checks.md`. It covers the quick checks, CI, and how to look at a changed screen.
- Code that goes straight to `main` first passes the full check on this computer, as `docs/agents/checks.md` describes.
- After a test passes, run it again only when the code changed. Do not benchmark or compare old and new code unless the ticket asks for it. For a bug that is hard to reproduce, or a risky change such as a migration, check as much as the risk needs.

## Online services

Before you create or change an online service, such as a bucket, a database, or a scheduled job, tell the owner three things: what it deletes for good, what it can cost at most and which limit stops it, and which data has no backup.

## Commands

- When you send several commands at once, start each one with `cd` to the full path of its folder. They share one shell, so a command without `cd` can run in the folder of another one.
- When the output of a command is cut off, read the rest before you draw a conclusion from it.

## Start a ticket

Before you ask a question or make an edit for a ticket with the label `ready-for-agent`, read `docs/agents/start-ticket.md`. After the first edit, stop only in these cases:

- You find a better approach, and the work would be thrown away.
- The next step is a paid run other than the learner run of `docs/agents/finish-ticket.md`.
- The next step is hard to undo, and the ticket does not name it.

## Finish a ticket

Read `docs/agents/finish-ticket.md` when the code of a ticket is written, and before you start or handle a review: `mattpocock-skills:code-review`, `/simplify`, `/security-review`, or `/code-review`. Read its step 6 when the owner says that a pull request is merged, and before you delete a work folder.

## Pull requests

Before the first edit of a screen, and before you write or update a pull request or suggest how to merge it, read `docs/agents/pull-request.md`.

## Agent skills

### Issue tracker

Issues live in GitHub Issues on `calmxz/Suro`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Skills that only the owner starts

Use `claude-mem:do`, `claude-mem:build`, and `claude-mem:handoff` only when the owner types the command. The first two give the work to subagents and push without asking. The third replaces `HANDOFF.md` with a longer format.
