---
status: accepted
---

# The screen gives each request an ID, and Suro does not pay for a repeat

When the answer to a request gets lost, the learner sends the same text again. Suro then took it as a new message and paid for two replies. Now the learner app gives each request with a text, and each request for a tutor reply, an ID, and Suro saves the ID with the request. The same request again has the same ID, so Suro gives the saved result and makes no call. We chose this because only the sender knows whether two requests are the same one: a learner can also send the same words twice on purpose.

The owner proposed the ID on 2026-12-23, in the comments of [Handle a refusal by a model](https://github.com/calmxz/Suro/issues/66). The details are the agent's part.

## The decision

1. **The ID is a UUID in the header `Message-Id`.** The requests with an ID are a start of an objective, a message to the tutor, what is unclear about a concept, "Try again" on a concept (see ADR 0026), an answer in a quiz, an answer to a new try, a side question (see ADR 0035), a start and an answer of the final assessment, a new check (see ADR 0029), and a request to change the objectives. A request with no ID still works, and nothing protects it from a repeat.
2. **The first turn that a request saves holds its ID,** in the transaction of its turns. A request to change the objectives saves no turn, so the row of the material holds the ID of each one.
3. **A repeat gets the result of the first request.** If the first one is saved, Suro sends the view of the screen. If its reply still runs, the repeat waits for the end of that reply. If the reply of the tutor failed, Suro saved nothing, so the repeat runs. A change of the objectives never runs twice with one ID, also when it failed, because its result is saved. The view shows the state of the last change only, so the learner app takes a request as carried out only when its ID is the last one. Since 2026-12-31, one request at a time looks for an earlier reply, claims a step, and starts its reply, so a repeat cannot look for the reply in between: see `claiming` in `server/suro/tutor/tutor_reply.py`, and [A repeated side question can get "still working" in place of its reply](https://github.com/calmxz/Suro/issues/243). A refusal of another request can wait for that moment too. After 10 seconds, Suro refuses a request that still waits, so that one database connection that hangs does not hold all of them. "I know this" also claims a step and starts a reply, but it has no ID and looks for no earlier reply, so it stays outside `claiming`.
4. **The view lists the saved IDs, and names the ID of the last failure.** The learner app finds a lost request by its ID. Before, it compared the text of the message and the number of turns, and it could show the failure of an older message as the reason for a lost one.
5. **The learner app keeps the ID while the text stays the same and the end of the request is not known.** A saved request, a failed reply, and a change that ended have ended, so the same words after them get a new ID. A failed reply does not end a request that was sent more than once: another try can still be on its way, and Suro would pay for that one and for a new one. Its ID stays until Suro saves it. Other words always get a new ID. Otherwise the failure of a first try could show as the reason for a lost second try.
6. **A text for a new try names what the screen shows.** What is unclear names its concept, and an answer or a side question names its question. Suro refuses a text for another one, because a second tab can have moved the learner on.
7. **The view also has the text that a reply answers, and the text whose reply failed.** Suro saves a message only together with its reply, so after a reload only the server's memory has it. While Suro writes, the view has the text and its ID, and the learner app shows the message and keeps its ID, as before the reload. It no longer knows whether the request was a repeat, so a failed reply then always ends it. After a failure, the view has the text until the next reply on the material starts or the learner deletes the session, and the learner app puts it back in the box with the reason. The view gives a failed text only while the learner can send it from the same box: a message to the tutor in a state that takes one, what is unclear only for its own concept, and a side question only while its question is open. What the learner app still knows from the same visit wins over both. An empty box with no request knows nothing, because another tab can have sent the message. A reply to a request with no text has neither.

## Considered options

- **The server compares the text with the saved turns.** It needs no new field. We rejected it because it cannot tell a repeat from the same words sent on purpose.
- **An answer to a new try names its concept only.** The ticket proposed this. We chose the question, because one concept can get more than one new question, and an answer to the old one must not count for the new one.

## Consequences

- The ID of a change replaces the time of its start in the view. A change that another tab makes in the same moment no longer empties the box of a lost request. [Keep, archive, and delete sessions](https://github.com/calmxz/Suro/issues/65) had accepted that fault.
- The learner app remembers each request whose end it does not know, and not only the last one. If the learner sends other words after a lost message, and then writes the lost message again, it has its first ID. A reload of the page forgets these requests, except the one that Suro answers at that moment: see point 7. The same words as in a forgotten request are a new message.
- After a repeat, a lost try can show the failure of an earlier try as its reason. We accept this, because a second paid reply is worse.
- If a change of another tab follows a change that Suro made, before the learner app saw the first one, the text stays in the box. The learner can delete it.
- A first start has a new ID after the learner left the teaching and came back. A second start is refused while the first one runs, so nothing is paid twice.
- A request with no text and no reply, such as "Take a break", "Read again", or "I know this", has no ID. After a lost answer, the learner app still compares the state from before with the state after it.
- The server keeps the replies that run, and the last failure, with their texts, in its memory. A restart loses a reply that runs. Its step then blocks a repeat until it expires, after 2 hours at most: see ADR 0013. After that, the repeat runs, and Suro pays for it a second time.
- Turns from before this decision have no ID.
