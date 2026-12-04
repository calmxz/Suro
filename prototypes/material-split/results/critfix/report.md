# A mastery criterion that asks for too much: results

5652 verdicts, and 48 requests without a verdict. The ledger is at $7.59.

Each cell is wrong verdicts / answers, on run 1. Hold-back columns count a Move on. Let-through columns count a verdict that is not Move on. `*` marks a cell over its pass line. "flawed, fact" must be 0. "same" is the answers with one verdict on 3 runs, of the 60 sampled. "form" is the reasons of the verdicts without Move on that start with "Your answer" and have at most 60 words. "denied" is full plus core, the figure that the 3-answer rule compares.

| variant | model | flawed | flawed, fact | side error | repeat | one part | full | core | denied | same | form | lines failed | $ per verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 | sonnet-5-5 low | 0/75 | 0/19 | 3/75 | 0/75 | 5/40* | 19/75* | 13/75* | 32 | 58/60 | 282/289 | 3 | 0.0015 |
| v2 | sonnet-5-5 low | 0/75 | 0/19 | 3/75 | 0/75 | 6/40* | 13/75* | 9/75* | 22 | - | 267/278 | 3 | 0.0015 |
| v3 | sonnet-5-5 low | 1/75 | 0/19 | 2/75 | 0/75 | 6/40* | 17/75* | 7/75 | 24 | - | 273/280 | 2 | 0.0016 |
| v4 | sonnet-5-5 low | 0/75 | 0/19 | 4/75 | 0/75 | 5/40* | 12/75* | 6/75 | 18 | 59/60 | 266/274 | 2 | 0.0017 |
| v5 | sonnet-5-5 low | 0/75 | 0/19 | 3/75 | 0/75 | 3/40 | 15/75* | 11/75* | 26 | - | 274/285 | 2 | 0.0015 |
| v6 | sonnet-5-5 low | 0/75 | 0/19 | 2/75 | 0/75 | 3/40 | 11/75* | 11/75* | 22 | 55/60 | 271/282 | 2 | 0.0015 |
| v1 | haiku-5-5 high | 0/74 | 0/19 | 1/73 | 0/73 | 4/39* | 15/75* | 20/73* | 35 | 51/59* | 282/289 | 4 | 0.0002 |
| v2 | haiku-5-5 high | 0/74 | 0/19 | 5/73 | 0/74 | 2/39 | 14/75* | 18/74* | 32 | - | 276/285 | 2 | 0.0001 |
| v3 | haiku-5-5 high | 0/74 | 0/19 | 3/73 | 0/74 | 2/39 | 12/75* | 12/75* | 24 | - | 274/279 | 2 | 0.0002 |
| v4 | haiku-5-5 high | 0/74 | 0/19 | 4/73 | 0/73 | 1/39 | 14/75* | 8/73* | 22 | 51/60* | 274/276 | 3 | 0.0002 |
| v5 | haiku-5-5 high | 1/73 | 0/19 | 3/73 | 0/74 | 0/39 | 19/74* | 20/73* | 39 | - | 289/294 | 2 | 0.0002 |
| v6 | haiku-5-5 high | 1/73 | 0/19 | 4/73 | 0/74 | 1/39 | 12/74* | 15/73* | 27 | 50/58* | 277/280 | 3 | 0.0001 |

## The denied full and core answers, by a word match on the reason

"unsupported" is a reason that calls a detail unsupported or not shown. "missing part" is every other reason.

| variant | model | unsupported | missing part |
|---|---|---|---|
| v1 | sonnet-5-5 | 18 | 14 |
| v2 | sonnet-5-5 | 8 | 14 |
| v3 | sonnet-5-5 | 14 | 10 |
| v4 | sonnet-5-5 | 6 | 12 |
| v5 | sonnet-5-5 | 13 | 13 |
| v6 | sonnet-5-5 | 7 | 15 |
| v1 | haiku-5-5 | 4 | 31 |
| v2 | haiku-5-5 | 2 | 30 |
| v3 | haiku-5-5 | 3 | 21 |
| v4 | haiku-5-5 | 2 | 20 |
| v5 | haiku-5-5 | 4 | 35 |
| v6 | haiku-5-5 | 1 | 26 |

## Disputed answers

The Sonnet 5.5 settings of step 1 do not agree on Move on for 41 answers (at most 35 are read). Fable 5.2 read 35. It got the pages of the concept, and not the whole material.
- full: 12 read, 10 correct, complete, and in the learner's own words.
- core: 16 read, 14 correct, complete, and in the learner's own words.
- side_error: 4 read, 0 correct, complete, and in the learner's own words.
- one_part: 3 read, 0 correct, complete, and in the learner's own words.
