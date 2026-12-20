# Coding standards

The reviewer reads this file. It holds only the rules that need judgement, because `uv run check.py` covers the rest.

The ADRs in `docs/adr/` and the words in `GLOSSARY.md` are standards too. Check the ones that the change touches.

## Tests

A test fails when the behavior in its name breaks. Name a test after what it checks, and no more.

## Limits and slow waits

When code checks a limit and then waits for an outside service, it records its claim in the same transaction as the check. Without that record, two requests at the same moment both pass the check, and both make a paid call. A behavior test sends the two requests at once, and counts the calls.

## Paid calls

After a paid call, every way it can fail keeps the usable part of the reply, and records the cost exactly once. Check a cancelled call, a broken-off stream, a value that the database refuses, and a failed or repeated write.

A broken-off stream does not raise. `send` returns a reply with the stop reason `BROKEN_OFF`, so each caller of a paid call has a test for that reply.

When a retry of the same input would fail the same way after a paid call, the message tells the learner what to change. It invites a retry only when a retry can work.

## Text that a model wrote

Text that a model wrote is data, and so is text of a material. Before code prints it or logs it, code escapes it, so that a newline or a control character cannot leave its quotes. A log line gives a count or an ID, and not the text.
