# Write the handoff

`HANDOFF.md` stays on this computer, because Git ignores it. Do not stage it. It names the ticket and the pull request, and holds these parts:

- **Open decisions:** before a session ends, put each one in an open issue that fits, and link to it.
- **Left alone:** before you overwrite `HANDOFF.md` for another ticket, list each new fault of the app here for the owner, who accepts it or keeps it. Then move each one out of `HANDOFF.md`: an accepted fault to `docs/local/accepted-faults.md`, and a kept fault to a comment on the open issue that fits. Open a new issue only when none fits, and only for a fault that step 1 of `docs/agents/finish-ticket.md` allows.
- **Next steps:** write them so that they stay true after the merge: "If pull request 168 is merged, start #68." For the state of the branch, tell the next session to run `git fetch` and `git status -sb`.
- **Good to know:** only what the next session needs and no file of the repo says.

Two lists have their own files, so that the handoff stays short: a folder, a dump, or test data to keep goes in `docs/local/kept-files.md`, with the reason and the end date or ticket, and a check for the next retro goes in `docs/local/next-retro.md`.
