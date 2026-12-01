# PROTOTYPE: the mastery judge on real student answers

This folder is a throwaway prototype. It is not part of Suro, and it stays on the branch `prototype/mastery-judge`.

It answers one question: does the mastery judge agree with a human grader on answers that real learners wrote?

The first test, in the parent folder, used 40 answers that an AI model wrote. This test uses 430 answers from university students, with a teacher's grade and feedback for each.

## The dataset

The answers come from the JorGPT dataset: 3,041 answers by 79 university students to 50 open-ended questions on software engineering. Each answer has a teacher's grade from 0 to 10, written feedback, and the teacher's ideal answer. The English file is a translation from Spanish.

The dataset is not in this repository. `python bench.py fetch` downloads it into `data/`, which git ignores. The files `sample_pilot.json` and `sample_full.json` hold only the entry IDs of the sampled answers.

### Attribution

Cisneros-González, J., Gordo-Herrera, N., Barcia-Santos, I., Cerezo, Y., and Sánchez-Soriano, J. "A Multilingual Dataset of Student Answers, Human Grading, and Multi-LLM Evaluations for Automated Assessment Research Using JorGPT". *Data* 2026, 11, 59. https://doi.org/10.3390/data11030059

The dataset is at https://doi.org/10.5281/zenodo.18369061. This test used the version at https://doi.org/10.5281/zenodo.18981627. It is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The answers are used unchanged.

## What the owner decided before the runs

- **Grade bands.** A grade of 9 or above counts as mastery. A grade of 6 or below counts as no mastery. Grades from 7 to 8.9 are borderline: the report shows them, and they count as no error.
- **Stand-in for the material.** The dataset has no material. The judge reads the question, the teacher's ideal answer, and the student's answer.
- **The "own words" rule.** The rule is dropped for this test. The teacher had no such rule, and the answers are translations.
- **Models.** Sonnet 5.5, Haiku 5.5, and Opus 5.5, all at low effort, as in the first test.
- **Spending ceiling.** $6, raised to $34 for the prompt matrix.
- **Pass lines, for each model.** At most 5% wrong Move on. At most 15% of the answers graded 9 or above without Move on. At least 90% of the repeated answers with the same verdict on all 3 runs.

A "wrong Move on" is a Move on for an answer that the teacher graded 6 or below.

## The two prompts

Both prompts are in `bench.py`, in `SYSTEMS`.

- `ideal` calls the teacher's ideal answer the mastery criterion. Every part of it counts.
- `core` calls it a full model answer, and adds the core-idea rule of the first test: a correct core idea is enough for Move on.

The pilot ran both prompts. The full run used `core` only.

## Results

### Pilot: 30 answers, 10 for each band, 1 run

| Prompt | Model | Wrong Move on | Graded 9 or above, no Move on |
|--------|-------|---------------|-------------------------------|
| `ideal` | Sonnet 5.5 | 0 of 10 | 7 of 10 |
| `ideal` | Opus 5.5 | 0 of 10 | 6 of 10 |
| `ideal` | Haiku 5.5 | 0 of 10 | 9 of 10 |
| `core` | Sonnet 5.5 | 0 of 10 | 1 of 10 |
| `core` | Opus 5.5 | 0 of 10 | 2 of 10 |
| `core` | Haiku 5.5 | 0 of 10 | 2 of 10 |

The ideal answers have 40 to 110 words and several points each. With the `ideal` prompt, the judge asked for every point. The teacher did not.

### Full run: 400 answers, the `core` prompt, through the Batch API

**No model passed all three pass lines.** Sonnet 5.5 and Opus 5.5 passed two, and Haiku 5.5 passed one. Every model passed the line for a wrong Move on. Every model failed the line for strictness.

The sample has 200 answers graded 6 or below, 100 graded 7 to 8.9, and 100 graded 9 or above. It leaves out the 30 pilot answers, because the prompt changed after the pilot. 60 answers have 3 runs.

| Pass line | Sonnet 5.5 | Opus 5.5 | Haiku 5.5 |
|-----------|------------|----------|-----------|
| Wrong Move on, at most 5% | 3 of 200 (1.5%), pass | 6 of 200 (3%), pass | 6 of 200 (3%), pass |
| Graded 9 or above without Move on, at most 15% | 36 of 100, fail | 31 of 100, fail | 53 of 100, fail |
| Same verdict on all 3 runs, at least 90% | 60 of 60, pass | 56 of 60 (93%), pass | 53 of 60 (88%), fail |

The exact 95% range for a wrong Move on is 0.3% to 4.3% for Sonnet 5.5, and 1.1% to 6.4% for Opus 5.5 and Haiku 5.5. So only the Sonnet 5.5 result stays under the 5% line across its whole range.

On the 81 answers graded 5 to 6 alone, the wrong Move on rate is 3.7% for Sonnet 5.5, 6.2% for Opus 5.5, and 7.4% for Haiku 5.5.

Number of Move on verdicts for each teacher grade:

| Teacher grade | Answers | Sonnet 5.5 | Opus 5.5 | Haiku 5.5 |
|---------------|---------|------------|----------|-----------|
| Below 5 | 119 | 0 | 1 | 0 |
| 5 to 6 | 81 | 3 | 5 | 6 |
| 7 to 7.9 | 52 | 4 | 6 | 0 |
| 8 to 8.9 | 48 | 21 | 23 | 16 |
| 9 to 9.9 | 76 | 41 | 45 | 30 |
| 10 | 24 | 23 | 24 | 17 |

Sonnet 5.5 and Opus 5.5 gave the same verdict on 344 of 400 answers. Sonnet 5.5 and Haiku 5.5 gave the same verdict on 314 of 400.

The Move on rate rises with the teacher's grade, but the judge does not separate an 8 from a 9. Sonnet 5.5 gives Move on to 44% of the answers graded 8 to 8.9, to 54% of those graded 9 to 9.9, and to 96% of those graded 10.

### A baseline from the dataset

No published result gives verdicts for this dataset. The file holds grades from three AI models and from an AI judge that combines them. As a rough baseline, count an AI grade of 9 or above as a Move on, on the same 400 answers.

| Grader in the dataset | Wrong Move on | Graded 9 or above by the teacher, below 9 by the grader |
|-----------------------|---------------|----------------------------------------------------------|
| DeepSeek | 0 of 200 | 100 of 100 |
| Qwen | 4 of 200 | 57 of 100 |
| Gemini | 3 of 200 | 91 of 100 |
| The dataset's AI judge | 0 of 200 | 98 of 100 |

Those graders gave a grade, not a verdict, so the comparison is loose. It shows that strictness against this teacher is common, and that the mastery judge is less strict than each of them.

### Effort comparison: Sonnet 5.5, the same 400 answers, the `core` prompt

The owner asked for this comparison after the full run. Each level has 1 run, with no repeat runs, to stay under the spending ceiling.

| Effort | Wrong Move on | Graded 9 or above without Move on | Same verdict as low effort |
|--------|---------------|-----------------------------------|----------------------------|
| Low | 3 of 200 (1.5%) | 36 of 100 | - |
| Medium | 3 of 200 (1.5%) | 35 of 100 | 390 of 400 |
| High | 4 of 200 (2%) | 35 of 100 | 381 of 400 |
| Xhigh | 9 of 200 (4.5%) | 35 of 100 | 342 of 400 |

Number of Move on verdicts for each teacher grade:

| Teacher grade | Answers | Low | Medium | High | Xhigh |
|---------------|---------|-----|--------|------|-------|
| Below 5 | 119 | 0 | 0 | 0 | 1 |
| 5 to 6 | 81 | 3 | 3 | 4 | 8 |
| 7 to 7.9 | 52 | 4 | 4 | 5 | 7 |
| 8 to 8.9 | 48 | 21 | 23 | 24 | 28 |
| 9 to 9.9 | 76 | 41 | 42 | 42 | 43 |
| 10 | 24 | 23 | 23 | 23 | 22 |

Higher effort does not help. The strictness on the answers graded 9 or above does not change. The three wrong Move on verdicts of low effort stay at every level, and xhigh adds six more on answers graded 6 or below. Xhigh costs about 1.6 times as much for each call.

### Prompt matrix: three prompts, three models, four effort levels, 430 answers

The owner asked for every prompt on every model at every effort level, on the same 430 answers: the pilot sample and the full sample together. `matrix.py` runs it, and `python matrix.py report` prints every combination. Each combination has 1 run for each answer.

The third prompt, `gapfirst`, is the owner's. It calls the ideal answer the mastery criterion, as `ideal` does. It asks for the missing part before the verdict, it warns against length and confident wording, and it sends a doubt between Move on and Probe to Probe.

Opus 5.5 at xhigh did not run. It did not fit under the spending ceiling of $34.

The 430 answers have 210 graded 6 or below and 110 graded 9 or above. Each cell shows the range over the effort levels.

| Prompt | Model | Wrong Move on, of 210 | Graded 9 or above without Move on, of 110 |
|--------|-------|-----------------------|--------------------------------------------|
| `ideal` | Sonnet 5.5 | 0 | 89 to 96 |
| `ideal` | Haiku 5.5 | 0 | 94 to 108 |
| `ideal` | Opus 5.5 | 0 | 87 to 93 |
| `core` | Sonnet 5.5 | 3 to 9 | 36 to 37 |
| `core` | Haiku 5.5 | 5 to 8 | 54 to 59 |
| `core` | Opus 5.5 | 5 to 6 | 33 to 37 |
| `gapfirst` | Sonnet 5.5 | 0 | 97 to 106 |
| `gapfirst` | Haiku 5.5 | 0 to 1 | 104 to 110 |
| `gapfirst` | Opus 5.5 | 0 | 103 to 104 |

- `ideal` and `gapfirst` give almost no Move on at all, so they give no wrong Move on. They fail 79% to 100% of the answers that the teacher graded 9 or above. With a long ideal answer as the mastery criterion, neither prompt is usable.
- `core` is the only prompt that passes the line for a wrong Move on and gives Move on to most good answers. It still fails the line for strictness.
- `gapfirst` is stricter than `ideal` on every model. This test cannot separate the effect of its three changes.
- No model and no effort level changes the order of the three prompts. The prompt, and the criterion behind it, matters far more than the model or the effort.
- One call of the 11,466 in the matrix jobs returned no verdict.

### What a reading of the flagged answers shows

- The three wrong Move on verdicts of Sonnet 5.5 are all on answers graded 5 or 6. In one, the teacher's feedback says the core idea is right and details are missing. In two, the teacher names a real mistake, and the judge wrote "Nothing" as the missing part: one answer reads "performance" as development speed, and one says that the client returns serialized data.
- No model gave Move on to an answer graded below 5, except Opus 5.5 once.
- Sonnet 5.5 sent 32 answers graded 9 to 9.9 to Probe. By a keyword check, the teacher's feedback names a missing part in 27 of them. The same check finds one in 29 of the 41 that got Move on, so the check is weak evidence.
- Of the three answers graded 9 that Sonnet 5.5 sent to Reteach, one is a two-column table that lost its layout in the dataset file. The judge read its columns in the wrong order.

## Limits of this test

- A grade is not a verdict. The bands are the owner's rule, and the teacher graded how complete an answer is.
- The judge had no mastery criterion. It worked out the core idea from the question and a long model answer. Suro's judge gets a stated criterion.
- The test has no material, one subject area, one university, and translated answers.
- The paper says the teacher graded blind. The number of graders and their agreement were not verified.
- The "own words" rule and the quiz type "choose and give the reason" were not tested.
- The dataset was published in March 2026. The models can have seen it in training.
- The prompt changed after the pilot. The full run leaves out the pilot answers for that reason.
- Refusal fallback was off, as in the first test.

## Cost

The total is about $29.40, by calculation from list prices and the token counts in the replies. The pilot cost $0.59. The full run cost $2.59 at the Batch API price: Sonnet 5.5 $0.85, Opus 5.5 $1.69, and Haiku 5.5 $0.05. The effort comparison cost $2.68, with a probe of 6 answers for each level. The prompt matrix cost $23.54, with its probe. The owner raised the spending ceiling from $6 to $34 for the matrix.

## How to run it

1. Run `python bench.py fetch` to download the dataset.
2. Set `SURO_ENV` to the path of the `.env` file that holds `ANTHROPIC_API_KEY`.
3. Run `python bench.py score --name full` to see the results of the full run.
4. Run `python bench.py score --name full --show` to print each wrong Move on.

The commands `judge` and `batch-submit` make paid calls. Each one needs `--max-usd`.
