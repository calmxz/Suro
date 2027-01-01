# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`. When the owner answers a question about a ticket, also post the answer on the ticket in the same turn, because the next session cannot see the chat.
- **For visitors:** `README.md`.

## Read at the moment

- **Before you ask about or edit a ticket with the label `ready-for-agent`:** `docs/agents/start-ticket.md`.
- **Before you build a ticket or fix a proven finding:** `docs/agents/choose-approach.md`. It says which choices are yours. It overrides the global rule to ask before you commit a choice that the owner has not made.
- **Before you write or review code, a test, or a migration, or change a dependency:** `CODING_STANDARDS.md`.
- **Before the first edit of a screen, before you write or update a pull request, and before you suggest how to merge it:** `docs/agents/pull-request.md`.
- **When a change is written, before its review and its push:** `docs/agents/checks.md`.
- **When the code of a ticket is written, and before you start or handle a review (`mattpocock-skills:code-review`, `/simplify`, `/security-review`, or `/code-review`):** `docs/agents/finish-ticket.md`. Read its step 6 when the owner says that a pull request is merged, and before you delete a work folder.
- **Before you write `HANDOFF.md`, and before a session ends:** `docs/agents/write-handoff.md`.

## Guardrails

- Get the owner's approval before a paid run, other than the learner run of `docs/agents/finish-ticket.md` and the picture calls of `docs/agents/pull-request.md`, and before a step that is hard to undo and that the ticket does not name.
- Before you create or change an online service, such as a bucket, a database, or a scheduled job, tell the owner what it deletes for good, what it can cost at most and which limit stops it, and which data has no backup.
- Before code goes straight to `main`, run the full check on this computer, as `docs/agents/checks.md` describes.
- Use `claude-mem:do`, `claude-mem:build`, and `claude-mem:handoff` only when the owner types the command.

## Commands

- When you send several commands at once, put each one in parentheses with the full path of its folder: `(cd <full path> && <command>)`. They share one shell, and a bare `cd` moves it for the others, so auto mode sends them back.
- Start a command that you expect to take more than 10 minutes with `timeout` and twice your estimate, such as `timeout 50m <command>`, and tell the owner when it should end. If you have no result at that time, look at its progress.
- When output is cut off, read the rest before you draw a conclusion.

## Agent skills

- **Issue tracker:** GitHub Issues. See `docs/agents/issue-tracker.md`.
- **Triage labels:** see `docs/agents/triage-labels.md`.
- **Domain docs:** `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.
