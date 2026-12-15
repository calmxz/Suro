# Coding standards

The reviewer reads this file. It holds only the rules that need judgement, because `uv run check.py` covers the rest.

## Limits and slow waits

When code checks a limit and then waits for an outside service, it records its claim in the same transaction as the check. Without that record, two requests at the same moment both pass the check, and both make a paid call. A behavior test sends the two requests at once, and counts the calls.
