# Verify the findings of a review

Read this when five or more findings of one review need a test. Step 1 of `docs/agents/finish-ticket.md` says which findings those are, and which proven faults to fix.

1. For five findings, start one fresh subagent for all of them in one batch. From six, start two at the same time, as in "Two verifiers".
2. Give each verifier its claims, with the location and the failure scenario. Leave out the reasoning of the reviewer and your opinion.
3. Give it the rules below.
4. Until every verifier has sent its final report, edit nothing and run no test.
5. Apply the rules of step 1 on which proven faults to fix. List the other proven ones for the owner. An UNCERTAIN finding is not proven, so list it under "Unproven" with what the verifier tried.

## Rules for a verifier

- For each finding, it reports CONFIRMED, with the test that fails for the reason in the claim, REJECTED, with the code or the test run that disproves it, or UNCERTAIN, with what it tried.
- It edits only test files, and leaves each failing test in place. When it breaks the code for a moment to prove a weak test, it puts the code back at once.
- To prove a weak or missing test, it first searches the tests for the name of the code. Then it breaks the code once, and runs only the test files that reach that line, with `timeout 90` before the command, because broken code can make a test hang. CI runs the rest.
- It checks only the findings that it got.

## Two verifiers

- Give each one half of the claims, its own slot, and the name of its own new test file.
- In Git Bash, one runs `pytest` only as `SURO_TEST_SLOT=1 uv run pytest -n 6 <file>`, and the other one with `SURO_TEST_SLOT=2`. More workers would need too many connections: see ADR 0018.
- Give one of them every claim that needs a browser test, or that needs the code to be broken for a moment, also when these are more than half. When no claim is left for the other one, start only one verifier.
- Broken code would also break the tests of the other one. So this verifier leaves the claims that need broken code for last, and stops before them with a first report. When the other one has sent its final report, tell this one to go on.
