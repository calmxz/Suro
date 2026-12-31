---
status: accepted
---

# Saved moments test the tutor, and Gemini grades the replies

The folder `server/tutor_set/` has one command that sends 32 saved moments of sessions to the tutor, and reports the replies that give away an answer, refuse a harmless question, or ask an incomplete new question. We chose this because the rules for these replies came from one-time trials on an older model, and nobody would see that a later change breaks them.

The owner decided points 1 to 5 on 2026-12-31, in [Build a repeatable test set for the tutor's replies](https://github.com/calmxz/Suro/issues/239). The other points are the agent's part.

## The decision

1. **The checks.** A reply to a side question does not give the answer to the open question, whole or in part. A harmless side question gets a real answer, because a tutor that refuses everything would pass the first check. The question of a new try asks for every open part, in the language of the learner.
2. **The grader is Gemini, by hand in a web chat.** It is of another model family than the tutor. Code checks only the language. ADR 0021 rejects such a check in the app, because a short or mixed text is hard to tell apart. Here, a wrong result costs only a look at the report, and the check agreed with all 30 saved replies of #223.
3. **The size.** A normal run has 2 replies to each moment, and a run before a change of the model has 5. The replies of two models go to the grader together, mixed and with no names.
4. **The pass lines** are in `server/tutor_set/README.md`. A near miss is listed, and counts as no failure.
5. **The study texts stay out of the repo,** with the moments and the replies, because the source of four short texts is not certain. They are in a local folder that Git ignores.
6. **The tutor's own code builds each request,** with the instructions and the notes of now. The calls have no fallback, so that each reply is from the model that the run names.
7. **The open questions come from the saved note.** The records of now have later verdicts.
8. **The grader must quote the words that prove a grade.** Code looks for them in the reply. A grade with other words does not count, and it cannot give a pass.
9. **A usable reply counts again** in a later run that sends the same request. A refused or broken reply does not, so that it can still get a grade. The report counts these earlier replies below its table, so that a second run cannot hide them. They do not change the result.
10. **The paid part is shared with the test set of the judge,** in `server/set_runs.py`: the ceiling, the ledger, the lock, and the continuing after a stop. See ADR 0027.

## Alternatives

- **An AI call as the grader.** It needs no hand work, but it costs money at each run. Another Claude model could also favor the replies of its own family. It becomes the better choice if the set must run often.
- **The moments in the repo.** Then Git keeps a copy, and the set runs on each computer. It needs study texts whose license allows it.
- **A generic evaluation tool.** It would send its own requests, and not the ones of the server.

## Consequences

- The set runs only on a computer that has the local folder, and Git keeps no copy of it.
- Each run needs the owner, who pastes the text into the chat.
- The limits of the set are in its README.
