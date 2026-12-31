---
status: accepted
---

# The learner reviews the objectives before the teaching, and a change writes only what changes

Before the teaching starts, the learner reviews the objectives. "Start learning" accepts them as they are. The learner can also change the order, remove an objective, ask Suro for a change, prefer some types of practice question, or go straight to the quiz of an objective. A request for a change is one AI call that reads the whole material again and writes only the concepts that are new or that change. We chose this because most of the cost of a split is the text that it writes, and because a concept that did not change must keep its quiz questions and its record.

The owner decided points 1 to 4 on 2026-12-22, at the start of the work on [Review the objectives before the teaching starts](https://github.com/calmxz/Suro/issues/63). The agent named points 5 to 8 before the build, and the owner did not object. The other points are the agent's part.

## The decision

1. **A change reads the whole material again.** This confirms the rule of the spec that was marked "Agent's part". The call gets the file of the material, the rules of the split, the objectives in the learner's order, and the request. It names each concept that stays by an ID, and it writes each new or changed concept whole.
2. **"I know this" is on every objective.** It opens the quiz of that objective at once, wherever the objective is in the order. It changes no record: only a verdict does.
3. **The review closes at the first turn of a teaching or a quiz.** A start that failed leaves no turn, so the review stays open after it.
4. **The check for doubted statements also runs when the learner skips the teaching,** beside the quiz. The doubts matter for the verdicts of [Act on a doubt of the judge or the tutor](https://github.com/calmxz/Suro/issues/104).
5. **A removed objective can come back,** and the last objective with concepts cannot be removed. The mark is on the objective. The state "Skipped" of a concept comes from it, so no second record can disagree.
6. **Suro also says when an objective builds on a removed one.** The spec asks for a notice about the order only.
7. **The learner picks the types of practice question from a list:** the five types of a quiz, multiple choice, and identification. An empty list means that Suro chooses. The tutor gets the types in the first message of a conversation, which says that they hold for practice questions only.
8. **The call has a model and an effort level of its own, and the output limit of the split.** ADR 0004 names them. Until 2026-12-31, it had the model and the effort level of the split.
9. **The model decides whether a request goes beyond the material.** A declined request changes nothing. The learner reads the model's reason in one sentence, unless it holds a word that the learner never sees, such as "mastery" or "criterion".
10. **The call gets no quiz question and no mastery criterion,** so it cannot give one away. Its instructions decline a request to see, to write, or to make easier a question or a criterion. No request and no reply of the server's API has a field for a criterion.
11. **A changed concept is a new row.** It has no record, so it is not checked. A concept that stays keeps its row, also in another objective. An objective keeps its check for doubted statements only while it holds the same concepts.
12. **A quiz with no teaching has a tutor conversation too.** Suro uploads the pages and saves the first message, which says that the teaching was skipped. No tutor call runs. When the learner works on a gap after the quiz, the tutor has the pages.

## Considered options

- **The full split runs again with the request.** It is simpler. We rejected it because every concept then changes, and each request costs as much as a split: $0.105 on average and $0.38 at most, in 20 splits of the owner's ledger.
- **"I know this" only on the first objective in the order.** The learner then says so when the turn of an objective comes. The owner chose every objective.
- **The review stays open for the objectives that have not started.** It has a use only when Suro teaches more than one objective, so it waits for [Go through every objective and continue after a pause](https://github.com/calmxz/Suro/issues/64).
- **The state "skipped" in the mastery record.** We rejected it because the record and the mark on the objective could disagree.

## Consequences

- Code does not check that a new concept comes from the material. It applies the rules of the split and saves the ones that break, as for a split: see ADR 0012. The learner sees the names of the new concepts before the teaching.
- A scripted reply cannot show that the model declines a request beyond the material. A paid run must show it.
- A change deletes the rows of the concepts and the objectives that it replaces. This is safe only because the review closes before the first answer. If a later ticket keeps the review open, it must keep the answers and the verdicts of the objectives that have started.
- A change also deletes a conversation that a failed start left with no turn. Its uploaded file stayed at Anthropic with no record of it, as in ADR 0014. Since 2026-12-23, Suro deletes that file: see ADR 0024. A start on another objective after a failed start leaves a second conversation row, which keeps its file.
- Code deletes each concept and each objective that the reply leaves out, but for a removed objective. It cannot tell a part that the model forgot from a part that the learner asked to drop. The learner sees the new list before the start.
- A change can replace a concept that a removed objective builds on. The link is then lost. If the learner puts that objective back, Suro gives no notice about the concept, and the tutor does not get its pages.
- Two tabs can show two orders. "Start learning" takes the saved order, and not the one on the screen.
- A learner can ask for many changes, and each one is paid. The budget is the only limit.
- Since 2026-12-22, the learner can also say "I know this" about the next objective after a quiz. The review itself stays closed. See ADR 0022.
