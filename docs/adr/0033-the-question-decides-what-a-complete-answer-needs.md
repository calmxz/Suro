---
status: accepted
---

# The question decides what a complete answer needs, and the criterion is a guide

The judge denied short, correct answers because the mastery criterion named something that the question did not ask for, or because it wanted more words on a point that the answer already made. It also accepted answers that left out a part of the question that the criterion did not name. The learner sees only the question, so the question must decide. [Make the verdicts ask only for what the question asks](https://github.com/calmxz/Suro/issues/207) has the examples and their causes.

This replaces the decision to keep `system("v4")` word for word, in ADR 0004, ADR 0015, and ADR 0017. The owner decided points 1 to 4 on 2026-12-28, before the first edit. The other points are the agent's part.

## The decision

1. **The judge finds the parts that the question asks for, before it reads the criterion.** The answer must show those parts, and nothing else. The criterion helps the judge to understand each part. Point 5 has the one case in which the criterion or the pages say what the parts are.
2. **A criterion holds each part that the question asks for, and nothing that it does not ask for.** `CRITERION_RULE` in `split.py` says so. The split, the change of the objectives, and the question writer use it, and so does the tutor for the question of a new try.
3. **The pages come first in the judge's message, with a cache marker after them.** The name of the concept follows the marker. So each answer on the same pages can read the stored copy, also for another concept.
4. **The new prompt had to pass limits that were fixed before any run.** On the 351 old answers: no wrong move on, and at most 4 wrong denials. On the 19 new ones, by the majority of three runs: at most 2 of the 11 complete answers denied, and at most 2 of the 8 others accepted.
5. **The prompt says what some kinds of question ask for.**
   - A question on why a statement holds also asks about a limit in it, such as "above minimum average variable cost". If the reason is only a convention, it is enough to name what people do.
   - A question that asks for all the members of a group, such as conditions or steps, asks for each member that the criterion or the pages give. So here the pages can add a part that the criterion leaves out.
   - A question that asks for things that support a point, such as reasons or similarities, needs enough of them, and not each one.
   - A question that asks for a fact needs that fact, and not only a wider one that contains it.
   - A question on a case needs a right result with a right reason.
6. **The cache marker stays only if the ledger shows that it saves money.** The owner set this condition. By a calculation from the ledger of #61, it saves $0.04 to $0.07 for each session when each answer takes 2 minutes longer than there. In the learner run of 2026-12-28, the pages of 5 judge calls cost $0.0072 in place of $0.0111, so the owner decided to keep the marker.

## The result

| | Old prompt | New prompt |
|---|---|---|
| 351 old answers, wrong move ons | 0 of 210 | 0 of 210 |
| 351 old answers, wrong denials | 2 of 141 | 0 of 141 |
| 19 new answers, majority of three runs, complete ones denied | 9 of 11 | 1 of 11 |
| 19 new answers, majority of three runs, others accepted | 2 of 8 | 1 of 8 |

The prompt had five versions. The fourth passed too, in the run `2026-12-28-1`, but it denied three correct answers to one question, because they did not name every similarity that the pages give. The fifth is the one in use, and its run is `2026-12-28-2`. The runs with three repeats are not in the repo. [The comments on #207](https://github.com/calmxz/Suro/issues/207) have their results.

On the 205 other saved answers of #61, on which nobody tuned the prompt, 15 verdicts changed, and all of them became a move on.

The new rule for the criterion ran once in the split on each of the three materials of #61, and once in the question writer on one objective of each. The agent then read 69 criteria, 36 old and 33 new, in a mixed list that did not name the rule. Of the old ones, 4 clearly asked for more than the question and 3 left out a part. Of the new ones, none asked for more and 1 left out a part.

## Considered options

- **Change only the judge.** We rejected it because a criterion that asks for too much would stay in every new session, and the question writer reads it for the one more question.
- **Change only the rule for the criterion.** We rejected it because the judge wanted more words also where the criterion was right.
- **Put the marker after the pages, and leave the name of the concept before them.** The words of the prompt would stay the same. By a calculation from the ledger of #61, the first session then loses money when each answer takes 2 minutes longer.

## Consequences

- The prompt was tuned on the 19 answers, so the result on them is better than on new answers. The 205 other answers have no verdict of the owner, so they show what changed, and not what is right.
- The agent that wrote the rule also read the 69 criteria, and each call ran once. No test covers the criterion that the tutor writes for a new try.
- The sessions from before this change keep their criteria. The judge now reads them as a guide.
- A write to the cache costs 1.25 times the normal price. Pages that only one answer reads within 5 minutes cost more than before.
- After a change to the system text, a test fails until someone puts in the new hash. It is a reminder to run the test set again.
