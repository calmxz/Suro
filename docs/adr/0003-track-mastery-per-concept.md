---
status: accepted
---

# Track mastery per concept, and give an objective no record of its own

Suro keeps one mastery record for each concept, for one learner and one material. An objective groups concepts for teaching, and its quiz gives one verdict for each concept. The objective holds no verdict and no state. Suro works out the progress of an objective from its concepts. We chose this because two records for the same understanding can disagree, and Suro then needs a rule for which one is right.

The decision was made on 2026-11-30 in [What does Suro track about a learner's mastery of a material?](https://github.com/calmxz/Suro/issues/8). That ticket holds the full rules and the points that are not verified.

## Considered options

- **A record for each objective and for each concept.** The quiz is one broad question, and its verdict is stored on the objective. This matches how a course marks a quiz. We did not choose it because a learner can pass the broad question while one concept in the objective is still a gap. The two records then disagree.
- **A record for each objective only.** We did not choose it because the judge was tested on one concept at a time, with one mastery criterion. A gap must also name the idea that the learner lacks, and an objective is too wide for that.

## Consequences

- A reader sees a course with objectives and quizzes, and can expect a mark for each objective. No such mark exists. "2 of 3" on the screen is a count of concepts.
- A quiz can still ask one broad question. Suro then judges the answer against each concept that the question covers. The judge is not yet tested on one answer that covers several concepts.
- Each quiz question of a concept needs a mastery criterion before its first check. Until 2026-12-03, a concept had one mastery criterion. A test then showed that one criterion does not serve two questions, and the owner chose a criterion for each question, as a trial. [Can the split write the mastery criteria in the same call?](https://github.com/calmxz/Suro/issues/31) has that decision. A second test passed the owner's line, and the trial became the decision on the same day. [Does a mastery criterion for each quiz question fix the second question?](https://github.com/calmxz/Suro/issues/32) has the result.
- When a learner asks for a change to an objective, the records of the concepts that change return to not checked.
- Mastery of a material is also worked out from the concepts. It needs every concept that is not skipped at mastery. Until 2026-12-02, this line also required a move on in the final assessment. The owner then made the final assessment optional, as a trial. [How does a tutoring session run from upload to mastery?](https://github.com/calmxz/Suro/issues/9) has the decision.
- A concept can have two quiz questions, by the same decision. The record of a concept then holds the latest verdict for each question, and the concept is a gap while either lacks a move on.
- A verdict in the final assessment never gives mastery. A move on there leaves a concept that is not checked as it is, and any other verdict makes the concept a gap. The owner decided this on 2026-12-03, as a trial, when the learner became able to start the final assessment early. [What does a tutoring session look like on screen?](https://github.com/calmxz/Suro/issues/10) has the decision.
- On 2026-12-08, the owner made the final assessment required again, as a trial. Mastery of a material needs a move on in the final assessment, or in a check after it, for every concept that is not skipped and not unavailable. This replaces the two points above that make the final assessment optional and that say it never gives mastery. The final assessment now opens only after every objective has had its quiz, so the early start is gone. A move on in the final assessment closes a gap that a quiz left. An answer there with no move on gets one more question, and the concept is a gap if that answer has no move on either. The decision of the ADR does not change: the record is still for each concept, and the latest verdict decides. [The review before the spec](https://github.com/calmxz/Suro/issues/1#issuecomment-7513991563) has the decision.
- Since 2026-12-05, a concept has a fifth state: unavailable. Suro cannot teach or check the concept, because the AI model refused the request. Mastery of a material then needs every concept that is not skipped and not unavailable at mastery. Before a concept becomes unavailable, the tutor writes a replacement concept from the same pages, as a trial. The replacement gets its own record, and it counts in place of the original. [What does Suro do when a model refuses a part of a material that a learner gave?](https://github.com/calmxz/Suro/issues/43) has the decision.
