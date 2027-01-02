# Verify the findings of a review

Step 1 of `docs/agents/finish-ticket.md` says when to read this, which findings need a test, and which proven faults to fix.

1. Commit the branch, and start two fresh subagents at the same time, as in "Two verifiers".
2. Give each verifier its claims, with the location and the failure scenario, and the rules below. Leave out the reasoning of the reviewer and your opinion.
3. Until both verifiers have sent their final reports, edit nothing and run no test.
4. Copy the tests that you keep from the worktrees to the feature branch, and then remove the worktrees.
5. List for the owner the proven faults that you do not fix. List each UNCERTAIN finding under "Unproven", with what the verifier tried.

## Rules for a verifier

- For each finding, it reports CONFIRMED, with the test that fails for the reason in the claim, REJECTED, with the code or the test run that disproves it, or UNCERTAIN, with what it tried.
- It works only in its worktree. It edits only test files, and leaves each failing test in place. When it breaks the code for a moment to prove a weak test, it puts the code back at once.
- To prove a weak or missing test, it first searches the tests for the name of the code. Then it breaks the code once, and runs only the test files that reach that line. A test that hangs fails after 60 s, as `server/pytest.ini` sets. CI runs the rest.
- It checks only the findings that it got.

## Two verifiers

- Make one worktree for each: `git worktree add --detach .claude/worktrees/<ticket>-verify-1 HEAD`. Then one can break code while the other one tests.
- Give each one half of the claims, its own worktree, its own slot, its own folder for scripts, and the name of its own new test file.
- In Git Bash, one runs `pytest` only as `SURO_TEST_SLOT=1 uv run pytest -n 6 <file>`, and the other one with `SURO_TEST_SLOT=2`. More workers would need too many connections: see ADR 0018.
- Give one of them every claim that needs a browser test, also when these are more than half, because two runs of browser tests cannot go at the same time. When no claim is left for the other one, start only one verifier.
