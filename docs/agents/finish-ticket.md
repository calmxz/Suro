# Finish a ticket

1. The code review of `/implement` comes before the full check, with no word limit on its two reports. Fix the findings, and then run `uv run check.py` once. For work without `/implement`, run `mattpocock-skills:code-review` yourself.
   - **Verifier:** when a review ends, first count the findings that need a test, and write the number in your next message. From five, do not test them yourself: start one fresh subagent to verify them all in one batch. From six findings, start two, as below. Give a verifier each of its claims, with the location and the failure scenario, without the reasoning of the reviewer or your opinion.
     - For each finding, it reports CONFIRMED, with the test that fails for the reason in the claim, REJECTED, with the code or the test run that disproves it, or UNCERTAIN, with what it tried.
     - It edits only test files, and leaves each failing test in place. When it breaks the code for a moment to prove a weak test, it puts the code back at once. It checks only the findings that it got.
     - Until every verifier has sent its final report, edit nothing and run no test.
     - **Two verifiers:** start them at the same time. Give each one half of the claims, its own slot, and the name of its own new test file.
       - In Git Bash, one runs `pytest` only as `SURO_TEST_SLOT=1 uv run pytest -n 6 <file>`, and the other one with `SURO_TEST_SLOT=2`. More workers would need too many connections: see ADR 0018.
       - Give one of them every claim that needs a browser test, or that needs the code to be broken for a moment, also when these are more than half. When no claim is left for the other one, start only one verifier.
       - Broken code would also break the tests of the other one. So this verifier leaves the claims that need broken code for last, and stops before them with a first report. When the other one has sent its final report, tell this one to go on.
     - Then apply the rules here on which proven faults to fix. List the rest for the owner, with each UNCERTAIN finding.
   - The only reviews are `mattpocock-skills:code-review` with its two reviewers, `/simplify`, `/security-review`, and `/code-review`. Start no other reviewer, also with ultracode on. The two exceptions are the verifier above and the learner of step 4. The next review in the list reads the fixes of the one before it.
   - A finding is a claim. A fault of the app is proven when a test fails for the reason that the finding gives. Write that test before the fix. A weak test is proven when it still passes after you break the code that it guards. A fault in a document or a name needs only a look at the text.
   - Fix a proven fault that a learner can meet in ordinary use, or whose test shows lost saved work, a second paid call, or a hole in access. For each other finding, leave the code alone, and list what must happen at once for a learner to meet it.
   - After you prove a finding, look for the same fault in the rest of the change.
   - When a review finds a fault that a fix caused, list every way that code can end, and then write one rule for all of them.
   - When a fix needs a new design, write the failing tests first. Try each design against them in a scratch copy before you recommend one.
   - Write the test for each finding that claims lost saved work, a second paid call, or a hole in access, however rare it looks.
   - Report each finding as proven, with the name of the test and the line that failed, as not proven, when a test did not show it, or as not tested, with the reason. When you fix only part of a finding, report the rest as its own finding.
   - When a fix of a `/code-review` finding changes the design, run `/code-review medium` once more, handle its findings, and then stop.
   - Fix a proven finding without asking when one approach is clearly the best, also when the fault is older than the branch. Give the fix its own commit and name it in the report, so that the owner can undo it.
   - When a fix would remove or weaken something that the ticket asks for, leave the code alone and ask the owner.
   - Ask the owner first when a fix is hard to undo, such as a change of saved rows, or when more than one approach is good.
2. Overwrite `HANDOFF.md`, and suggest the commands for a fresh session, with the reason: `/simplify` first, then the reviews. `/code-review` goes last, because `/security-review` ends with its report and cannot go on to the full check. Write each command on its own line, because the owner sends one command in one message.
   - By default: `/code-review medium --include-nits`. Add `/security-review` if the change is big, or touches user input, learner data, or access.
   - High-risk change, which adds a paid call, a write of learner data, or a migration that changes rows: `/code-review high --include-nits` and `/security-review`. Suggest `ultra` only when a mistake is costly or hard to undo.
3. In the fresh session, run `/simplify`, and then the reviews. Before `/simplify` changes something that the ticket names, read the brief. The brief wins unless the owner agrees. Handle each finding as in step 1, then run `uv run check.py` once. `/code-review` hands back `(none)` when it finds nothing. Each review adds its name, the commit that it read, and its result to `HANDOFF.md`. `/security-review` does this before its report, because the report ends its turn.
4. After the last code change and its full check, run the real AI once, if the ticket needs it. See `docs/agents/paid-run.md`.
   - **Learner run,** when the ticket changes what a learner reads or does in a session: follow "Do a learner run". The owner allows up to $0.50 for each ticket, so do not ask. This is a trial since 2026-12-26.
   - **Paid run,** when the ticket adds or changes a paid call that the learner run does not reach: ask the owner for one.
   - Check each fault that the learner reports against the saved reply and the code. Handle a fault of the code as a finding of step 1. List a fault in the text of a model for the owner, with the number of tries. After a fix, run the learner again only on the step that failed, and only with what is left of the $0.50.
5. After the last review and its check, run `uv run ticket_rows.py add <ticket>` in `server/`, with the proven findings of each review, also `--finding learner-run=N` after a learner run, and the corrections of the owner. When a fault shows up after the merge, run it again with `--after-merge`. For its options, run it with `--help`.
