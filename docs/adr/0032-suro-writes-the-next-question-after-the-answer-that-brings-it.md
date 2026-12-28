---
status: accepted
---

# Suro writes the next question after the answer that brings it, in the background

When an answer in the final assessment is on the way, Suro asks one more question on the concept. It now writes that question after the verdict, so that the question asks for what the learner missed. The call runs in the background, and the learner goes on with the other questions of the objective.

Before, the first call wrote both questions, so the second one could not know the answer to the first. In the three sessions of [Run real sessions and set the numbers](https://github.com/calmxz/Suro/issues/61), it sometimes left out the missing part or stated it, and one accepted answer then gave mastery. [Ask for the missing part in the one more question](https://github.com/calmxz/Suro/issues/206) has the examples.

This replaces point 1 of ADR 0028, and it changes point 8. The owner decided points 1 to 3 on 2026-12-28, before the first edit. The other points are the agent's part.

## The decision

1. **The call starts as soon as the verdict is saved,** and the learner answers the other questions meanwhile. When no other question is left, the screen says that Suro is writing another question.
2. **Suro keeps no question in reserve.** A new question after a refused or a cut-off verdict is written in the same way. The rules of ADR 0026 and ADR 0028 on such a verdict stay the same.
3. **For the one more question, the question writer reads the earlier question, its mastery criterion, and the judge's reason.** The reason can quote the learner, so point 8 of ADR 0028 now holds for the first call only. The learner's whole answer does not go into the call.
4. **The instruction asks for each missing part, and forbids a question that states it.** The mastery criterion of the new question holds the missing part, and nothing that the learner already showed.
5. **Only a question that this answer brought can follow it.** Each question names the question that it follows. So a question from before the answer, such as a reserve of an older session, never gives mastery after a probe.
6. **The missing part stays until a verdict decides.** When Suro cannot check the answer to the one more question, the question after it asks for the same missing part.
7. **The claim of the call is on the answer,** and the save of the verdict writes it. While the call runs, no second one can start. After 25 minutes, the call counts as lost, as a call of the judge does.
8. **When the call fails, is lost, or the budget is used up, the learner gets the button "Get the question".** The concept stays undecided until then. A refused call makes the concept unavailable, as in point 2 of ADR 0028.
9. **A question that arrives after another answer decided the concept is dropped.** This happens on a procedure when the other question gets a reteach meanwhile.
10. **A new check of one concept follows the same rules,** as in point 4 of ADR 0029.

## Considered options

- **Keep the reserve only for a verdict that the judge refused or cut off.** The new question would then show at once. We rejected it because this happened in none of the 360 calls of the judge in the saved sessions, and the first call would write twice as many questions for it.
- **Write the question when the learner reaches it.** We rejected it because the learner would then wait each time, and not only when no other question is left.
- **Give the learner's whole answer to the question writer.** It would see a little more of what the learner showed. We rejected it because the text of the learner would then go straight into the call that writes the question and its criterion.

## Consequences

- Each one more question costs a call that reads the pages of the objective again. By an estimate from the sessions of #61, that is about 5 cents, and about 35 cents for each session.
- The learner waits only when the last question of an objective brings another one. By the same sessions, a short call of the question writer takes about 10 seconds.
- Code cannot see whether a question states the missing part. Only the instruction forbids it.
- If the judge asked for too much, the one more question asks for that too. [Issue 207](https://github.com/calmxz/Suro/issues/207) is about verdicts that are too strict.
- A session from before this change keeps its unused reserve questions in the database, and Suro never asks them.
