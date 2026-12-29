---
status: accepted
---

# A quiz answer is the claim of its judge call, and the quiz claims no step

In a quiz, Suro saves each answer and shows the next question at once. The judge reads the answer in a background task. The saved answer is the claim of that paid call, and the quiz does not claim the learner's step. We chose this because the spec says that the judge reads an answer while the learner answers the next question, and a learner has one step at a time.

The build of [Quiz one objective and record the verdicts](https://github.com/calmxz/Suro/issues/59) made these choices on 2026-12-19. The owner decided points 6 to 9 on that day. The other points are the agent's part, and the owner has not confirmed each one.

## The decision

1. **The answer row is the claim.** A request that answers a quiz question checks the budget and saves the answer in one transaction. The row holds the time at which its judge call started. A database constraint allows one answer for each question that the learner sees, so two requests at once save one answer and make one judge call.
2. **The quiz claims no step.** A tutor reply holds the learner's step while it runs. A judge call does not, because a held step refuses the next answer. The start of a quiz still waits for a tutor reply that runs.
3. **A failed judge call gives no verdict and uses no try.** The answer keeps one of three failures.
   - **Broken:** the call or its reply broke off. The results offer "Read again".
   - **Refused or cut off:** the same call would fail the same way, so Suro offers no retry. Since 2026-12-24, the learner can get a new question instead: see ADR 0026. A reply that stopped at `max_tokens` is cut off, even if its text is valid JSON.
4. **A lost call can be read again after 25 minutes.** An answer with no verdict and no failure after that time lost its judge call, for example to a server that stopped. The time is longer than the limit of one AI call. Since 2026-12-21, the screen says from what time the learner can ask Suro to read again: see ADR 0019.
5. **The server hides every verdict until the quiz is over.** The quiz is over when every question has an answer and no judge call runs. Until then, the results are empty, and the concept panel shows the concepts of the objective as not asked. Since 2026-12-20, a judge call on an answer of a new try does not hide the results again: see ADR 0017. The final assessment has its own answers and its own rule: see ADR 0028.
6. **The judge's message is the tested one, with one more line for the try.** The system text is `system("v4")` of the judge test of 2026-12-04, as an exact literal that a test pins. The message does not hold Suro's explanation or the earlier tries yet, because no judge test ran with them. Since 2026-12-28, the system text is a new one, and the passage comes first in the message: see [ADR 0033](0033-the-question-decides-what-a-complete-answer-needs.md).
7. **The judge returns one reason text.** The learner reads it as the judge wrote it. [Work on a gap with up to three tries](https://github.com/calmxz/Suro/issues/62) decides between two texts and a held-back part, because it builds the second and the third try. Since 2026-12-20, the judge returns two texts: see ADR 0017.
8. **The quiz keeps the five question types of the split.** The split prompt stays as tested. Since 2026-12-28, its rule for a mastery criterion is a new one: see [ADR 0033](0033-the-question-decides-what-a-complete-answer-needs.md). Since 2026-12-29, it has one more rule: no quiz question states a rule, a fact, or a result that another quiz question of the material asks for. Its other rules did not change. The owner decided this on 2026-12-28, in [issue 208](https://github.com/calmxz/Suro/issues/208), because a question in a quiz gave away the answer to the next one.
9. **The concept panel has three states for now:** "Explained", "Not yet", and "Not asked yet". The ticket that makes "Skipped" or "Unavailable" adds its state.
10. **The passage is the text that code reads from the pages of the concept,** with a `[page N]` line before each page, as in the test. A concept with no readable page gets its quote.
11. **Plain code adds each quiz question and each answer to the tutor's conversation,** as turns at its end. The learner sees the question word for word. No tutor call follows in this ticket.
12. **A tag in the learner's answer or in the passage cannot close its block.** Code puts a space into each `<answer>`, `<criterion>`, and `<passage>` tag of those two texts before the judge reads them.

## Considered options

- **A step for each answer.** It matches the glossary, where a step includes "one question with its verdict". We rejected it because the learner then waits for each verdict before the next question.
- **One worker that holds a step for the whole quiz and reads the answers in order.** It keeps one paid step at a time. We rejected it because it needs a second rule for who holds the step, and the answer row already stops a second call for the same answer.
- **The verdicts hidden by the web app only.** We rejected it because the server would then send a verdict that the learner must not see yet.

## Consequences

- Until 2026-12-19, `GLOSSARY.md` said that a step includes one question with its verdict. The owner changed the entry on that day: a verdict in a quiz is not a step.
- The budget check counts the ledger lines only. Several quick answers near the limit can each pass it, so the overrun is at most one judge call for each quiz question.
- If the database refuses a usable verdict on every retry, Suro saves the answer as broken. "Read again" then pays for a second call.
- If the save of a refused or cut-off call fails on every retry, the answer shows as being read for 25 minutes. "Read again" then offers a call that can fail the same way.
- "Read again" does one budget check, and then starts one judge call for each answer that it can read again. So its overrun is also at most one judge call for each quiz question of the objective. The owner accepted this on 2026-12-20. Since 2026-12-22, "Read again" covers every quiz of the material, so the bound is one judge call for each unread answer of the material: see ADR 0022.
- While "Read again" runs, the results hide again until the judge is done.
- A concept with an answer that Suro could not check shows a line that says so, under its state. Since 2026-12-24, the learner has a way forward after a refusal: see ADR 0026.
- The spec said that an answer that only repeats the material gets a probe. The prompt `v4` says only that a copy gets no move on, so a copy can get a reteach. The owner decided on 2026-12-19 that `v4` stays: a copy gets no move on, and its verdict is a probe or a reteach. The spec and `GLOSSARY.md` now say so.
- The judge writes the reason, so a word that the learner must never see, such as "mastery" or "gap", can reach the screen. In the saved reasons of the judge tests for `v4`, on Sonnet 5.5 at low effort, 16 of 963 reasons for a verdict other than move on hold one of the two words, and none of 439 reasons for a move on. The owner decided on 2026-12-19 that this ticket adds no guard, and that [Work on a gap with up to three tries](https://github.com/calmxz/Suro/issues/62) covers the point with its design of the reason.
- The owner decided on 2026-12-19 that a refused or cut-off verdict waits for [Handle a refusal by a model](https://github.com/calmxz/Suro/issues/66), and that the count of the paid run decides between one call and two for a practice answer.
- The date of "Explained" is the learner's own date, so a verdict near midnight UTC can show the next day.
- A scripted verdict cannot show how the real judge reads an answer. The paid run of the ticket shows it.
- The paid run of 2026-12-19 sent two materials through the teaching, the quiz, and the results of one objective, for $0.44. All 10 judge calls gave a verdict, in 0.7 to 4.1 seconds and for $0.0056 on average. Five strong answers got a move on, a copy of the material got a probe, and a vague answer and two wrong answers got a reteach. A comment on the ticket has the details.
- In that run, the tutor's words never disagreed with its rating, in 8 rated replies of the one-call form. With the paid run of the tutor ticket, that is no mismatch in 15 replies. None of the 4 reasons for a verdict other than move on held "mastery" or "gap", which is too few to change the count above.
- The owner decided on 2026-12-19, after that run, that one call stays the default for a practice answer and that the two-call code stays. Fifteen replies are too few to tell, so [Compare one call and two calls for a practice answer](https://github.com/calmxz/Suro/issues/114) decides which form v1 keeps.
- In that run, a move on had 23 output tokens, so the judge did little or no thinking at high effort. The run cannot show whether a verdict is less accurate for it.
- The new rule of point 8 ran once on each of the three materials of #61. The splits broke none of the rules that code checks. By the agent's count, 5 of 94 questions give away an answer, and 7 of 93 did before the rule. One run cannot show that the rule helps, only that it does no clear harm. In material 30, the split has 22 concepts, and it had 25: some of them are merged, and no main topic is missing. The call that changes the objectives repeats the rules of the split. It does not read the quiz questions that stay, so there the rule covers only the new questions.
- Since 2026-12-28, the judge gets a page with no text of its own, such as a scan or a photo, as an image: see ADR 0031. The text of the OCR is not in the passage.
