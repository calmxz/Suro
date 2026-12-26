# Suro

## Where information goes

These locations override any global rule.

- **Decisions:** `docs/adr/`, one numbered file per decision.
- **Pending work:** GitHub Issues.
- **Technical reference:** the file that it is about, such as `README.md`, `AGENTS.md`, or a file in `docs/agents/`.
- **Handoff context:** `HANDOFF.md`, overwritten each session. Git ignores it. It names the ticket and the pull request. Before a session ends, put each open decision in an open issue that fits, and link to it. Before you overwrite `HANDOFF.md` for another ticket, list each fault of the app under "Left alone" for the owner, who accepts it or keeps it. Add a kept fault as a comment on the open issue that fits. Open a new issue only when none fits. For the state of the branch, the next session runs `git fetch` and `git status -sb`. Write the next steps so that they stay true after the merge: "If pull request 168 is merged, start #68." "Good to know" holds only what the next session needs and no file of the repo says.

## Checks and tests

- Before you write or review code, read `CODING_STANDARDS.md`. It holds the rules that no check covers.
- Run every check and every test with `uv run check.py` from the repo root. Docker must be running. Make it the whole command. For the format, lint, and type checks alone, run `uv run check.py --part quick`. The local commit hook runs it when code is staged.
- Before `uv run check.py`, run the test files that the change touched, and fix what fails: `uv run pytest <files>` in `server/`, and `npm run test:browser -- <file>` in `web/`.
- Start `uv run check.py` when no review is running and no finding is open. Edit nothing while it runs.
- After a test passes, run it again only when the code changed. Do not benchmark or compare old and new code unless the ticket asks for it. For a bug that is hard to reproduce, or a risky change such as a migration, check as much as the risk needs.
- A flaky test is a bug. When a test fails, and then passes with no change that explains it, find the cause and fix it before you go on.
- When you delete an existing test, or change what it expects, name the test and the reason in your report and in the pull request.
- When a ticket changes a screen, look at it before the review: take a screenshot at a wide and at a narrow width, with the scripted server of the browser tests, as the skill `run-suro` describes. Fix what looks wrong, in two rounds at most, and tell the owner where the last screenshots are.
- When a fix or a feature changes what a learner can do, also go through it in the browser as the learner, after the last fix: the steps that failed before, then one step further. Follow "Click through the app" in the skill `run-suro`. Report what you saw.
- When a change has no test, such as a setting or a script, try it for real, and make it fail once on purpose. In the report, say what you did not verify.
- Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.
- To make a migration, follow "Change the structure of the database" in `README.md`.
- After a change to the judge, its prompt, its model, its effort level, or what it reads, propose a run of its test set to the owner. The run costs money. See `server/judge_set/README.md`.
- Before you add a call of an outside service or of the clock, read ADR 0010 and ADR 0011.

## Start a ticket

These rules are for a ticket with the label `ready-for-agent`.

- Ask the owner every question before the first edit. If you have none, start.
- Before the first edit, also say where the ticket, the spec, or an ADR has a better approach, with the reason and the extra cost. Leave out matters of taste. If you find one after the first edit, build what the ticket says, and put the better approach first in your report. Stop only when the work would be thrown away.
- After the first edit, work through step 2 of "Finish a ticket" without a stop. When something is unclear, choose the reading that fits the ticket best. List each choice at the end. A small choice that you list does not stop a commit or a push to the feature branch.
- Stop only before a paid run or a step that is hard to undo and that the ticket does not name.
- The three test places of ADR 0011 are agreed. Do not ask the owner to confirm a test seam at one of them.

## Finish a ticket

1. The code review of `/implement` comes before the full check, with no word limit on its two reports. Fix the findings, and then run `uv run check.py` once. For work without `/implement`, run `mattpocock-skills:code-review` yourself.
   - The only reviews are `mattpocock-skills:code-review` with its two reviewers, `/simplify`, `/security-review`, and `/code-review`. Start no other reviewer, also with ultracode on. The verifier below is the one exception. The next review in the list reads the fixes of the one before it.
   - A finding is a claim. A fault of the app is proven when a test fails for the reason that the finding gives. Write that test before the fix. A weak test is proven when it still passes after you break the code that it guards. A fault in a document or a name needs only a look at the text.
   - Fix a proven fault that a learner can meet in ordinary use, or whose test shows lost saved work, a second paid call, or a hole in access. For each other finding, leave the code alone, and list what must happen at once for a learner to meet it.
   - **Verifier:** when a review leaves five or more findings that need a test, start one fresh subagent to verify them all in one batch. Give it each claim, its location, and its failure scenario, without the reasoning of the reviewer or your opinion.
     - For each finding, it reports CONFIRMED, with the test that fails for the reason in the claim, REJECTED, with the code or the test run that disproves it, or UNCERTAIN, with what it tried.
     - It edits only test files, and leaves each failing test in place. It checks only the findings that it got.
     - Until it reports, edit nothing and run no test. A second run of the tests stops while another one works.
     - Then apply the rules here on which proven faults to fix. List the rest for the owner, with each UNCERTAIN finding.
   - After you prove a finding, look for the same fault in the rest of the change.
   - When a review finds a fault that a fix caused, list every way that code can end, and then write one rule for all of them.
   - When a fix needs a new design, write the failing tests first. Try each design against them in a scratch copy before you recommend one.
   - Write the test for each finding that claims lost saved work, a second paid call, or a hole in access, however rare it looks.
   - Report each finding as proven, with the name of the test and the line that failed, as not proven, when a test did not show it, or as not tested, with the reason. When you fix only part of a finding, report the rest as its own finding.
   - When a fix of a `/code-review` finding changes the design, run `/code-review medium` once more, handle its findings, and then stop.
   - Fix a proven finding without asking when one approach is clearly the best, also when the fault is older than the branch. Give the fix its own commit and name it in the report, so that the owner can undo it.
   - Ask the owner first when a fix is hard to undo, such as a change of saved rows, or when more than one approach is good.
2. Overwrite `HANDOFF.md`, and suggest the commands for a fresh session, with the reason: `/simplify` first, then the reviews. `/code-review` goes last, because `/security-review` ends with its report and cannot go on to the full check. Write each command on its own line, because the owner sends one command in one message.
   - By default: `/code-review medium --include-nits`. Add `/security-review` if the change is big, or touches user input, learner data, or access.
   - High-risk change, which adds a paid call, a write of learner data, or a migration that changes rows: `/code-review high --include-nits` and `/security-review`. Suggest `ultra` only when a mistake is costly or hard to undo.
3. In the fresh session, run `/simplify`, and then the reviews. Before `/simplify` changes something that the ticket names, read the brief. The brief wins unless the owner agrees. Handle each finding as in step 1, then run `uv run check.py` once. `/code-review` hands back `(none)` when it finds nothing. Each review adds its name, the commit that it read, and its result to `HANDOFF.md`. `/security-review` does this before its report, because the report ends its turn.
4. If the ticket adds or changes a paid call, ask the owner for one paid run, after the last code change. See `docs/agents/paid-run.md`.
5. After the last review and its check, run `uv run ticket_rows.py add <ticket>` in `server/`, with the proven findings of each review and the corrections of the owner. When a fault shows up after the merge, run it again with `--after-merge`. For its options, run it with `--help`.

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

### Skills that only the owner starts

Use `claude-mem:do`, `claude-mem:build`, and `claude-mem:handoff` only when the owner types the command. The first two give the work to subagents and push without asking. The third replaces `HANDOFF.md` with a longer format.
