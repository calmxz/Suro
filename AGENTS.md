# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision. When the owner answers a question about a ticket, also post the answer as a comment on the ticket in the same turn, because the next session cannot see the chat.
- **Pending work:** GitHub Issues.
- **Technical reference:** the file that it is about, such as `docs/development.md`, `docs/deployment.md`, `AGENTS.md`, or a file in `docs/agents/`. `README.md` is for visitors.
- **Handoff context:** `HANDOFF.md`, overwritten each session. Git ignores it. It names the ticket and the pull request. Before a session ends, put each open decision in an open issue that fits, and link to it. Before you overwrite `HANDOFF.md` for another ticket, list each fault of the app under "Left alone" for the owner, who accepts it or keeps it. Add a kept fault as a comment on the open issue that fits. Open a new issue only when none fits. For the state of the branch, the next session runs `git fetch` and `git status -sb`. Write the next steps so that they stay true after the merge: "If pull request 168 is merged, start #68." "Good to know" holds only what the next session needs and no file of the repo says.

## Checks and tests

- Before you write or review code, read `CODING_STANDARDS.md`. It holds the rules that no check covers.
- **On this computer, only quick checks.** Before a push, run the test files that the change touched, and fix what fails: `uv run pytest <files>` in `server/` or `ocr/`, and `npm run test:browser -- <file>` in `web/`. If they take more than about a minute, run the ones that cover the change best, and leave the others to CI. The local commit hook runs `uv run check.py --part quick` when code is staged. When these pass, you can push the feature branch.
- **The full check is CI on the pull request.** It runs every check and every test in about 2 minutes. To start it, push the branch, and open the pull request as a draft if there is none. Push when no review is running and no finding is open, because a new push stops the run before it. Wait for the result with `gh pr checks <number> --watch` in the background. Meanwhile, click through the app as the learner, if the change needs it. If CI fails, read `gh run view <id> --log-failed`, repeat the failed test here, and fix it. If the fix changes what a learner sees, click through it again.
- Run the full check on this computer, with `uv run check.py` from the repo root, only for code that goes straight to `main`, or when CI does not work. It takes about 4 minutes, and Docker must be running. Make it the whole command, and edit nothing while it runs.
- After a test passes, run it again only when the code changed. Do not benchmark or compare old and new code unless the ticket asks for it. For a bug that is hard to reproduce, or a risky change such as a migration, check as much as the risk needs.
- A flaky test is a bug. When a test fails, and then passes with no change that explains it, find the cause and fix it before you go on.
- When you delete an existing test, or change what it expects, name the test and the reason in your report and in the pull request.
- When a ticket changes a screen, look at it before the review: take a screenshot at a wide and at a narrow width, with the scripted server of the browser tests, as the skill `run-suro` describes. Then look at the same screen with real replies, as "Look at real replies" in that skill describes, if a saved session shows it. In the report, say which session you looked at, or that none shows it. Fix what looks wrong, in two rounds at most, and tell the owner where the last screenshots are.
- When a fix or a feature changes what a learner can do, also go through it in the browser as the learner, after the last fix: the steps that failed before, then one step further. Follow "Click through the app" in the skill `run-suro`. Report what you saw.
- When a change has no test, such as a setting or a script, try it for real, and make it fail once on purpose. In the report, say what you did not verify.
- Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.
- To make a migration, follow "Change the structure of the database" in `docs/development.md`.
- After a change to the judge, its prompt, its model, its effort level, or what it reads, propose a run of its test set to the owner. The run costs money. See `server/judge_set/README.md`.
- Before you add a call of an outside service or of the clock, read ADR 0010 and ADR 0011.
- Before you create or change an online service, such as a bucket, a database, or a scheduled job, tell the owner three things: what it deletes for good, what it can cost at most and which limit stops it, and which data has no backup.

## Commands

- When you send several commands at once, start each one with `cd` to the full path of its folder. They share one shell, so a command without `cd` can run in the folder of another one.
- When the output of a command is cut off, read the rest before you draw a conclusion from it.

## Start a ticket

These rules are for a ticket with the label `ready-for-agent`.

- Ask the owner every question before the first edit. If you have none, start.
- Before the first edit, also say where the ticket, the spec, or an ADR has a better approach, with the reason and the extra cost. Leave out matters of taste. If you find one after the first edit, build what the ticket says, and put the better approach first in your report. Stop only when the work would be thrown away.
- After the first edit, work through step 2 of `docs/agents/finish-ticket.md` without a stop. When something is unclear, choose the reading that fits the ticket best. List each choice at the end. A small choice that you list does not stop a commit or a push to the feature branch.
- Stop only before a paid run other than the learner run of `docs/agents/finish-ticket.md`, or a step that is hard to undo and that the ticket does not name.
- The three test places of ADR 0011 are agreed. Do not ask the owner to confirm a test seam at one of them.

## Finish a ticket

Read `docs/agents/finish-ticket.md` when the code of a ticket is written, and before you start or handle a review: `mattpocock-skills:code-review`, `/simplify`, `/security-review`, or `/code-review`. It has the order of the reviews, the rules on which findings to prove and fix, the handoff, the paid run, the ticket row, and the steps after the merge. Read its step 6 when the owner says that a pull request is merged, and before you delete a work folder.

## Pull requests

- Before the first edit of a screen, and before you write or update a pull request, read `docs/agents/pull-request.md`. It says which proof the owner needs, such as screenshots, a video, or a chart, and what to verify after the last push.
- Merge a feature branch into `main` with **Squash and merge**. This is the default.
- Use a **merge commit** only for a long-lived branch, or for a branch whose separate commits are deliberate and worth keeping for debugging.

## Agent skills

### Issue tracker

Issues live in GitHub Issues on `calmxz/Suro`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Skills that only the owner starts

Use `claude-mem:do`, `claude-mem:build`, and `claude-mem:handoff` only when the owner types the command. The first two give the work to subagents and push without asking. The third replaces `HANDOFF.md` with a longer format.
