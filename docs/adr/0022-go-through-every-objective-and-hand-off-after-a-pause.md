---
status: accepted
---

# After a quiz the next objective opens in its own tutor conversation, and after a pause plain code hands off

After the quiz of an objective, the learner goes on to the next one, which gets its own tutor conversation. After an hour with no new turn, the next request to the tutor does not send the old conversation. It sends the pages, the index, and a handoff that plain code writes from the saved records. We chose this because the records say exactly where the learner is, and because a call after a pause pays the full price again for each token that it sends.

The owner decided points 1 to 6 on 2026-12-22, at the start of the work on [Go through every objective and continue after a pause](https://github.com/calmxz/Suro/issues/64). The agent named points 7 to 10 before the build, and the owner accepted them. The other points are the agent's part.

## The decision

1. **A pause is 1 hour with no new turn.** It is a trial. The stored copy at Anthropic ends after 5 minutes, but a learner who thinks for 10 minutes keeps a tutor that remembers its own explanation.
2. **The review of the objectives does not open again** between two objectives.
3. **"I know this. Go to its quiz" shows again beside "Go on",** for the next objective only.
4. **The learner can work on a gap of an earlier objective between two objectives:** after a quiz, and before the next objective opens. During a teaching or a quiz, the panel lists the gap with no button, because the work on it would interrupt an open question.
5. **The learner can stop at each new concept of a quiz.** One line says so. No button is needed, because Suro saves each answer.
6. **Plain code writes the handoff.** This keeps point 8 of ADR 0004. It holds where the learner is, each concept that has a verdict with its tries and the judge's reasons, and the last four messages word for word. The tutor needs the last messages because the learner can come back to an open practice question. If that question is older than the last four messages, the handoff quotes every message back to it. This part is the agent's choice. While the learner works on a gap, the handoff also quotes every message back to the first new explanation of that concept, because the tutor must explain it in another way. The owner agreed to this on 2026-12-23, after the paid run. The new first message also quotes the learner's latest texts on the whole material and the tutor's latest message, because the last four messages can hold no text that shows the learner's language: see point 4 of ADR 0021. The owner chose this on 2026-12-23, in [Keep the learner's language after a pause](https://github.com/calmxz/Suro/issues/145).
7. **The next objective is the first one in the learner's order that is not removed and has not started.** This also holds after "I know this" on a later objective.
8. **"Go on" opens the next objective at once.** The state "went on" is gone. This replaces point 4 of ADR 0017. "Take a break" still saves its state, and the learner goes on from there.
9. **An objective with no quiz question does not hold the next one.** The next one opens when the teaching has ended. Since 2026-12-24, this also holds for an objective with only unavailable concepts: see ADR 0026.
10. **A step on another material still blocks the answer to the quiz offer.** A learner has one paid step at a time.
11. **The new first message goes at the end of the same saved conversation.** The conversation row saves the position of the turn that the next request starts with. The turns before it stay, so the learner sees the whole conversation. The row keeps its upload, its model, its reply format, and its tools.
12. **The pause can lie between any two turns that the next request would send.** Code adds the turns of a quiz with no tutor call. So a quiz on the next day also brings the handoff, even if the last answer is a minute old.
13. **The saved state "not_started" marks a conversation with no turn.** Each reader used to count the turns.
14. **The learner is in the newest conversation that started, or in the one with a gap in work.** The conversations of all objectives show as one, in the order of time.
15. **"Read again" covers every quiz of the material.** Otherwise, an answer that Suro could not read would be out of reach after "Go on". The open question of a new try is the exception: it says that Suro reads, and offers "Read again", only for its own answer.
16. **Each streamed reply ends with the whole view of the teaching.** The screen shows it and asks for nothing more. Before, the last event held only the message and the state, so the screen sent a second request after some replies, and had to guess when that request failed. Seven faults of this ticket came from fixes to that part of the screen. If the server cannot build the view, the stream breaks off, and the screen waits for the saved reply as after each lost connection. The owner agreed to this on 2026-12-23.

## Considered options

- **A pause after 5 minutes.** It is cheaper by about one cent for each such break. We rejected it because the tutor would often forget in the middle of a sitting.
- **The 1-hour stored copy at Anthropic.** A write then costs 2 times the input price, and not 1.25 times. By calculation, it pays off only with about one break of 5 to 60 minutes in each objective. No data shows how often that happens. [Measure real sessions and confirm the three limits](https://github.com/calmxz/Suro/issues/61) measures it.
- **The tutor writes a part of the handoff,** as a field in each reply. It can say what worked for the learner. It costs output tokens on every reply, also when no pause follows. The owner proposed it, and [Test the note after a pause](https://github.com/calmxz/Suro/issues/97) compares it.
- **A model call writes the handoff when the learner comes back.** We rejected it, because that call must read the whole old conversation first.
- **A new conversation row after a pause.** We rejected it, because the answers, the tries, and the state of the teaching belong to the row of the objective.

## Consequences

- After a pause, the tutor does not know how it explained the earlier concepts, or which way worked for the learner. It can use an example that the learner has already seen. In the paid run of 2026-12-23, it did so in the work on a gap, and point 6 now covers the new explanations of that concept. Two cases stay open: an explanation from the teaching before the quiz, and a second gap that the learner works on in the hour after the pause, because the handoff is written once for the gap in work. #97 tests how much this matters.
- The old conversation of one objective is short: about 1,000 to 5,500 tokens in the local ledger on 2026-12-22. So the handoff saves about one cent for each pause, and the full conversation stays a real option for #97.
- The handoff quotes the judge's full reason, which can state the correct answer. Only the tutor gets it, as in ADR 0017.
- The handoff says nothing about a disputed statement yet. The spec wants the learner's version in it, and [Teach and check with the version that the learner chose](https://github.com/calmxz/Suro/issues/80) builds that.
- The doubted statements that the tutor named before the pause are not in the handoff, so the tutor can name one again. The report counts each one once: see ADR 0016.
- A conversation from before the fields of a new try keeps its old reply format, also after a pause. It still cannot work on a gap.
- The learner sees the results of only one objective as a card: the one whose quiz or new try got their newest answer. The suggestion names an open idea of that objective, or else one of the newest objective. The panel keeps the state of every concept. Until 2026-12-28, the card always showed the newest objective, so a new try on an earlier one did not show how the answer was: see [the ticket](https://github.com/calmxz/Suro/issues/198).
- An objective with no page that Suro can read cannot open, and it then holds every later one. The review is closed by then, so the learner cannot remove it. Only a split that breaks its rules can bring one. On 2026-12-23, none of the 59 objectives of the materials with saved pages in the local database was such a case, so the owner decided to build nothing for it. The learner can give the material again. Since 2026-12-23, the same material continues its session, so the learner must delete the session first: see ADR 0024.
- After the teaching of an objective with no quiz question, the tutor still says that a quiz is next. The screen shows the next objective. Only a split that breaks its rules can bring this.
- After the last objective, the screen says that the learner went through every objective. Since 2026-12-26, the screen offers the final assessment there: see ADR 0028.
- A scripted reply cannot show that the real tutor continues well from the handoff. The paid run of 2026-12-23 showed it once in a teaching with an open practice question, and once in the work on a gap. The results are on [the ticket](https://github.com/calmxz/Suro/issues/64).
