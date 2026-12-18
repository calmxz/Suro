---
status: accepted
---

# Save the tutor conversation whole, and only add to its end

Suro saves every content block of each tutor reply as the API returned it, and sends the blocks back unchanged on the next call. A tutor conversation only grows at its end. Its system text, its tools, and its first message never change. We chose this because Sonnet 5.5 ties each thinking block to everything before it, and a changed earlier message can make the next request fail.

The finding is in a comment of 2026-12-16 on [Teach one objective in the conversation](https://github.com/calmxz/Suro/issues/58), from Anthropic's page on [preserved thinking](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking). The owner decided points 6 to 9 on 2026-12-18, in a later comment on the same ticket. The other points are the agent's part.

## The decision

1. **One conversation for one objective.** A row holds its model, its effort level, its reply format, its system text, its tool definitions, and its two settings from the start. A table of turns holds each message, by its position.
2. **The first message holds the pages, then the index, then the instruction for the job.** This follows point 6 of ADR 0004 and ADR 0008. A fixed cache marker ends it, so later calls read the stored copy.
3. **The pages are a cut of Suro's own copy, uploaded once for each conversation.** The first message refers to the upload by its `file_id`. A new cut of a PDF is not sure to have the same bytes, and the first message must stay the same. The cut holds the pages of the objective and the pages of the earlier concepts that it builds on. It never holds a page that Suro left out as unreadable.
4. **Code's instruction for each learner message is a note in the same user turn, after the learner's message.** The learner's message goes in as a JSON string, so that no line of it can pass for the note. The note starts with "Suro:". Suro saves it, and never shows it to the learner.
5. **A failed reply adds nothing.** After a refused, broken-off, or cut-off reply, Suro saves neither the learner's message nor the partial reply, and the learner app removes the partial text. The ledger line stays. A reply that holds a lone surrogate counts as broken off, because it cannot go back to the API.
6. **The reply format holds only the fields that the ticket uses.** They are the message for the learner, the rating of a practice answer, and whether the message asks a practice question. The message is the first field, so its text can stream to the learner. Each later ticket adds its field with the code that acts on it. This departs from "Every tutor call carries every field" until those tickets are built.
7. **The build tries the tutor with the advisor tool and without it.** A setting chooses one when a conversation starts, and the conversation keeps it, because a change of the tools makes the earlier thinking blocks invalid. The advisor is Opus 5.5, with a cap of 2,048 output tokens and one call for each reply. The rule "No job uses the advisor tool in v1" stays. The owner decided on 2026-12-18 to keep the advisor off, after the paid run of that day: the tutor never called the advisor in six replies. The setting stays in the code, and its default is off. This answers the open point of ADR 0004, point 7, for now.
8. **The build tries two forms of the move after a practice answer.** In the first form, one call rates the answer in a field and writes the next words, by a note that covers a weak answer and a strong one. In the second form, a first call only rates the answer, code chooses the move, and a second call writes the words. A setting chooses the form when a conversation starts. The ledger names the jobs `tutor`, `tutor_rating`, and `tutor_move`, and adds `+advisor` when the advisor is on.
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
- One run for each form shows that each form works and what it costs. It does not show which form of point 8 teaches better, so point 8 stays open.

"Conversation" and "turn" are names for the build, as the ticket uses them. They are not glossary terms. In the glossary, a session is all of a learner's work on one material, and a step is the part that Suro does not cut.

## Considered options

- **Save only the text of each reply.** It is simpler. We rejected it because the next request then lacks the thinking blocks, or changes them, and the API can refuse it.
- **Send the pages as base64 in each request.** It needs no second file at Anthropic. We rejected it because Suro then must save the bytes of the pages with the conversation, or cut the PDF again and risk different bytes.
- **Every field of the spec in the reply format now.** The cost of a tutor reply in the thin path is then a little closer to v1. The owner rejected it for this ticket, because a field that no code reads is an untested prompt. Most of the later cost comes from what the fields start, such as a search for a source.
- **Change the bytes that the SDK sends, so that a lone surrogate can go back.** We rejected it because it replaces a private part of the SDK for every request of the process.

## Consequences

- Each conversation leaves one more file at Anthropic, with no expiry. The deletion of a session must delete it, with the file of the material.
- In the first form of point 8, the tutor's words can disagree with its own rating. Code follows the rating. No test shows how often this happens.
- A learner who never gives a strong answer never reaches the end of the teaching. The spec gives no limit for weak answers.
- With the advisor on, the first call of the second form can consult the advisor too. The ledger shows that cost under `tutor_rating+advisor`.
- Anthropic's pages do not say whether the advisor tool works with the reply format and with the API's fallback. The paid run showed that it works with the reply format. No run showed the fallback.
- The advisor can pause a reply. Suro then counts the reply as broken off, and the learner sends the message again. Suro does not continue a paused reply. The paid run showed no advisor call, so it showed no pause. If the advisor is turned on later and pauses, the build adds that.
- In the second form of point 8, a failed second call loses the paid rating of the first call, and a new try pays for it again.
- The ledger does not name the form of point 8 on the first reply, or on a message that is not a practice answer. To compare the forms, join the ledger lines to the conversation by the material.
- If the database fails four times in about 7 seconds while Suro saves a reply, that paid reply is lost. Its ledger line stays.
- If the row of a new conversation cannot be saved after the upload, the uploaded file stays at Anthropic with no record of it.
- After a first reply that fails because the pages are too many for the model, the screen still offers the start. A new try then fails in the same way. The page limit of a material makes this case unlikely.
- Code checks a reply against the fields of the current code, and not against the reply format that the conversation saved. The first ticket that adds a field must check a reply of an old conversation against its own format.
- A material has one tutor conversation, and nothing starts it again. So each form of points 7 and 8 needs its own material in a paid run.
- A fair comparison of points 7 and 8 needs one paid session for each form. The owner sets the number of runs and a spending ceiling first.
- A scripted reply cannot show that the tutor replies in the learner's language, or that a second explanation is different. The paid run showed both, once for each form.
- A scripted reply cannot show that the tutor ignores a line of the learner that copies a note. The paid run showed it, once for each form. A change of the instructions needs a new paid check.
- A tutor reply holds the learner's step while it runs. If the server stops during a reply, the learner waits until the step expires: see ADR 0013.
- A change of the system text, of the instructions, or of the reply format applies only to a new conversation. An old conversation keeps what it started with.
