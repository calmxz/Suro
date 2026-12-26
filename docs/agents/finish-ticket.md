# Finish a ticket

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
