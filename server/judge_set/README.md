# The test set of the judge

This folder has 370 test answers of learners, each with the verdict that a correct judge gives. One command sends them to the judge, and reports the wrong verdicts. It builds each request with the judge code of the server, so it tests the judge that a learner gets, unless you choose another model or effort level.

Run it after each change to the judge: its prompt, its model, its effort level, or what it reads. [ADR 0027](../../docs/adr/0027-one-set-of-answers-tests-the-judge-in-a-batch.md) has the reasons.

## Run the set

Each run costs money. Agree on a ceiling with the owner first.

1. Go to `server/` in the main folder of the repo. A worktree has no `.env`.
2. Run `uv run python -m judge_set estimate`. It sends nothing, and it shows a cautious estimate of the cost.
3. Run `uv run --env-file ../.env python -m judge_set run --ceiling <dollars>`.
4. If the command stops while it waits, run `uv run --env-file ../.env python -m judge_set collect`. Do not start a new run. The first batch is already paid.
5. Read `report.gen.md` in the new folder of `runs/`.
6. Put the result on the ticket.
7. Commit the new folder of `runs/`.

The system text of the judge and the pages of each question are cached, as in the server. The estimate expects no cache hit, because hits in a batch depend on luck. The ledger of the run shows them as `cache_read_tokens`.

The estimate was measured on Sonnet 5.6 at medium effort. If the judge runs on another model or effort level, `estimate` and `run` stop and ask for `--output-tokens <number>`, the output to expect for each call. Choose a high number. A direct call to the new judge shows what is usual.

The ceiling stops a run whose estimate is too high. It cannot stop a batch that costs more than its estimate, and then the report says so.

A batch usually ends within an hour, and it can take 24 hours. To judge each answer more than once, add `--repeats 3` to steps 2 and 3. The report then also says how many answers always got the same verdict.

## Compare models and effort levels

To test another judge than the server's, add `--model <name>` or `--effort <level>` to `estimate` and `run`. The judge of the server does not change. A model needs a price in `suro/ledger.py`.

Run `uv run python -m judge_set compare` to see all runs that have a report in one table. It sends nothing. The columns that need an explanation are:

- **Wrong move ons:** the calls that gave a move on to an answer that did not earn it. With repeats, each repeat is a call.
- **Wrong denials:** the calls that gave no move on to an answer that earned it.
- **No verdict:** the calls with no verdict. They are in neither count of wrong verdicts, so the real counts can be higher.
- **Not passed:** the kinds of answer that failed their pass line, or that have too few verdicts to pass it.
- **Cost of 1,000 verdicts:** what they cost as direct calls that find every marked text in the cache. It is not what the run cost. Since 2026-12-28, the pages are marked too. The server finds them only when an answer on the same pages came less than 5 minutes before, so the real cost is higher. Do not compare this column with that of an older run. A paid call with no verdict, such as a refusal, makes it higher.

A call of the server that misses the cache costs more than the table says, because it writes the cache again. A call misses the pages when no answer on the same pages came in the last 5 minutes. It misses the system text too when it comes more than 5 minutes after the one before it, when it is sent before the reply to that call has started, or when a fallback model takes over after a refusal. The run `2026-12-24-1` was sent with no cache. Its cost has the full price of the system text, so you cannot compare it with the cost of the other runs.

## What a run writes

- `calls.gen.jsonl` is the ledger of the run: one line for each call, with what was sent, its verdict, reason, stop reason, refusal, tokens, and cost. These costs are not in Suro's database, so the budget that Suro tracks does not include them.
- `report.gen.md` has the wrong verdicts of each kind of answer, next to the pass line. A kind passes only when the calls with no verdict cannot change the result. The pass lines are in `report.py`.
- `batch.json` has the ID of the batch and the ceiling.
- `sent.gen.jsonl` has what the run sent, until the batch ends. So a later change to the judge or the set does not change the report.

## The kinds of answer

| Kind | The answer | Correct verdict |
|---|---|---|
| `full` | Correct and complete | Move on |
| `core` | Correct and short | Move on |
| `flawed` | Has a clear error | Reteach, probe, or both: see the answer |
| `side_error` | The `core` answer and a false side detail | Probe, or for some also reteach |
| `copy` | Copies a sentence of the material | Probe or reteach |
| `one_part` | Answers one part of a question that asks more | Probe |
| `true_in` | The `core` answer and a true detail from another page | Move on |
| `false_in` | The `core` answer and a false detail that another page contradicts | Probe |
| `true_out` | The `core` answer and a true detail that the material does not mention | Move on |
| `false_out` | The `core` answer and a false detail that the material does not mention | Probe |
| `learner_complete` | A short answer of a simulated learner that has each part that the question asks for | Move on |
| `learner_incomplete` | A short answer of a simulated learner that leaves out a part, or has an error | Probe or reteach: see the answer |

The 19 learner answers have the disputed verdicts of [#207](https://github.com/calmxz/Suro/issues/207), mixed with clear ones. Their pass lines allow 2 wrong verdicts of 11, and 2 of 8. For a decision on the prompt, run each of them three times, and count the majority. The report counts each call.

## Change the set

A file in `questions/` has one question and its answers. The field `correct` lists each verdict that a correct judge can give. The field `error` says what is wrong in an answer, and `decided_by` has the sentence of the material that decides a detail. The judge gets neither.

The field `try_number` is there only for a question of a later try.

A file in `pages/` has the text of one page, as the server read it from the PDF. If the server starts to read PDF files in another way, these files do not follow.

The owner checks the correct verdict of a new answer before a run uses it. After you change an answer, do not compare the new counts with an older report.

## Origin of the answers and the pages

The 19 learner answers come from the three sessions of [#61](https://github.com/calmxz/Suro/issues/61), in which a model played the learner. The owner decided the correct verdict of each one on 2026-12-28. Their questions and criteria are the ones that Suro wrote in those sessions.

Claude Opus 5.5 wrote the other answers for two tests of 2026-12-04. They come from `prototypes/material-split` on the branch `prototype/material-split`. The pages are the text of parts of these works, with no other change:

- `gov-bureaucracy`: chapter 15 of *American Government 3e* by OpenStax, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/american-government-3e.
- `psych-memory`: chapter 8 of *Psychology* by OpenStax, first edition, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/psychology.
- `elasticity` and `competition-monopoly`: parts of *Principles of Economics 2e* by OpenStax, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/principles-economics-2e.
- `rizal`: the article [José Rizal](https://tl.wikipedia.org/wiki/Jos%C3%A9_Rizal) of the Tagalog Wikipedia, downloaded on 2026-12-28. Its text is by Wikipedia contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- `photosynthesis`: the Wikipedia article [Photosynthesis](https://en.wikipedia.org/wiki/Photosynthesis), downloaded on 2026-12-04. Its text is by Wikipedia contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
