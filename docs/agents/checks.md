# Check a change

## Quick checks on this computer

Before a push, run the test files that the change touched: `uv run pytest <files>` in `server/` or `ocr/`, and `npm run test:browser -- <file>` in `web/`. If they take more than about a minute, run the ones that cover the change best, and leave the others to CI. When these pass, you can push the feature branch.

After a test passes, run it again only when the code changed. Benchmark or compare old and new code only when the ticket asks for it. For a bug that is hard to reproduce, or a risky change such as a migration, check as much as the risk needs.

When a change has no test, such as a setting or a script, try it for real, and make it fail once on purpose. In the report, say what you did not verify.

## Compare with the live guide

When a ticket relies on an outside guide, such as a migration guide of Anthropic, compare the finished branch with it before the review:

1. Open the live page, and the pages that it links to for a point that the change touches. Do not use a bundled copy.
2. Go through every point of the guide, and write for each one: met, with the line of code, not met, or does not apply, with the reason.
3. Handle each point that is not met as a finding of a review.

## Look at a changed screen

When a ticket changes a screen, look at it before the review:

1. Take a screenshot at a wide and at a narrow width, with the scripted server of the browser tests, as the skill `run-suro` describes.
2. Look at the same screen with real replies, as "Look at real replies" in that skill describes, if a saved session shows it. In the report, say which session you looked at, or that none shows it.
3. Fix what looks wrong, in two rounds at most, and tell the owner where the last screenshots are.

## Go through it as the learner

When a fix or a feature changes what the running app does, also on the server, go through it in the browser as the learner, after the last fix: the steps that failed before, then one step further. Follow "Click through the app" in the skill `run-suro`.

## Propose a run of the test set of the judge

After a change to the judge, its prompt, its model, its effort level, or what it reads, propose a paid run of its test set to the owner. See `server/judge_set/README.md`.

## Propose a run of the test set of the tutor

After a change to the tutor's instructions, its notes for a side question or a new try, its model, or its effort level, propose a paid run of its test set to the owner. See `server/tutor_set/README.md`.

## The full check

The full check is CI on the pull request.

1. Push the branch, and open the pull request as a draft if there is none. Push when no review is running and no finding is open, because a new push stops the run before it.
2. Wait for the result, as "Verify after the last push" in `docs/agents/pull-request.md` describes. Meanwhile, click through the app as the learner, if the change needs it.
3. If CI fails, read `gh run view <id> --log-failed`, repeat the failed test here, and fix it. If the fix changes what a learner sees, click through it again.

Run the full check on this computer, with `uv run check.py` from the repo root, only for code that goes straight to `main`, or when CI does not work. It takes about 4 minutes, and Docker must be running. Make it the whole command, and edit nothing while it runs.
