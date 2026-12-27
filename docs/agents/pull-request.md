# Show the proof in a pull request

The owner reviews from the pull request, and wants to see what changed without running the app. Use the template of the skill `mattpocock-skills:pr`, and put this proof under "Evidence", before the list of checks.

- **A changed screen:** a before and an after screenshot of the same state, side by side in a table. Add the narrow width when its layout changed too.
- **A path of several steps:** one screenshot for each step, in order.
- **A change with no screen:** the lines of the test that failed before the change, and the same test passing after it. For a script or a setting, the command and its output.
- **Try it yourself:** one to three steps that show the change in the app, when the owner can see it there.

Give each picture a caption that says what to look at. Choose the few pictures that show the point of the ticket, and not every state.

## Take and attach the screenshots

1. Take the before screenshot before the first edit of the screen. If you missed it, take it from a worktree of `main`.
2. Use the scripted server, as the skill `run-suro` describes. The repo is public, so a screenshot with real replies or a material of the owner needs the approval of the owner first.
3. Look at each picture before you attach it. It must show no name, email, or local path.
4. Write `![what it shows](./before.png)` in the body, and give each file to `gh pr create` or `gh pr edit` with `--attach`. `gh` uploads the file and corrects the link.
5. Open the pull request, and make sure that each picture shows.
6. When a later fix changes a screen in a picture, replace the picture.
