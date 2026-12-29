# Finish a ticket

1. The code review of `/implement` comes before the full check, with no word limit on its two reports. Fix the findings, and then push the branch once for the full check, which is CI on a draft pull request: see "The full check" in `docs/agents/checks.md`. For work without `/implement`, run `mattpocock-skills:code-review` yourself.
   - **Verifier:** when a review ends, first count the findings that need a test, and write the number in your next message. From five, do not test them yourself: follow `docs/agents/verifier.md`.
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
2. Overwrite `HANDOFF.md`, as `docs/agents/write-handoff.md` describes, and suggest the commands for a fresh session, with the reason: `/simplify` first, if the ticket needs it, then the reviews. `/code-review` goes last, because `/security-review` ends with its report and cannot go on to the full check. Write each command on its own line, because the owner sends one command in one message.
   - `/simplify` only when the ticket adds 100 or more lines of app code. Count them with `git diff --numstat main...HEAD -- server/suro web/src ':!*.gen.ts'`.
   - By default: `/code-review medium --include-nits`. Add `/security-review` if the change is big, or touches user input, learner data, or access.
   - High-risk change, which adds a paid call, a write of learner data, or a migration that changes rows: `/code-review high --include-nits` and `/security-review`. Suggest `ultra` only when a mistake is costly or hard to undo.
3. In the fresh session, run the commands that step 2 chose. Before `/simplify` changes something that the ticket names, read the brief. The brief wins unless the owner agrees. Handle each finding as in step 1. Then push once for the full check. If a finding waits for the owner, ask first, and push after the answer and its fix. When CI is green, mark the pull request as ready. `/code-review` hands back `(none)` when it finds nothing. Each review adds its name, the commit that it read, and its result to `HANDOFF.md`. `/security-review` does this before its report, because the report ends its turn.
4. After the last code change and its full check, run the real AI once, if the ticket needs it. See `docs/agents/paid-run.md`.
   - **Learner run,** only when the scripted AI of the tests cannot show whether the change works. Then follow "Do a learner run". Aim at about $0.10. The owner allows up to $0.50 for each such ticket, so do not ask.
     - Run it when the ticket changes what the AI writes or reads in a session, such as an instruction to the tutor or the judge, when it changes how the teaching, the quiz, or a new try moves on after a reply of the AI, or when it adds words that must fit a text of the AI beside them.
     - Do not run it for a change of style, layout, keys, or fixed words that stand alone, for a change on the server that a learner does not see, or for work outside a session.
     - A ticket without a run is still covered by the learner run before each deployment: see `docs/deployment.md`.
     - In the report, say in one sentence why you ran it or not. When you are not sure, do not run it, and ask the owner in the report.
   - **Paid run,** when the ticket adds or changes a paid call that the learner run does not reach: ask the owner for one.
   - **Test set of the judge,** when the ticket changes the judge, its prompt, its model, its effort level, or what it reads: propose a paid run of it to the owner. See `server/judge_set/README.md`.
   - Check each fault that the learner reports against the saved reply and the code. Handle a fault of the code as a finding of step 1. List a fault in the text of a model for the owner, with the number of tries. After a fix, run the learner again only on the step that failed, and only with what is left of the $0.50.
5. After the last review and its check, run `uv run ticket_rows.py add <ticket>` in `server/`, with the proven findings of each review, also `--finding learner-run=N` after a learner run, and the corrections of the owner. When a fault shows up after the merge, run it again with `--after-merge`. For its options, run it with `--help`.
6. When the owner says that the pull request is merged:
   - Confirm it with `gh pr view <number> --json state,mergeCommit`. Then switch to `main` and pull.
   - If the ticket has a migration, run `uv run migrate.py apply suro` in `server/`. It writes a dump first. Compare the number of rows before and after.
   - Delete the local branch and the branch on GitHub, when the last commit of the branch is the one that was merged. Keep each branch that a document names.
   - Before you delete a work folder, search the open issues and their comments for the number of the ticket: `gh search issues "<number>" --repo calmxz/Suro --state open --match body,comments`. Read each hit. When an issue needs a file of the folder, move the file to `docs/local/`, and name its new place on the issue. When you ask the owner to approve the deletion, name what the folder holds that exists nowhere else, and which open issue needs it.
   - Update `HANDOFF.md` for the next ticket.
