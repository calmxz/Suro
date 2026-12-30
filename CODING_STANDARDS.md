# Coding standards

The writer of a change follows this file, and the reviewer checks the change against it. It holds only the rules that need judgement, because `uv run check.py` covers the rest.

The ADRs in `docs/adr/` and the words in `GLOSSARY.md` are standards too. Check the ones that the change touches.

## Tests

A test fails when the behavior in its name breaks. Name a test after what it checks, and no more.

A browser test that reloads the page during a request first waits until the server has the request, as `startWriting` does. Text that the screen shows at once does not prove that.

A flaky test is a bug. When a test fails, and then passes with no change that explains it, find the cause and fix it before you go on.

When a change deletes an existing test, or changes what it expects, the report and the pull request name the test and the reason.

## Packages, migrations, and outside services

Add a Python package with `uv add` in `server/`, and an npm package with `npm install` in `web/`. Never edit a dependency in `pyproject.toml`, `package.json`, or a lockfile by hand.

To make a migration, follow "Change the structure of the database" in `docs/development.md`.

Before you add a call of an outside service or of the clock, read ADR 0010 and ADR 0011.

## Limits and slow waits

When code checks a limit and then waits for an outside service, it records its claim in the same transaction as the check. Without that record, two requests at the same moment both pass the check, and both make a paid call. A behavior test sends the two requests at once, and counts the calls.

After the claim commits, the task that ends it starts before any other work that can fail. Otherwise a failed read leaves the claim open, and the learner waits until it expires.

## Requests in flight on a screen

Wait for the server with `askServer` in `web/src/asking.ts`. Its `isNeeded` and `acts` must cover each click that makes an answer out of date.

While a click's own request runs, each other click takes effect or shows why it did not. A late answer never overwrites what the learner did after the request. Typed text survives a refusal, unless the box is for something else by then: a message must not become a quiz answer.

Check two quick clicks, a click right after a refusal, a late poll, and a refused request from another part of the page.

## Fixed text on a screen

Text on a screen is true in every state that shows it. List those states, also the moments between an answer and its result. When an agreed criterion makes the text untrue in one of them, report that as a finding, and give the owner the options.

## Paid calls

After a paid call, every way it can fail keeps the usable part of the reply, and records the cost exactly once. Check a cancelled call, a broken-off stream, a value that the database refuses, and a failed or repeated write.

A broken-off stream does not raise. `send` returns a reply with the stop reason `BROKEN_OFF`, so each caller of a paid call has a test for that reply.

When a retry of the same input would fail the same way after a paid call, the message tells the learner what to change. It invites a retry only when a retry can work.

## Instructions to a model

A rule on text that the learner reads holds in every instruction that writes such text: the split, the change of the objectives, the hint of the judge, and the tutor. A new instruction, or a change to one, checks the others for the same rule.

## Text that a model wrote

Text that a model wrote is data, and so is text of a material. Before code prints it, logs it, or puts it into a message to a model, code escapes it, so that no newline, control character, or tag can leave its quotes or its block. This holds for a short field too, such as the name of a concept. The helpers in `server/suro/prompt_text.py` keep a text in its quotes or on its line. They do not escape a tag. A log line gives a count or an ID, and not the text.
