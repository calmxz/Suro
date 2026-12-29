---
status: accepted
---

# A refusal marks the concept as unavailable, and the work goes on

A model can refuse a request. Suro then tells the learner in plain words, offers a way forward, and logs the case. A refusal is never a verdict, and it uses none of the three tries. Suro marks the concept itself as unavailable, and keeps its record of the verdicts as it is. We chose this because a concept that passes later then returns to its earlier state, and nothing must be restored.

The spec decided the rules, in [the comment on refusals](https://github.com/calmxz/Suro/issues/53#issuecomment-7686189942). The owner decided points 2, 4, 5, and 8 on 2026-12-23, in [Handle a refusal by a model](https://github.com/calmxz/Suro/issues/66), and did not object to points 6, 7, 9, and 10. Point 13 came during the build. The other points are the agent's part.

## The decision

1. **The mark is on the concept.** The mark "removed" is on the objective in the same way. The panel shows "Unavailable", and the counts of the panel, the quiz, and the suggestion leave the concept out. The mark says nothing about the learner.
2. **A refused explanation that opens a concept makes the concept unavailable, and the next concept comes in the same reply.** This also holds for the first concept of an objective. Suro saves the mark before the next call, so no later reply asks for the concept again. The text of the refused reply goes from the screen, and a notice of plain code names the concept. This makes one more paid call for each refused concept.
3. **An objective with only unavailable concepts does not hold the next one.** Its conversation ends with only the notice, and the next objective can open.
4. **"Try again" shows whenever no question is open:** between two objectives, and after the teaching but before the quiz. It never expires.
5. **"Try again" on a concept that Suro never explained teaches it as usual:** the explanation, a practice question, and then the saved quiz questions of that concept. The teaching of the objective does not move. The next objective opens after that quiz, or when the learner leaves the concept: see point 13. While Suro reads the answers of that quiz, only this concept hides its state, because the learner has seen the other results.
6. **After a verdict that was refused or cut off, the learner can get a new question on the same concept.** The learner starts it with a button after the quiz, or from the new try. The new question counts for the same quiz question and the same try. Since 2026-12-29, a new try can count for more than one question, and the new question then covers the same ones: see [ADR 0034](0034-one-new-question-covers-every-open-question-on-a-concept.md). So it uses no try, and a new question for an answer of the quiz is the first try. After its verdict, the learner goes back to the results.
7. **A second refused verdict makes the concept unavailable.** The second one is the verdict on a new question for the same quiz question and try. Two refused answers of the quiz on one concept do not make it unavailable. After "Try again" on such a concept, one more refused verdict makes it unavailable again.
8. **A verdict that was cut off never makes a concept unavailable.**
9. **If a model refuses to write the new question, the concept becomes unavailable.** The learner goes back to the results, and "Try again" asks for a question again.
10. **"Try again" on a refused split repeats only the split.** The reading of the pages is saved and not paid again, also when the new try breaks off. "Delete" asks for the name of the session, as in the list of sessions.
11. **The ledger is the log of the refusals.** Each line has the concept, the models that refused, whether a text came before the refusal, and what followed. A line also has them when the fallback served the reply. The caller says what follows before the call, because each call has only one way to go on after a refusal.
12. **No tutor call starts later than 100 minutes after the start of its step.** A reply can now make more than two calls. A step expires after 2 hours, and one call can take 20 minutes, so a later call could still run when a second step starts.
13. **The learner can leave a concept of "Try again" for later, until its quiz starts.** The learner goes back to where they were, and the concept waits under "Come back to these". Its quiz questions wait with it, so they do not hold the next objective. When the learner comes back, those questions come next with no new call. If the first quiz of the objective has not started, they join that quiz. The owner decided this on 2026-12-24, because otherwise a learner with no strong practice answer could not reach the next objective.

## Considered options

- **A state "unavailable" in the mastery record.** We rejected it because the record would lose the state from before, and a concept with no verdict has no record.
- **A list of the refusals of each concept, and code that works out the mark.** We rejected it because every reader of a concept would need that code. The ledger has the list.
- **A row that says how often a try was refused.** We rejected it because the saved answers say it already.
- **The new question comes at once, with no button.** We rejected it because the judge's task would then pay for a call that no request asked for, as in ADR 0017. Since 2026-12-28, the final assessment does it: see ADR 0032.
- **Suro asks the learner before it goes on to the next concept.** We rejected it because the learner cannot do anything about the refusal at that moment.

## Consequences

- A learner who leaves a concept of "Try again" with an open practice question does not get that question again. The learner can ask Suro more questions before the quiz.
- A question of a new try can now be one of two on the same try, so the database allows one answer for each question and not for each try. The migration cannot go back while such a second question exists.
- After a refusal, the note for the last strong answer does not tell the tutor to say that every concept was taught.
- When a model refuses every concept of an objective, Suro makes one call for each concept: up to 6 for an objective that follows the rules of the split. The check of the budget runs once, before the first one.
- A refused reply to a message of the learner stays in place, as before. This includes a second explanation of the same concept after a weak answer.
- A refused first reading of the pages still ends as "could not finish reading". The learner can give the material again.
- The tutor's instructions list every concept of the objective. A note names the ones that Suro cannot explain, and tells the tutor to leave them out.
- A conversation from before the fields of a new try cannot ask a new question. A refused verdict in it leaves the concept as it was before this decision.
- No model refused any of the 659 calls in the local ledger on 2026-12-23. So only scripted replies have shown these rules, and a paid run cannot show a refusal on purpose.
