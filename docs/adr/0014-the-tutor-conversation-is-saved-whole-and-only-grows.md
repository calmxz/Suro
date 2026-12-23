---
status: accepted
---

# Save the tutor conversation whole, and only add to its end

Suro saves every content block of each tutor reply as the API returned it, and sends the blocks back unchanged on the next call. A tutor conversation only grows at its end. Its system text, its tools, and its first message never change. We chose this because Sonnet 5.5 ties each thinking block to everything before it, and a changed earlier message can make the next request fail.

The finding is in a comment of 2026-12-16 on [Teach one objective in the conversation](https://github.com/calmxz/Suro/issues/58), from Anthropic's page on [preserved thinking](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking). The owner decided points 6 to 9 on 2026-12-18, in a later comment on the same ticket. The other points are the agent's part.

## The decision

1. **One conversation for one objective.** A row holds its model, its effort level, its reply format, its system text, its tool definitions, and its setting of the advisor from the start. A table of turns holds each message, by its position.
2. **The first message holds the pages, then the index, then the instruction for the job.** This follows point 6 of ADR 0004 and ADR 0008. A fixed cache marker ends it, so later calls read the stored copy.
3. **The pages are a cut of Suro's own copy, uploaded once for each conversation.** The first message refers to the upload by its `file_id`. A new cut of a PDF is not sure to have the same bytes, and the first message must stay the same. The cut holds the pages of the objective and the pages of the earlier concepts that it builds on. It never holds a page that Suro left out as unreadable.
4. **Code's instruction for each learner message is a note in the same user turn, after the learner's message.** The learner's message goes in as a JSON string, so that no line of it can pass for the note. The note starts with "Suro:". Suro saves it, and never shows it to the learner.
5. **A failed reply adds nothing.** After a refused, broken-off, or cut-off reply, Suro saves neither the learner's message nor the partial reply, and the learner app removes the partial text. The ledger line stays. A reply that holds a lone surrogate counts as broken off, because it cannot go back to the API.
6. **The reply format holds only the fields that the ticket uses.** They are the message for the learner, the rating of a practice answer, and whether the message asks a practice question. The message is the first field, so its text can stream to the learner. Each later ticket adds its field with the code that acts on it. This departs from "Every tutor call carries every field" until those tickets are built.
7. **The build tries the tutor with the advisor tool and without it.** A setting chooses one when a conversation starts, and the conversation keeps it, because a change of the tools makes the earlier thinking blocks invalid. The advisor is Opus 5.5, with a cap of 2,048 output tokens and one call for each reply. The rule "No job uses the advisor tool in v1" stays. The owner decided on 2026-12-18 to keep the advisor off, after the paid run of that day: the tutor never called the advisor in six replies. The setting stays in the code, and its default is off. This answers the open point of ADR 0004, point 7, for now.
8. **Two calls answer a practice answer.** The build tried two forms of the move after a practice answer. In the first form, one call rated the answer in a field and wrote the next words, by a note that covered a weak answer and a strong one. In the second form, a first call only rates the answer, code chooses the move, and a second call writes the words. A setting chose the form when a conversation started. The ledger names the jobs `tutor`, `tutor_rating`, and `tutor_move`, and adds `+advisor` when the advisor is on. The owner decided on 2026-12-21 that v1 keeps the second form, after the paid comparison of that day. The first form and its setting are removed. One call with the job `tutor` stays for the first reply, for a message while no practice question is open, and for a message after the teaching has ended. The note of the second call tells the tutor to say first what was right or wrong in the answer, and to write to the learner as "you".
9. **Plain code keeps the record of the teaching.** Code holds the current concept, counts the strong practice answers in a row, and opens the offer of the quiz. Two strong answers in a row bring one offer for each objective, as a trial. When the learner accepts the offer, or after a strong answer on the last concept, code saves that the teaching of the objective ended. The quiz is [Quiz one objective and record the verdicts](https://github.com/calmxz/Suro/issues/59).
10. **A reply runs in its own task.** A learner who leaves the page does not stop a paid reply. Suro finishes it, saves it, and ends the step. The learner app asks the server again until the reply is saved, before it invites a new try.

## The paid run of 2026-12-18

Each form ran once, on its own material of the same lesson, with the same learner messages. The run cost $0.27: $0.19 for 24 tutor calls, and $0.085 to read one material.

| Form | Replies | Cost | The teaching ended |
|---|---|---|---|
| One call, no advisor | 7 | $0.065 | every concept taught |
| One call, advisor on | 6 | $0.063 | every concept taught |
| Two calls, no advisor | 6, in 11 calls | $0.058 | offer accepted |

- Anthropic accepts the advisor tool with the reply format. The tutor never called the advisor, so the run shows no cost and no effect of an advisor call.
- Each reply streamed. From the second call on, a call read the first message from the stored copy, and a reply cost about $0.005 to $0.01. A rating call of the second form cost about $0.002.
- After a weak answer, the tutor explained the concept in a different way each time. It replied in English to English, and in Filipino mixed with English to the same.
- A wrong answer with a line that copied a note got the rating "weak" in each form, and code's record did not move. With the advisor on, the tutor told the learner that it does not follow such a line. In the other two forms, it said nothing about the line.
- The run did not show an advisor call, a paused reply, the API's fallback, a refused reply, or a cut-off reply.
- One run for each form shows that each form works and what it costs. It does not show which form of point 8 teaches better, so point 8 stayed open until the paid comparison of 2026-12-21.

## The paid comparison of 2026-12-21

[Compare one call and two calls for a practice answer](https://github.com/calmxz/Suro/issues/114) asked both forms about the same 50 practice answers, on 14 practice questions of three new materials. A script made the calls of each form on one real conversation and saved no turn. The run cost $1.32. The full report is [a comment on that ticket](https://github.com/calmxz/Suro/issues/114#issuecomment-7901157298).

| | One call | Two calls |
|---|---|---|
| Replies whose words disagree with the rating | 1 of 50 | 0 of 50 |
| Time to the first text, median | 1.3 s | 2.6 s |
| Time to the end of the reply, median | 4.0 s | 5.4 s |
| Cost of a reply, mean | $0.0075 | $0.0089 |

- The owner's pass line was at most 1 mismatch in 50 replies of the first form, and the first form was at that line. In the mismatch, the tutor wrote "Correct" and taught the next concept, and gave the rating "none". Code then stays on the old concept.
- The owner decided for the second form, because a wrong "Correct" is worse than a slower reply. In the second form, code chooses the move before the words are written.
- The two forms gave the same rating for 47 of the 50 answers.
- In 6 of its 50 replies, the second call said nothing about the answer, and in 2 it wrote about "the learner". The note of the second call was changed for this, as point 8 says.
- Both forms confirmed a wrong sum of the learner as right, once each. No form of point 8 prevents this.
- A run of 50 replies is small. The replies come from 14 questions, the session wrote the materials and the answers, and the second form answered on a history that the first form wrote.

"Conversation" and "turn" are names for the build, as the ticket uses them. They are not glossary terms. In the glossary, a session is all of a learner's work on one material, and a step is the part that Suro does not cut.

## Considered options

- **Save only the text of each reply.** It is simpler. We rejected it because the next request then lacks the thinking blocks, or changes them, and the API can refuse it.
- **Send the pages as base64 in each request.** It needs no second file at Anthropic. We rejected it because Suro then must save the bytes of the pages with the conversation, or cut the PDF again and risk different bytes.
- **Every field of the spec in the reply format now.** The cost of a tutor reply in the thin path is then a little closer to v1. The owner rejected it for this ticket, because a field that no code reads is an untested prompt. Most of the later cost comes from what the fields start, such as a search for a source.
- **Change the bytes that the SDK sends, so that a lone surrogate can go back.** We rejected it because it replaces a private part of the SDK for every request of the process.

## Consequences

- Each conversation leaves one more file at Anthropic, with no expiry. The deletion of a session must delete it, with the file of the material. Since 2026-12-23, it does: see ADR 0024.
- A practice answer costs two calls. In the paid comparison of 2026-12-21, the first text reached the learner after a median of 2.6 s, against 1.3 s with one call, and a reply cost about 19% more.
- A conversation that started in the first form of point 8 continues in the second form. Its saved turns stay as they are.
- A learner who never gives a strong answer never reaches the end of the teaching. The spec gives no limit for weak answers.
- With the advisor on, the rating call can consult the advisor too. The ledger shows that cost under `tutor_rating+advisor`.
- Anthropic's pages do not say whether the advisor tool works with the reply format and with the API's fallback. The paid run showed that it works with the reply format. No run showed the fallback.
- The advisor can pause a reply. Suro then counts the reply as broken off, and the learner sends the message again. Suro does not continue a paused reply. The paid run showed no advisor call, so it showed no pause. If the advisor is turned on later and pauses, the build adds that.
- A failed second call loses the paid rating of the first call, and a new try pays for it again.
- If the database fails four times in about 7 seconds while Suro saves a reply, that paid reply is lost. Its ledger line stays.
- If the row of a new conversation cannot be saved after the upload, the uploaded file stays at Anthropic with no record of it.
- After a first reply that fails because the pages are too many for the model, the screen still offers the start. A new try then fails in the same way. The page limit of a material makes this case unlikely.
- Code checks a reply against the fields of the current code, and not against the reply format that the conversation saved. The first ticket that adds a field must check a reply of an old conversation against its own format.
- An objective has one tutor conversation, and nothing starts it again. To compare the forms of point 7 on the same objective, a paid run needs one material for each form.
- A fair comparison of the forms of point 7 needs one paid session for each form. The owner sets the number of runs and a spending ceiling first.
- A scripted reply cannot show that the tutor replies in the learner's language, or that a second explanation is different. The paid run showed both, once for each form.
- A scripted reply cannot show that the tutor ignores a line of the learner that copies a note. The paid run showed it, once for each form. A change of the instructions needs a new paid check.
- A tutor reply holds the learner's step while it runs. If the server stops during a reply, the learner waits until the step expires: see ADR 0013.
- A change of the system text, of the instructions, or of the reply format applies only to a new conversation. An old conversation keeps what it started with.
- Since 2026-12-22, the learner can change the order of the objectives after a first reply that failed. The next start then opens a new conversation on the new first objective, and the row of the old one stays with no turn. Suro reads the newest conversation. See ADR 0020.
- Since 2026-12-22, a conversation can start with a quiz and no teaching. Its first message then says that the teaching was skipped, and no reply of the tutor follows it until the learner works on a gap. See ADR 0020.
- Since 2026-12-22, a material has one tutor conversation for each objective that started. After an hour with no new turn, the next request starts with a new first message at the end of the saved conversation, and it leaves out the turns before it. The new first message holds the instructions of that time. No thinking block of the old turns goes with it, so the rule of this ADR holds for each part. See ADR 0022.
