# Start a ticket

## Before the first edit

- Ask the owner every question that the ticket, the code, or a build cannot answer. If you have none, start.
- Say where the ticket, the spec, or an ADR has a better approach, with the reason and the extra cost. Leave out matters of taste.
- The three test places of ADR 0011 are agreed, so a test seam at one of them needs no question.

## After the first edit

Work through step 5 of `docs/agents/finish-ticket.md` without a stop. Stop only in these cases:

- Step 2 of that file needs `/security-review`, which the owner starts in a fresh session.
- You find a better approach, and the work would be thrown away. For any other better approach, build what the ticket says, and put the better approach first in your report.
- A high-risk change needs the owner's choice of a build, as `docs/agents/choose-approach.md` describes.
- The next step needs the owner's approval under "Guardrails" in `AGENTS.md`.

When something is unclear, choose the reading that fits the ticket best, and list each choice at the end, in your report. The most important ones also go under "What I decided" in the pull request. A small choice that you list does not stop a commit or a push to the feature branch.
