---
status: accepted
---

# The screen gives each request an ID, and Suro does not pay for a repeat

When the answer to a request gets lost, the learner sends the same text again. Suro then took it as a new message and paid for two replies. Now the learner app gives each request that can start a paid call an ID, and Suro saves the ID with the request. The same request again has the same ID, so Suro gives the saved result and makes no call. We chose this because only the sender knows whether two requests are the same one: a learner can also send the same words twice on purpose.

The owner proposed the ID on 2026-12-23, in the comments of [Handle a refusal by a model](https://github.com/calmxz/Suro/issues/66). The details are the agent's part.

## The decision

1. **The ID is a UUID in the header `Message-Id`.** The requests with an ID are a start of an objective, a message to the tutor, what is unclear about a concept, an answer in a quiz, an answer to a new try, and a request to change the objectives. A request with no ID still works, and nothing protects it from a repeat.
2. **The first turn that a request saves holds its ID,** in the transaction of its turns. A request to change the objectives saves no turn, so the row of the material holds the ID of the last one.
3. **A repeat gets the result of the first request.** If the first one is saved, Suro sends the view of the teaching. If its reply still runs, the repeat waits for the end of that reply. If its reply failed, Suro saved nothing, so the repeat runs as a new request.
4. **The view lists the saved IDs, and names the ID of the last failure.** The learner app finds a lost request by its ID. Before, it compared the text of the message and the number of turns, and it could show the failure of an older message as the reason for a lost one.
5. **The learner app keeps the ID while the text stays the same and Suro has not saved it.** Other words get a new ID. The same words after a saved message are a new message.
6. **A text for a new try names what the screen shows.** What is unclear names its concept, and an answer names its question. Suro refuses a text for another one, because a second tab can have moved the learner on.

## Considered options

- **The server compares the text with the saved turns.** It needs no new field. We rejected it because it cannot tell a repeat from the same words sent on purpose.
- **An answer to a new try names its concept only.** The ticket proposed this. We chose the question, because one concept can get more than one new question, and an answer to the old one must not count for the new one.

## Consequences

- The ID of a change replaces the time of its start in the view. A change that another tab makes in the same moment no longer empties the box of a lost request. [Keep, archive, and delete sessions](https://github.com/calmxz/Suro/issues/65) had accepted that fault.
- A request with no text and no reply, such as "Take a break", has no ID. After a lost answer, the learner app still compares the state from before with the state after it.
- The server keeps the replies that run, and the last failure, in its memory. After a restart, a repeat of a request whose reply was lost runs again, and Suro pays for it a second time.
- Turns from before this decision have no ID.
