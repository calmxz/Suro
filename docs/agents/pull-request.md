# Show the proof in a pull request

The owner reviews from the pull request, and wants to see what changed without running the app. Use the template of the skill `mattpocock-skills:pr`, and put this proof under "Evidence", before the list of checks.

End the title with the number of the ticket, such as `(#72)`. The squash commit keeps the title, and `ticket_rows.py` finds the lines of the ticket by it.

Keep the text short, so that the owner can review it in a few minutes:

- **Summary:** one diagram and at most 100 words. Describe the final change, and leave out its history, such as what a review found and the hashes of commits.
- **Whole text:** at most 300 words that show, without the diagrams and the collapsed block. "How it works now" and "What I decided" do not count either. Before you post it, run `uv run pr_words.py <file>` in `server/`, on a copy without these two.
- **Approach:** give the risk level, the chosen approach, and the reason in one or two sentences, as `docs/agents/choose-approach.md` describes.
- **Collapsed block:** one `<details>` block at the end of "Evidence", with the summary line "Acceptance criteria and changed tests". It holds the table of the ticket, the table of the approaches if you compared some, and the details of changed tests. Leave an empty line after the `<summary>` line, because GitHub does not show the table without it.
- **Always visible:** the pictures, "How it works now", "What I decided", "Try it yourself", and "Not verified".

Show the proof that fits the change:

- **A changed screen:** a before and an after screenshot of the same state, side by side in a table. Add the narrow width when its layout changed too. One sentence above them says what the learner just did. Number each place that changed in the pictures, and say that the marks are not part of the app. A small table says what each mark shows before and after.
- **A path of several steps:** one screenshot for each step, in order.
- **A rule, a flow, or a state that changed:** a Mermaid diagram of before and after.
- **Numbers that changed, such as a cost, a time, or a score:** a Mermaid chart or a table, with how you measured them and the number of runs.
- **A change with no screen:** the lines of the test that failed before the change, and the same test passing after it. For a script or a setting, the command and its output.
- **A change only to tests:** break the code that the test guards, and show the lines of the test that fail. Then restore the code, and show the test passing.
- **A cleanup that keeps the behavior:** the existing tests that cover the code, passing with no edit. If a test had to change, name it and give the reason.
- **The ticket:** in the collapsed block, a table with one row for each acceptance criterion, and its proof: the name of the test, the picture, or the output. Write "not verified", with the reason, for a criterion that has no proof.
- **How it works now:** when the change affects what a learner sees or what Suro saves, a table of 3 to 5 rows: what the learner does, and what Suro does. Start with what the owner might not expect, such as something that is lost, deleted, or still wrong. Give the same table in chat when the pull request is ready.
- **What I decided:** up to 5 of the choices that the owner did not make, with the hardest one to undo first. Do not record a choice of yours as a decision of the owner.
- **Try it yourself:** one to three steps that show the change in the app, when the owner can see it there.
- **Not verified:** end the visible text of "Evidence" with one line that names each criterion that is not verified and what nobody tried, with the reason, or says that nothing is left. Add the kind of fault that could still pass every test.

Give each picture and chart a caption that says what to look at. Choose the few that show the point of the ticket, and not every state.

## Take and attach the pictures

1. Take the before screenshot before the first edit of the screen. If you missed it, take it from a worktree of `main`.
2. Show real replies of the AI, as "Pictures with real replies" below describes. Use the scripted server of the skill `run-suro` only for a state that a real call cannot produce on purpose, such as a failed reply or a refusal, and say so in the caption.
3. For the marks, add red outlines and labels to the page in the temporary test `look.spec.ts` of the skill `run-suro`, with `page.evaluate`, just before the screenshot. On a real session, add them in the browser in the same way. Do not change the app for them.
4. Look at each picture before you attach it. It must show no name, email, or local path.
5. Write `![what it shows](./before.png)` in the body, and give each file to `gh pr create` or `gh pr edit` with `--attach`. `gh` uploads the file and corrects the link.
6. Open the pull request, and make sure that each picture and diagram shows. When a later fix changes a screen in a picture, replace the picture.

### Pictures with real replies

Use material 19, "How the Greenhouse Effect Works". The owner approved it for public pictures. The repo is public, so a picture of any other material in `suro_dev` needs the approval of the owner: ask for it in your first report.

1. If a learner run on material 19 shows the change, use its pictures. Replace scripted pictures that are already in the pull request.
2. If a saved session shows the change, take the pictures with `npm run look:real`, as the skill `run-suro` describes. This costs nothing.
3. If no saved session shows it, make the real call on the branch, as "Do a paid run" in `docs/agents/paid-run.md` describes, but without a new copy of `suro_dev`. You can spend up to $0.10 for each ticket without asking, also above the monthly budget of `suro_dev`, with `server_25.py` of `docs/local/kept-files.md`. Report the cost.
4. Use the same session and the same words of the learner before and after. Take the before picture with the code of `main`, and do not pay for the same reply twice.

If material 19 is past the state that you need, ask the owner. `docs/local/kept-files.md` names a dump with an earlier state.

## Verify after the last push

1. Run `gh pr checks <number> --watch` in the background, and wait for its result. Do not tell the owner that the pull request is ready before all checks pass. Then mark it as ready with `gh pr ready <number>`.
2. If only the owner can fix the cause of a failed check, such as a billing limit, say so with the exact step.
3. Compare the text of the pull request with the last commit: the commit that the full check passed on, the names of the tests, and the pictures.

## Merge

Merge a feature branch into `main` with **Squash and merge**. Use a **merge commit** only for a long-lived branch, or for a branch whose separate commits are deliberate and worth keeping for debugging.
