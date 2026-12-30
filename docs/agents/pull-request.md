# Show the proof in a pull request

The owner reviews from the pull request, and wants to see what changed without running the app. Use the template of the skill `mattpocock-skills:pr`, and put this proof under "Evidence", before the list of checks.

Keep the text short, so that the owner can review it in a few minutes:

- **Summary:** one diagram and at most 100 words. Describe the final change, and leave out its history, such as what a review found and the hashes of commits.
- **Whole text:** at most 300 words that show, without the diagrams and the collapsed block.
- **Collapsed block:** put the table of the ticket and the details of changed tests in one `<details>` block at the end of "Evidence", with the summary line "Acceptance criteria and changed tests". Leave an empty line after the `<summary>` line, because GitHub does not show the table without it.
- **Always visible:** the pictures, "Try it yourself", and "Not verified". Name a criterion that is not verified there too, and not only in the collapsed block.

Show the proof that fits the change:

- **A changed screen:** a before and an after screenshot of the same state, side by side in a table. Add the narrow width when its layout changed too. Without help, the owner cannot see a small difference, so also give:
  - One sentence above the pictures that says what the learner just did.
  - Numbered marks with short labels in the pictures, at each place that changed and at what the learner just did. Say that the marks are not part of the app.
  - A small table with one row for each mark that changed, and what it shows before and after.
- **A path of several steps:** one screenshot for each step, in order. When the point is movement or timing, such as a reply that arrives or a click that is refused, use a video of 30 seconds or less.
- **A rule, a flow, or a state that changed:** a Mermaid diagram of before and after.
- **Numbers that changed, such as a cost, a time, or a score:** a Mermaid chart or a table, with how you measured them and the number of runs.
- **A change with no screen:** the lines of the test that failed before the change, and the same test passing after it. For a script or a setting, the command and its output.
- **A change only to tests:** break the code that the test guards, and show the lines of the test that fail. Then restore the code, and show the test passing.
- **A cleanup that keeps the behavior:** the existing tests that cover the code, passing with no edit. If a test had to change, name it and give the reason.
- **The ticket:** in the collapsed block, a table with one row for each acceptance criterion, and its proof: the name of the test, the picture, or the output. Write "not verified", with the reason, for a criterion that has no proof.
- **Try it yourself:** one to three steps that show the change in the app, when the owner can see it there.
- **Not verified:** end the visible text of "Evidence" with one line that names what nobody tried, with the reason, or says that nothing is left.

Give each picture, video, and chart a caption that says what to look at. Choose the few that show the point of the ticket, and not every state.

## Take and attach the pictures

1. Take the before screenshot before the first edit of the screen. If you missed it, take it from a worktree of `main`.
2. Use the scripted server, as the skill `run-suro` describes. When the saved session of material 19, "How the Greenhouse Effect Works", shows the change with real replies, put its pictures first, because they are easier to follow than "Concept C1". The owner approved this material for public pictures. The repo is public, so a picture of any other material in `suro_dev` needs the approval of the owner: ask for it in your first report.
3. For a video, add `test.use({ viewport: { width: 1280, height: 844 }, video: { mode: 'on', size: { width: 1280, height: 844 } } })` to the temporary test `look.spec.ts`. Add `await page.waitForTimeout(1500)` after each step, because the scripted server answers at once. End the test with `await page.close()` and then `await page.video()?.saveAs(<path>.webm)`.
4. For the marks, add red outlines and labels to the page in `look.spec.ts`, with `page.evaluate`, just before the screenshot. Do not change the app for them.
5. Look at each picture before you attach it. It must show no name, email, or local path.
6. Write `![what it shows](./before.png)` in the body, and give each file to `gh pr create` or `gh pr edit` with `--attach`. `gh` uploads the file and corrects the link.
7. Open the pull request, and make sure that each picture, video, and diagram shows.
8. When a later fix changes a screen in a picture, replace the picture.

## Verify after the last push

1. Run `gh pr checks <number> --watch` in the background, and wait for its result. Do not tell the owner that the pull request is ready before all checks pass. Then mark it as ready with `gh pr ready <number>`.
2. If a check fails, read its log. Fix a fault of the change. If only the owner can fix the cause, such as a billing limit, say so with the exact step.
3. Compare the text of the pull request with the last commit: the commit that the full check passed on, the names of the tests, and the pictures.

## Merge

Merge a feature branch into `main` with **Squash and merge**. Use a **merge commit** only for a long-lived branch, or for a branch whose separate commits are deliberate and worth keeping for debugging.
