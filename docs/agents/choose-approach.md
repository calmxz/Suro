# Choose an approach

Do this before you build a ticket, and before you fix a proven finding.

## Set the risk level

The level comes from what can go wrong if the change is wrong, and not from its size. Look at what uses the code, and not only at the code that you edit.

| Level | What the change can affect | The owner |
|---|---|---|
| Low | Nothing that a learner relies on, and a revert undoes it: docs, tests, a refactor, a small fix on a screen | Merges |
| Medium | How the app behaves, where the ticket settles what it should do, and a revert undoes it fully | Reviews the evidence and the diff, and merges |
| High | A new paid call, a write or a deletion of learner data, a migration that changes rows, access, anything hard to undo, or new behavior for the learner that the ticket does not settle | Chooses the approach, reviews, and merges |

- Tell the owner the level and the reason before the first edit. When you are not sure, take the higher one.
- When the work turns out to be riskier, raise the level, and follow the new one from there.
- Each part of a ticket has its own level. The pull request takes the highest one.

## Find the recommended approach

1. Write the cause of the problem, or the need behind a feature, in one sentence.
2. Set the bar: turn the criteria into tests or checks that fail now.
3. List the approaches that could pass. Look first for one that the code, a library in use, or an open issue already covers.
4. Decide whether to build prototypes:
   - **Low:** choose from the code, without a prototype. Build prototypes only when the code cannot tell you which approach works.
   - **Medium:** build one for each approach that could really work, when there are two or more. When only one makes sense, say which others you ruled out and why.
   - **High:** build one for each approach that could really work, also when there is only one.

   Build each prototype on a local branch `try/<ticket>-<approach>`, and test it against the same bar. Do not push these branches. Try a migration only on a copy, as ADR 0023 describes. A paid call needs the same approval as always.
5. Recommend the simplest approach that passes. If the simplest one fails, take the next simplest one.
6. For a high level, stop and ask the owner, as "Ask about a high-risk change" describes. For a low or medium level, go on without asking.
7. Write the solution again on the feature branch. Do not merge or cherry-pick a `try/` branch. You can copy the tests of the bar.

**Simple** means the least code and the fewest new parts that fix the cause. The approach also covers the same fault in other places, breaks no ADR, and leaves no special case to remember. A workaround hides the symptom and leaves the cause. Use one only when the cause is out of reach, or when the real fix costs far more than the problem. Call it a workaround, and name the real fix and when it is worth doing.

## Ask about a high-risk change

Ask before you write on the feature branch. Give the owner:

1. The recommended approach, with its results and the reason.
2. Each other approach that passed, with its main tradeoff and when it is the better choice.
3. Each approach that failed, in one line.

When the ticket or an ADR already settles the approach, do not ask again, unless a prototype shows a better one. Record the owner's choice on the ticket, with the reason when they choose another approach than the recommended one.

## Report the choice

At every level, give the reason for the choice and the proof that it works: the cause, the approaches with the results of any prototypes, and the check that failed before and passes now. For a low level, a few lines are enough.
