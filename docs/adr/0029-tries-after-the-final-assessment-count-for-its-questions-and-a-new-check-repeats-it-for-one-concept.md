---
status: accepted
---

# Tries after the final assessment count for its questions, and a new check repeats it for one concept

After the final assessment, the learner closes each gap with "Work on this now". The final assessment counts as the first try, so the concept gets two new tries. When they are used up, or when the session is complete, the learner can ask for a new check of one concept. A new check has the form of the final assessment, for that concept only. We chose this because a session could otherwise stay in progress forever, and because one set of rules then covers the final assessment and each later check.

The owner decided points 1 to 4 on 2026-12-26, at the start of the work on [Close the last gaps and check a concept again](https://github.com/calmxz/Suro/issues/68), and did not object to points 5 to 7. The other points are the agent's part.

## The decision

1. **A gap from the final assessment gets two new tries,** whatever the quiz used. This replaces the last sentence of point 12 of ADR 0028.
2. **When the tries are used up, the learner can ask for a new check.** Suro also offers the full explanation, and the learner can ask for either one first. A gap in the check gives two new tries again, with no fixed number of rounds. The spec offers a check only in a complete session.
3. **The question writer writes the questions of a new check.** It does not see the teaching conversation, and it gets every earlier question as text to avoid.
4. **A new check follows the rules of the final assessment:** one question, two for a procedure or a calculation, and one more after a probe.
5. **A complete session stays complete while a check runs.** Only a gap at the end of the check makes it in progress again.
6. **After the final assessment, a try counts for a question of it, and not for a quiz question.** The concept is at mastery when the latest answer on each of these questions got a move on. If both questions of a procedure had none, both need one. Since 2026-12-29, one new try counts for both: see [ADR 0034](0034-one-new-question-covers-every-open-question-on-a-concept.md). This replaces the second sentence of point 9 of ADR 0028.
7. **After the final assessment, nothing of the quiz counts any more:** no answer that Suro could not check, and no open question of an earlier try.
8. **A refusal in a check follows the rules of the final assessment.** The concept becomes unavailable, also if it was explained before. "Try again" goes on with the check.
9. **When Suro never checked one question of a procedure, no try counts for it.** This happens when the other question got a reteach, and Suro could not check the answer to this one or could not write it. After a move on for the other question, the learner gets a new check.
10. **No check starts while Suro can still read an answer of a new try again.** Otherwise a late verdict could use up the tries that the check gives.
11. **Each question of the final assessment has the number of its check.** 1 is the final assessment. A check has its result when the record of the concept has a later time than the start of the check.

## Considered options

- **Three new tries.** We rejected it because the first hint would then say less than the learner needs.
- **Only the tries that the quiz left.** We rejected it because some sessions could then never be complete.
- **Tries that never run out.** We rejected it because the full explanation would have no clear moment.
- **The tutor writes the question of a check.** It costs less. We rejected it because a tutor that has just taught a concept can write an easier question.
- **Always one question in a check.** We rejected it because a procedure could then pass with no explanation of why it works.
- **A link from each new try to a quiz question, as before.** We rejected it because a concept can have no quiz question, or only questions with a move on.

## Consequences

- A check costs one call of the question writer, and one call of the judge for each answer. Since 2026-12-28, each question that an answer brings costs one more call of the question writer: see ADR 0032.
- A learner can ask for a check again and again. Only the learner allowance limits it.
- A learner who starts a check in a complete session must answer it before other work on the material, because no button ends it.
- A question of an earlier try that the learner left open is lost when the final assessment decides the concept.
- The migration cannot go back while a new try after the final assessment exists.
