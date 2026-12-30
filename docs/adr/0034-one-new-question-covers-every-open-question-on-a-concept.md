---
status: accepted
---

# One new question covers every open question on a concept

A concept can have two open questions, of the quiz or of the final assessment. A new try counted for only one of them, and there are only two new tries. So one weak answer was enough to leave the concept open, even after a last answer that showed the whole idea. In most saved cases, both questions ask about one idea. [Leave no concept open after a right answer on the last try](https://github.com/calmxz/Suro/issues/213) has the case and the counts.

The owner decided points 1 to 3 on 2026-12-28. The third case of point 3, and points 4 to 7, are the agent's part.

This replaces the rule in point 3 of [ADR 0017](0017-a-new-try-is-one-question-of-the-tutor-and-the-judge-writes-the-learners-text.md) on the question that a new try counts for, and a part of point 6 of [ADR 0029](0029-tries-after-the-final-assessment-count-for-its-questions-and-a-new-check-repeats-it-for-one-concept.md). It also replaces a trial rule of [the spec](https://github.com/calmxz/Suro/issues/53): "A question for a new try counts for the quiz question whose last verdict was not move on. If both were not, the first one comes first."

## The decision

1. **A new try counts for every question of the concept that is open when the tutor writes it.** A question is open when its latest verdict is not a move on. The verdict on the answer becomes the latest verdict of each of them, so one move on closes them all.
2. **The rule is the same for ideas, and for procedures and calculations.** After the final assessment, one question can ask the learner to work something out and to say why.
3. **When a question stays open after a right answer, the screen shows its text.** This can still happen when the new question is from before this decision, when Suro never checked the other question, or when the new question took the place of one quiz question whose answer Suro could not check.
4. **A question with a move on keeps it.** It is not part of a later try.
5. **The tutor's note asks for each missing part, and says that a right answer closes all of them.** After a probe, the new question asks only for what is missing. After a reteach, it asks for the whole of what was asked. With one open question, the note does not speak of several parts. One sentence is an exception since 2026-12-30: after a message of the learner, the note says that the new question still asks for every open part. See point 6 of [ADR 0021](0021-suros-texts-follow-the-language-of-the-learner-or-the-material.md), which also has the counts.
6. **A new question after a refused or cut-off verdict covers the same questions as the one that it replaces.**
7. **`TryQuestion` keeps its first question where it was, and `also_counts_for` lists the IDs of the others.** The list is empty for each question from before this decision, so those still count for one.

8. **The note asks for a different kind of case than the earlier questions, when the material allows it.** The owner decided this on 2026-12-29, after the paid test. It holds for each new try, also with one open question. The note lists the other questions that the learner got on the concept, from the saved records, because the conversation after a pause can lack them. The note says that these questions never add a part to the new one.

## The result

The paid test ran on 2026-12-29 and cost $0.54. On 10 saved concepts with two open questions, 9 of 10 new questions asked for each missing part. The judge gave 10 of 10 complete answers a move on, and 10 of 10 answers that left out a part a probe. In 8 of 10 cases, the new question had the same kind of case as an earlier one. With point 8, that held for 5 of 10 new questions on five of those concepts, which had it each time before. The test is small, and one agent wrote the note, the answers, and the counts.

## Considered options

- **A right answer on the last try gives one more try for the question that is still open.** It is a small change of the rules. We did not choose it, because the concept can then take one more paid explanation, question, and verdict.
- **Leave the rule, because the final assessment asks about the concept again.** We did not choose it, because the learner answers right and still reads "Not yet". After the final assessment, nothing asks again by itself.
- **A table that links tries to questions.** The database would then check each ID. We did not choose it, because a list in the same row needs no join, and code deletes the questions only with the whole session.

## Consequences

- One lenient verdict now closes two questions. Before, it closed one. The final assessment asks about the concept again after the quiz, and nothing does after the final assessment.
- One question can now ask for two or more things, so it is longer, and an answer can miss one of them. A probe then leaves both questions open.
- When the tutor leaves a part out of the new question, a move on closes a question whose part nobody checked. No code can see this. After a probe or a reteach, the third try builds on the same question, so the part stays out of that one too. The owner accepted this for now on 2026-12-29.
- If the migration goes back, each new try counts for its first question only. The saved verdicts on quiz questions and the state of each concept stay. After the final assessment, code works out the verdicts from the tries, so a concept can then be explained while one of its questions counts as open. A new upgrade does not bring the links back.
