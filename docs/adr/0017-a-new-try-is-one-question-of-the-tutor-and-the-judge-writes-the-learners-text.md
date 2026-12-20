---
status: accepted
---

# A new try is one question that the tutor writes, and the judge writes the text that the learner reads

After a quiz with gaps, the learner chooses to work on a gap now, to go on, or to take a break. Work on a gap teaches one concept again and asks one new question, which is the next of the three tries of the concept. The judge returns two texts: the full reason for the tutor, and a shorter text for the learner that says more with each try. We chose two texts because plain code can hold back a part of a text, and it cannot reword one.

The build of [Work on a gap with up to three tries](https://github.com/calmxz/Suro/issues/62) made these choices on 2026-12-20. The owner decided points 1 to 4 on that day. The other points are the agent's part, and the owner has not confirmed each one. No judge test and no paid test ran before the build.

## The decision

1. **The judge writes two texts.** Its reply has the reason, the verdict, and then a text for the learner. The reason goes to the tutor on every try. The system text stays `system("v4")`, word for word. The instruction for the learner's text is at the end of the message, after the line for the try. After the first try, the text says where the answer falls short, and not what fills it. After the second and the third try, it gives a stronger hint that names the missing part. It never gives the full correct answer. This replaces point 7 of ADR 0015.
2. **A third try can get a move on.** The spec and [How does a tutoring session run from upload to mastery?](https://github.com/calmxz/Suro/issues/9) say so. The sentence "the third try never gives a pass" in [How much of the missing part can the judge's reason name?](https://github.com/calmxz/Suro/issues/36) is wrong. So a learner can give a weak answer on purpose to get the stronger hint, and then get a move on. The owner accepts this, because the hint never gives the full correct answer.
3. **The tries count for the concept, and the first question comes first.** The quiz is the first try. The second and the third try are one new question each. A new question counts for the first quiz question of the concept whose latest verdict is not a move on. For a concept with two such questions, the second question gets a new try only after the first one got a move on.
4. **"Go on" and "take a break" save the choice, and no more.** The next objective and the pause come with [Go through every objective and continue after a pause](https://github.com/calmxz/Suro/issues/64). After either choice, the learner can still pick a gap under "Come back to these".
5. **Plain code guards the two words.** The instruction tells the judge not to write "mastery" or "gap". If the learner's text still holds one of them, or a form of "master", the screen shows a fixed sentence in its place. An answer from before this ticket has no learner's text, so the screen shows its reason, with the same guard. When the judge leaves the learner's text empty, Suro saves the fixed sentence, so the full reason never reaches the screen.
6. **The tutor writes the new question in three fields of its reply:** the question, a short answer, and a mastery criterion. Plain code shows the tutor's message and then the question, word for word, and saves the question with its criterion. A reply with an empty field is a broken reply, and Suro saves nothing of it. A conversation keeps the reply format of its start, so a conversation from before this ticket cannot work on a gap.
7. **One tutor call explains the concept again and asks the new question.** The note of plain code gives the tutor the full reason, and tells it to explain in a different way and to ask a question that applies the idea. When each verdict of the concept that is not a move on is a probe, the note asks for a short explanation of the missing part only, and a question on that part. The spec allows a question for a verdict straight after an explanation only in that form.
8. **Work on a gap has its own states in the tutor's conversation.** The records of the teaching, such as the current concept and the count of strong answers, do not change in it. The learner cannot send a free message to the tutor in these states.
9. **Before the new explanation, Suro shows what was missing, and the learner says what is unclear or skips.** This costs no call. After a second try with no move on, Suro asks what is unclear, and the learner cannot skip.
10. **The judge's save moves the state.** A move on returns the learner to the results. A second try with no move on brings the question of point 9. A third try with no move on brings one offer: the tutor teaches the concept again in full, with no blame and no question. The learner starts that call, because a paid call needs a claim of the learner's step. A learner who leaves first can come back to the concept and start it then, and can ask for it again. Because the save moves the state together with the verdict, the screen's view reads the database at one moment (one snapshot). Otherwise a view could mix the state from before a verdict with the answers from after it.
11. **The learner can come back later at any try.** A new question with no answer waits, and Suro shows it again with no new call. A try is used only when its answer gets a verdict, as in ADR 0015. The learner can also leave while Suro reads the answer, and the verdict still counts the try.
12. **Plain code picks the one suggestion and its reason.** It suggests the first gap that still has a try. The reason is that the answer was close, when each verdict of the gap that is not a move on is a probe. Otherwise, the reason is that the gap is the first one. When no gap has a try left, it suggests to go on. When a gap has a try left and Suro can ask a new question on none now, for example after an answer that it could not check, it suggests to go on and says so.
13. **The judge of a new try gets what the judge of the quiz gets.** It does not get the earlier tries or Suro's explanation yet, as in point 6 of ADR 0015.
14. **A concept with a quiz question that has no verdict yet gets no new try.** The judge call of that question broke, was refused, or was lost. Otherwise the new try would count for the second question while the first one is not checked.

## Considered options

- **One text, of which code holds back a part.** We did not choose it. Code cannot make the text of the second try say more than the text of the first, and many reasons of the judge test state the correct answer.
- **A second small call that writes the learner's text.** It leaves the judge as tested. We did not choose it, because each verdict that is not a move on then costs one more call, and one more call can fail.
- **The tutor gives the hint in its own words.** We did not choose it, because the results would then name no missing part.
- **Three tries for each quiz question.** We did not choose it. The tries count for the concept since 2026-12-02, and a concept could then take four new questions.
- **The full teaching after the third try starts by itself.** We did not choose it, because the judge's task would then claim the learner's step and pay for a call that no request asked for.

## Consequences

- The judge's reply and message changed, and no judge test ran with them. The paid run of the ticket counts the verdicts, the two words, and the learner's texts that give the full answer.
- The tutor's reply format and instructions changed for every new conversation, also for the teaching.
- The missing idea of the spec is not built: after a second try with no move on, Suro asks what is unclear, and it does not check for a missing idea. [Explain a missing idea with a source](https://github.com/calmxz/Suro/issues/76) builds it.
- After a refused or cut-off verdict on a new try, the concept cannot get a new try until [Handle a refusal by a model](https://github.com/calmxz/Suro/issues/66).
- When the guard of point 5 shows the fixed sentence after a second or a third try, the learner reads less than after the first try.
- On a material whose subject uses "gap" or a form of "master", such as gap junctions or a Master's degree, the guard of point 5 replaces each hint that names the subject. [Show a hint on a material whose subject uses a hidden word](https://github.com/calmxz/Suro/issues/125) settles it.
- The tutor writes its own words, and no guard reads them. The tutor can write "mastery" or "gap" in a message or in a new question.
- The tutor writes a short answer for each new question, as the ticket says, and Suro saves it. No code reads it yet.
- After "go on" or "take a break", work on a gap that ends returns the learner to the three choices.
- The learner's text on what is unclear goes into the call that writes the new question and its mastery criterion. A learner can ask the tutor for an easy question and get a move on. Suro's note tells the tutor that the learner's message never changes the question, its short answer, or the criterion, which lowers the chance and is no hard guard. The comparison below counts this.
- Whether the tutor or a separate call writes a better question for a new try is not tested. [Compare who writes a question for a new try](https://github.com/calmxz/Suro/issues/96) compares them.
