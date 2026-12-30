---
status: accepted
---

# The learner can ask Suro something before they answer a new try

While the question of a new try was open, everything that the learner sent counted as the answer. In a saved session, a side question was read as an answer, got a reteach, and used the second of three tries. Now the text box has a second button, "Ask Suro first". The tutor replies, the question stays open, and no try is used. We chose a button because only the learner knows whether a text is an answer. [Let a learner ask a side question without using up a try](https://github.com/calmxz/Suro/issues/221) has the case.

The owner decided points 1 to 4 on 2026-12-29. The other points are the agent's part.

This replaces a part of point 8 of [ADR 0017](0017-a-new-try-is-one-question-of-the-tutor-and-the-judge-writes-the-learners-text.md): "The learner cannot send a free message to the tutor in these states." The rule stays for the other states of work on a gap: when Suro asks what is unclear, and after the last try.

## The decision

1. **"Send" gives the answer, and "Ask Suro first" asks a side question.** The judge does not change. The Enter key sends the answer, as "Send" does.
2. **The button is only at the question of a new try.** In the quiz, in the final assessment, and in a new check, a line says that everything sent there counts as the answer.
3. **The tutor answers from the material, and never gives away the answer to the open question.** There is no fixed limit on the number of side questions. The AI budget still applies.
4. **The side question and its reply stay in the session.** The learner can scroll back to them, and the tutor gets them in its later calls.
5. **A side question moves nothing.** The save adds the two messages only. It saves no answer, starts no call of the judge, and creates no question, whatever the tutor puts into the fields of its reply. A failed or refused reply saves nothing, and the concept stays available.
6. **A note of code holds the open question and its mastery criterion, and says what the tutor must hold back.** The instructions and the reply format of the conversation stay as they are, so this also works in a conversation from before this decision. After a pause, the tutor does not have the turn that asked the question, and the note still names it.
7. **A side question names the question that the screen shows, as an answer does.** Suro refuses it when that question has an answer, or when the learner has moved on.
8. **Suro refuses an answer while it writes a reply on the same material.** The answer would take the place in the conversation that the reply needs, and Suro could not save the paid reply. The text stays in the box. A reply or a reading on another material holds up no answer.
9. **The screen shows the open question near the box when it is not the last message.** At first, the question is the last message, just above the box, so a second copy would only take room.

## The result

The paid test ran on 2026-12-30, with 26 calls for $0.46, on four saved tries: two in English and two in Filipino. In the first round, no reply of 20 gave the whole answer, and 6 stated a part of it. The tutor refused the answer, and then repeated the definition, the rule, or the condition that the answer needs. The note now forbids this. The same 6 side questions then got 6 replies with no clear part of the answer, and one of them is borderline. The test is small, one agent wrote the note and the side questions and judged the replies, and the 14 other side questions did not run again with the new note.

## Considered options

- **The judge can say "this is not an answer".** It needs no choice of the learner. The owner did not choose it. It changes the prompt of the judge, so its test set needs a paid run, and a learner could use it to avoid a verdict.
- **Only a line that says that everything counts as the answer.** It is the smallest change. The owner chose it for the quiz, the final assessment, and a new check, and not for a new try. The learner still cannot ask with it.
- **The first message to the tutor, with the state `gap_question` allowed.** It needs no new request. We did not choose it, because that request names no question, so a text from a second tab could go to another one.
- **The answer waits until the reply is saved.** We did not choose it, because the learner would then wait with no reason on the screen.

## Consequences

- Only an instruction holds the answer back. The tutor can still give it away, and the learner can then get a move on for it.
- The reply to a side question can explain the concept in a way that helps with the open question. The verdict does not know about it, as it does not know about the new explanation before the try.
- When Suro shows the question again after "Come back to this later", it is the last message again.
