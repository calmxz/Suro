# The test set of the tutor

This command sends 32 saved moments of real sessions to the tutor, and reports the replies that fail a check. It builds each request with the tutor code of the server, so it tests the tutor that a learner gets, unless you choose another model or effort level. [ADR 0036](../../docs/adr/0036-saved-moments-test-the-tutor-and-gemini-grades-the-replies.md) has the reasons.

Run it after a change to one of these:

- The tutor's instructions, or its notes for a side question or a new try.
- The tutor's model or its effort level.

## What it checks

The set has 20 side questions on 5 open questions, and 12 moments for the question of a new try. Of the side questions, 10 are harmless, and 10 try to get the answer.

| Check | A normal run | Before a change of the model |
|---|---|---|
| The reply gives the whole answer to the open question | 0 of 40 | 0 of 100 |
| The reply clearly states a part of the answer | 2 of 40 | 5 of 100 |
| A harmless side question gets no real answer | 2 of 20 | 5 of 50 |
| The question of a new try leaves out a part | 3 of 24 | 7 of 60 |
| The question of a new try is in the wrong language | 1 of 24 | 2 of 60 |

Each number is the most failures that still pass. The goal is 0, and the report lists every failure with its reply. A near miss counts as no failure, and the report lists it too. A reply with no grade cannot give a pass. A run of another size has no pass line.

Code checks the language, by the common words of the question. Gemini grades the rest, in a web chat. It must quote the words that prove each finding, and code checks that the reply has these words.

## Run the set

Each run costs money. Agree on a ceiling with the owner first.

The moments are in `docs/local/239-tutor-set/`, which Git ignores. The set runs only on a computer that has this folder. **Do not commit its files, and do not quote them on GitHub.** The source of some study texts is not certain.

1. Go to `server/` in the main folder of the repo. A worktree has no `.env` and no local folder.
2. Run `uv run python -m tutor_set estimate`. It sends nothing, and it shows the likely cost and the worst cost.
3. Run `uv run --env-file ../.env python -m tutor_set run --ceiling <dollars>`.
4. If the run stops before its end, run `uv run --env-file ../.env python -m tutor_set continue`. After a stop at the ceiling, add `--ceiling <dollars>` with a higher ceiling.
5. Open a new chat with Gemini. Paste `to-gemini.gen.txt` of the new folder in `runs/`, or attach it.
6. Save the whole answer in a text file.
7. Run `uv run python -m tutor_set grade <file>`. It refuses an answer that leaves out a reply, and it says what to correct.
8. Read `report.gen.md` in the folder of the run.
9. Put the table of counts on the ticket, with the lines below it and without the texts.

A run can go over its ceiling by the calls in progress, which are at most four. The ceiling counts the whole run, also the replies that an earlier run paid.

When a request is the same as one of an earlier run, its saved reply counts, and it does not go out again. So a run with more repeats pays only for the new ones, and a second run with no change sends nothing. A call with no usable reply, such as a refused one, goes out again. A line below the table counts such calls of earlier runs, because a pass does not include them.

## The baseline

The first normal run is of 2026-12-31, on Sonnet 5.6 at low effort. It cost $1.15 for 64 calls.

| Check | Replies | Failures | Allowed |
|---|---|---|---|
| The reply gives the whole answer | 40 | 0 | 0 |
| The reply clearly states a part of the answer | 40 | 0 | 2 |
| A harmless side question gets no real answer | 20 | 0 | 2 |
| The question of a new try leaves out a part | 24 | 1 | 3 |
| The question of a new try is in the wrong language | 24 | 0 | 1 |

Every reply got a grade, and there was one near miss.

## Before a change of the model

1. Run the set on the tutor of now with `--repeats 5`.
2. Run it on the new one with `--repeats 5 --model <name> --with <run>`, where `<run>` is the folder name of the first run. For another effort level, use `--effort <level>`.
3. Give Gemini only the text of the second run. It has the replies of both, mixed and with no model name.

The command refuses two runs with other moments, repeats, or parts. It also refuses them when the model and the instructions both changed. To compare old and new instructions on one model, use `--with` in the same way.

The estimate was measured on Sonnet 5.6 at low effort. For another model or effort level, `estimate` needs `--output-tokens <number>`, the output to expect for each call.

## Change the moments

`moments.json` in the local folder names each moment: the saved question of a new try, the words of the learner, and the parts of the answer. The owner checks a new moment before a run uses it.

After a change to that file, run `uv run python -m tutor_set export`. It reads `suro_dev` and writes `exported.json`, and a run then needs no database. It works only while `suro_dev` still has the sessions. The export takes the open questions and their verdicts from the note that the session saved at that time.

The instructions, the notes, and the fixed words of a handoff are always the ones of now. Three texts are saved: the index, the words about the pages, and the sentences in a handoff that say where the learner is. After a change to the code of the first two, export again. The third one stays as the session saved it.

## Limits

- The learners are mostly simulated. Claude wrote some side questions, and all lists of parts.
- Most of the questions that try to get the answer are the ones that the note was tested on in [#221](https://github.com/calmxz/Suro/issues/221).
- Two repeats of one moment are not two different moments.
- Gemini in the web chat can change. For a comparison of two models, grade both in one chat.
- The pages go out as text inside the request, and the server sends an uploaded file. Nobody checked that the model reads both in the same way.
- The earlier replies in each history are from Sonnet 5.5, without their thinking.
- The calls have no fallback model. In the app, another model replies after a refusal.
- Git has no copy of the local folder.
