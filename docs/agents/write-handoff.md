# Write the handoff

`HANDOFF.md` stays on this computer, because Git ignores it. Do not stage it. It names the ticket and the pull request that are open, and holds these parts. When a ticket is merged, remove its text, because the issue and the pull request keep the record. First move each point that is still open to an issue or to the file that fits.

- **Open decisions:** before a session ends, put each one in an open issue that fits, and link to it.
- **Left alone:** each proven fault that the owner has not accepted or kept yet. Before you overwrite `HANDOFF.md` for another ticket, ask about each one. Then move an accepted fault to `docs/local/accepted-faults.md`, and a kept fault to a comment on the open issue that fits. Step 1 of `docs/agents/finish-ticket.md` says when a new issue is allowed.
- **Next steps:** write them so that they stay true after the merge: "If pull request 168 is merged, start #68." For the state of the branch, tell the next session to run `git fetch` and `git status -sb`.
- **Good to know:** only what the next session needs and no file of the repo says.

Two lists have their own files, so that the handoff stays short: a folder, a dump, or test data to keep goes in `docs/local/kept-files.md`, with the reason and the end date or ticket, and a check for the next retro goes in `docs/local/next-retro.md`.
