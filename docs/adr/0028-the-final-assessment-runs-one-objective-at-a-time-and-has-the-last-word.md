---
status: accepted
---

# The final assessment runs one objective at a time, and its result has the last word on a concept

After every objective has had its quiz, the learner starts the final assessment. One call of the question writer writes the new questions of one objective, plain code shows them one after another, and the judge reads each answer in the background. When the questions of the objective are over, plain code records the results, and they decide the state of each concept. We chose one objective at a time because the learner can stop between two of them, and because the question writer then reads only the pages of that objective.

The spec decided the rules, in [the comment on the final assessment](https://github.com/calmxz/Suro/issues/53#issuecomment-7686189132). ADR 0003 and ADR 0004 hold their history. The owner decided points 1 to 4 on 2026-12-26, at the start of the work on [Take the final assessment](https://github.com/calmxz/Suro/issues/67), and did not object to points 5 to 9. The owner also decided points 17 and 18, on 2026-12-28. The other points are the agent's part.

## The decision

1. **The first call also writes a question in reserve for each question.** The one more question after a probe then shows at once, with no wait and no second call that can fail. The new question after a refused verdict uses the reserve too. When the reserve is used up, the learner asks for another question with a button. Since 2026-12-28, Suro writes each of these questions after the answer that brings it, and keeps no reserve: see ADR 0032.
2. **If a model refuses the call of the question writer, each concept of that call becomes unavailable.** "Try again" on one of them asks for questions on that concept only. So one refused idea does not hold the others, and the final assessment goes on. This follows points 3 and 9 of ADR 0026. A mark on the concept says that the refusal was in the final assessment, so that "Try again" does not teach a concept that Suro taught already.
3. **The words for a session with every quiz and no final assessment are "The final assessment is next".** The screen names each open idea there. At the end, it gives a count, such as "You explained 27 of 30", and the name of each open idea.
4. **The list of sessions says "Complete" for a complete session.**
5. **Each of the two questions on a procedure or a calculation can get its own one more question.**
6. **No button pauses the final assessment.** The screen says that the learner can stop, as in a quiz: see point 5 of ADR 0022.
7. **The verdicts show when the questions of the objective are over,** and the judge does not change. Suro asks each first question, also after a reteach on the other question of the same concept. Otherwise a missing question would tell the verdict. Each answer gets its verdict before the results come. When Suro could not check an answer, the next question says so, as after each refusal.
8. **The question writer gets every message of the tutor on the objective, as text to avoid.** No turn says which concept it explains. The call holds no word of the learner. Since 2026-12-28, the call for the one more question holds the reason of the judge, which can quote the learner: see ADR 0032.
9. **A verdict on an answer from before the final assessment does not change its result.** An answer to a new try after it does: see ADR 0029. A late refusal of the quiz judge does not make the concept unavailable either.
10. **The questions and the answers have their own tables.** A quiz answer always belongs to a saved quiz question (since ADR 0029, an answer to a new try after the final assessment belongs to a question of it), and the rules of the quiz and of the tries read all of them. The record of a concept holds the time when the final assessment decided it. Everything else is worked out from the saved questions and answers.
11. **The questions and answers join the tutor conversation of their objective,** with the state "assessment". So every other act of the learner on the material is refused while a question is open, and the tutor sees them when the learner later works on a gap.
12. **The judge gets the one more question as the second try.** Its hint then names the missing part. A refusal from before the probe does not count on that try, as in point 7 of ADR 0026. The questions of the final assessment count as none of the three tries. Since 2026-12-26, the final assessment as a whole counts as the first one: see ADR 0029.
13. **Code drops a question that is empty, that repeats another one word for word, or that nobody asked for,** and keeps the paid rest. Suro asks for a missing one later.
14. **A concept that becomes available after its objective was done gets its questions later.** The final assessment is over only when no such concept is left.
15. **A reteach on one question of a procedure wins over two refused verdicts on the other one.** The concept is then a gap and not unavailable. The spec has both rules and does not say which one wins.
16. **The turn of an answer to a question that Suro showed is marked as `quiz_answer`.** The tutor's rule on the language needs it: see point 4 of ADR 0021. Before, code compared the time and the text of the answer with the saved answers.
17. **The concept panel hides the hint on each concept that Suro asks about now.** These are the concepts of the objective in work that have no result yet, or the one concept of a new check. If the objective of a new check has a concept that the final assessment did not decide yet, the same run asks about it too, so its hint also hides. The hint is about an earlier answer, and it can help with the new question. The server sends no hint, as point 5 of ADR 0015 does for the verdicts of a quiz. The state stays "Not yet", and the hints on other concepts stay. The hint stays hidden while Suro reads an answer or writes another question. When the questions are over, the panel shows a hint of the new verdicts. If both questions on a procedure or a calculation are still open, it shows the hint on the "use" question, also when the verdict on the "why" question is newer. The owner decided this on 2026-12-28, in [issue 208](https://github.com/calmxz/Suro/issues/208).
18. **The question writer has four rules against faulty questions,** in the first call and in the call for the one more question. The numbers of a question fit each other. A question needs no step that neither the pages nor Suro's messages show. It does not use a case that the material calls unclear or disputed. No question states what another one asks for, also one that the learner already got. The call holds only the questions on the concepts of its own objective, so this rule does not cover the questions of the other objectives. The owner decided the rules on 2026-12-28, in issue 208.

## Considered options

- **Write the one more question only after a probe.** It writes no question that nobody needs. We rejected it because the learner then waits a second time in most objectives. By an estimate from the local ledger, both ways cost about the same. Since 2026-12-28, Suro does write it after a probe, in the background: see ADR 0032.
- **Hold the objective when the model refuses its questions, and offer to try all of them again.** We rejected it because the session could then never be complete if the model refuses each time.
- **Save the answers of the final assessment as quiz answers.** We rejected it because each reader of the quiz would then have to leave them out.
- **Record each concept as soon as its answers decide it.** We rejected it because the panel would then have to hide a record that the database already shows.

## Consequences

- During the questions, the learner can still scroll up to Suro's explanations, as in a quiz.
- A learner who does not press "Try again" can complete a session without the concepts that a model refused. The result names them.
- A gap that the final assessment left closes through new tries or a new check: see ADR 0029.
- A question that rewords a quiz question passes the check of point 13. Only the instruction forbids it. [Test the questions and verdicts of the final assessment](https://github.com/calmxz/Suro/issues/94) tests the question writer.
- If the pages of an objective are too long for the question writer, the final assessment stays at that objective. The tutor read the same pages before, so we expect this only with a very long conversation.
- The ledger line of a refused call for a whole objective names no concept, because the call was about more than one.
- Only the instruction holds the four rules of point 18, and code checks none of them. In the paid test of issue 208, a first version still wrote one question with numbers that do not fit on a straight line, so the rule now names that case. The old rules wrote no such question in 9 replies on the same objective, and the final ones wrote none in 6. So the test shows no gain from this rule. A question that gives away another answer stays common on the shutdown point: 11 of 21 questions before, and 8 of 21 after. The final text ran only on the objective with the straight line. With the rules, a call costs 8% to 18% more, because the model thinks longer.
- Scripted replies cannot show how well the real question writer writes. The paid run of the ticket shows it on a few questions.
- A learner who works on a gap between two objectives of the final assessment can change a concept that the assessment has not asked yet. The assessment then still decides.
