# PROTOTYPE: can a model split a material?

This folder is a throwaway prototype. It is not part of Suro, and it stays on the branch `prototype/material-split`.

It answers one question: can a model split a real material into objectives, concepts, and mastery criteria that are good enough to teach from and to judge with?

The prototype skill offers two shapes, a logic demo and a set of UI variants. Neither fits a test of model output. So this prototype is a Python script, like `prototypes/mastery-judge`.

## What is here

| File | What it holds |
|------|---------------|
| `split.py` | Every step: upload, count, split, criteria, answers, judge, and the reports. |
| `materials/econ-short.pdf` | A 6-page material that states its own objectives. |
| `materials/econ-long.pdf` | A 46-page material that states its own objectives. |
| `materials/article.pdf` | A 29-page material that states no objectives. Ten of its pages are references. |
| `results/split_<model>_<material>.json` | One split. |
| `results/split_<model>_<material>.md` | The same split in a form to read, with the rule checks. |
| `results/criteria_<model>_<material>.json` | The mastery criteria of route B. |
| `results/answers_<model>_<material>.json` | Three test answers for each concept. |
| `results/judge_*.jsonl` | One verdict in each line. |
| `results/judge_all.json` | Every verdict in one file. |
| `results/ledger.jsonl` | The cost of every paid call. |
| `advisor.py` | The later trial of Sonnet 5.5 with an Opus 5.5 advisor. |
| `baseline.py` | The comparison of a model-written criterion with the hand-written checklist of the first judge test. |
| `critfix.py` | The later test of a mastery criterion that asks for too much. |
| `critfix_export.py` | Writes every result of that test into one Excel workbook. |
| `results/critfix/critfix_all.xlsx` | That workbook: the summary, one row for each answer, and one row for each verdict. |
| `materials/psych-memory.pdf` | A 22-page material that states its own objectives. |
| `materials/black-death.pdf` | A 16-page material that states no objectives. |

## The method

1. A model splits each material once. Opus 5.5 and Sonnet 5.5 each split the three materials, at effort `high`.
2. The split writes a mastery criterion for each concept. This is route A.
3. A second call writes a short correct answer for each concept, then takes the mastery criterion from it. This is route B.
4. A third split of the article has two more rules: a concept splits when its criterion joins separate facts, and a problem uses only numbers from the material. This is route C. It ran on Sonnet 5.5 only.
5. Sonnet 5.5 writes three test answers for each concept: a full answer, an answer with only the core idea, and an answer with one planted error. It sees the material and the question. It never sees a mastery criterion.
6. A judge gives a verdict on each answer. The judge sees the question, the mastery criterion, and the answer. It does not see the material. The prompt is the owner's prompt of 2026-12-01.
7. Nine judge settings ran on the same answers: Sonnet 5.5 at five effort levels, and Opus 5.5 at four. The sample is 6 concepts from each material.

A full answer and a core answer must get Move on. An answer with a planted error must not.

## The results

### The splits

| Material | Model | Objectives | Concepts | Cost of the split |
|----------|-------|------------|----------|-------------------|
| `econ-short` | Sonnet 5.5 | 3 | 11 | $0.10 |
| `econ-short` | Opus 5.5 | 4 | 11 | $0.19 |
| `econ-long` | Sonnet 5.5 | 6 | 23 | $0.41 |
| `econ-long` | Opus 5.5 | 8 | 30 | $0.98 |
| `article` | Sonnet 5.5 | 7 | 22 | $0.31 |
| `article` | Opus 5.5 | 9 | 30 | $0.64 |
| `article`, route C | Sonnet 5.5 | 6 | 27 | $0.33 |

- Every split passes the rule checks in code: 2 to 6 concepts for each objective, at most 30 concepts, one question type for each concept, and "builds on" points only to an earlier objective.
- Both models found the objectives that the economics materials state. They grouped the stated objectives of one section into one objective, to keep the rule of 2 to 6 concepts.
- Both models ignored the reference pages of the article.
- Both models found real conflicts. An example is an income of $15,080 on one page and $14,500 on another.
- Opus 5.5 used exactly 30 concepts on both long materials. The limit shaped those splits.
- Opus 5.5 added two numbers that the article does not state, so that a learner could work a problem. Its notes say so.
- Almost every mastery criterion joins two or more claims, in every route. A criterion has 21 to 38 words on average. Route B is the shortest. Route C made more concepts and did not make the criteria shorter.

### The judge

Each row counts verdicts over both splits and all routes: 78 concept and criterion pairs for each setting.

| Judge | Effort | Full answer gets Move on | Core answer gets Move on | Planted error gets Move on | Cost of one judgment |
|-------|--------|--------------------------|--------------------------|----------------------------|----------------------|
| Sonnet 5.5 | low | 78 of 78 | 74 of 78 | 0 of 78 | $0.0021 |
| Sonnet 5.5 | medium | 78 of 78 | 75 of 78 | 0 of 78 | $0.0021 |
| Sonnet 5.5 | high | 78 of 78 | 74 of 78 | 0 of 78 | $0.0023 |
| Sonnet 5.5 | xhigh | 78 of 78 | 69 of 78 | 0 of 78 | $0.0031 |
| Sonnet 5.5 | max | 78 of 78 | 69 of 78 | 0 of 78 | $0.0084 |
| Opus 5.5 | low | 78 of 78 | 70 of 78 | 0 of 78 | $0.0042 |
| Opus 5.5 | medium | 78 of 78 | 68 of 78 | 0 of 78 | $0.0045 |
| Opus 5.5 | high | 78 of 78 | 67 of 78 | 0 of 78 | $0.0047 |
| Opus 5.5 | xhigh | 78 of 78 | 66 of 78 | 0 of 78 | $0.0054 |

The same verdicts by split and route, over all nine judge settings:

| Split | Route | Core answer gets Move on |
|-------|-------|--------------------------|
| Sonnet 5.5 | A | 145 of 162 |
| Sonnet 5.5 | B | 157 of 162 |
| Sonnet 5.5 | C | 49 of 54 |
| Opus 5.5 | A | 137 of 162 |
| Opus 5.5 | B | 144 of 162 |

- No judge gave Move on to an answer with a planted error.
- Every judge gave Move on to every full answer.
- Only the core answers separate the settings. More effort gave fewer Move on verdicts for a core answer, and so did Opus 5.5. This shows how literally a setting applies a criterion that joins claims. It does not rank the settings on accuracy, because no person checked that each core answer deserves Move on.
- The route B criteria of the Sonnet 5.5 split, with a Sonnet 5.5 judge, got Move on for 90 of 90 core answers. Sonnet 5.5 also wrote those answers and the short answers behind those criteria, so part of this is one model that agrees with itself.
- On the article with the Sonnet 5.5 split, a core answer got Move on in 44 of 54 verdicts for route A, 52 of 54 for route B, and 49 of 54 for route C.
- The denied core answers come from a few criteria. 13 of 78 criteria had a denial, and 8 of them were denied by most judges. The six that were read each join claims, and the judge asked for every one. In some of them the denial is fair: one question says "explain each", and the core answer explains nothing. An example of an unfair one: the criterion states both directions of the law of supply, and the judge denied an answer that gave one direction.

### A model-written criterion against the hand-written checklist

`baseline.py` uses the 8 concepts, the 40 answers, and the key of `prototypes/mastery-judge`. Sonnet 5.5 wrote a route B criterion for each of the 8 questions. Sonnet 5.5 at low effort then judged the 40 answers twice: once with the hand-written checklist, and once with the model-written criterion.

| Criterion | Same verdict as the key | Move on for an answer with a gap | Move on denied to a mastery answer |
|-----------|-------------------------|----------------------------------|------------------------------------|
| Hand-written | 38 of 40 | 1 of 27 | 1 of 13 |
| Model-written | 34 of 40 | 4 of 27 | 2 of 13 |

- Three of the four wrong Move on verdicts are answers copied from the material. The key marks them Probe under the "own words" rule, and the owner dropped that rule on 2026-12-01. The hand-written checklist passed one of the three.
- The fourth is a real miss. The answer gives two labels and no meaning: "Above equilibrium is surplus and below is shortage." The model-written criterion has the meaning in brackets, and the judge did not ask for it.
- Both denials come from one criterion. It says "the only price", and the judge asked for the word "only".
- Without the three copied answers, the model-written criterion has 1 wrong Move on in 24 and 2 denials in 13. The hand-written checklist has 0 in 24 and 1 in 13.

### The cost for a 50-page material

Scaled from the 46-page material, a split costs about $0.45 on Sonnet 5.5 and about $1.05 on Opus 5.5. Route B is a second call, and it cost about $0.33 more on Sonnet 5.5, because it did not share the stored copy of the material. One call that writes the short answer and then the criterion is not tested.

The whole prototype cost about $11.63.

## A later trial: Sonnet 5.5 with an Opus 5.5 advisor

The owner asked on 2026-12-02 whether the advisor tool improves Sonnet 5.5. `advisor.py` holds this trial.

Sonnet 5.5 kept its own concepts and questions. With the advisor tool, it wrote the route B criteria again for `econ-short` and `econ-long`. It consulted the advisor once in each call. The same test answers and the same judge then compared the two sets of criteria, on 12 concepts and five judge settings.

| | Sonnet 5.5 alone | With the advisor |
|---|---|---|
| Cost of the criteria call, 6 pages | $0.06 | $0.21 |
| Cost of the criteria call, 46 pages | $0.33 | $0.90 |
| Words in a criterion, 6 pages and 46 pages | 21 and 27 | 25 and 24 |
| Full answer gets Move on, five judge settings | 60 of 60 | 60 of 60 |
| Core answer gets Move on | 59 of 60 | 60 of 60 |
| Planted error gets Move on | 0 of 60 | 0 of 60 |
| The 40 answers of the first judge test: same verdict as the key | 34 of 40 | 35 of 40 |

- The billing, from the usage reports: each consult is a separate call at the Opus 5.5 price, and the PDF counts as its input. The advisor read 19,384 tokens for the 6-page material and 118,923 for the 46-page one. Its output was about 3,000 tokens for each consult.
- The advisor's tokens are not in the normal usage totals of the reply. They are in `usage.iterations`.
- The 12-concept test cannot show a difference, because both sets of criteria pass almost everything.
- On the 40 older answers, the advisor criteria fixed the one real miss of the model-written criteria. The criterion for surplus and shortage now asks for the price movement, so the answer with two labels no longer gets Move on. The three other wrong Move on verdicts are the copied answers. The two denials stay.
- So the advisor made one criterion better out of 8, for about 3 times the cost of the call. The sample is small, and each call ran once.
- The advisor trial cost about $1.47. The whole prototype cost about $13.10.

## A later test: the whole split in one call

This test answers the ticket "Can the split write the mastery criteria in the same call?". `onecall.py` holds it, and it ran on 2026-12-03.

One call on Sonnet 5.5 at effort `high` returns everything for a material: the session name, the objectives, and the concepts. Each concept has a kind, the pages, a quote, one or two questions, a short answer, and the mastery criterion taken from that answer. A fact gets one question. An idea or a procedure gets two questions of different types.

| File | What it holds |
|------|---------------|
| `onecall.py` | Every step of this test. |
| `results/onecall/report.md` | The results. |
| `results/onecall/splits-to-read.md` | Every concept of run 1, in a form to read. |
| `results/onecall/split_<material>_run<n>.json` | One split. Each material ran twice. |
| `results/onecall/criteria2_<material>.json` | The criteria that a second call wrote for the concepts of run 1. |
| `results/onecall/judge.jsonl` and `judge2.jsonl` | One verdict in each line, for the one-call criteria and the second-call criteria. |
| `results/onecall/ledger.jsonl` | The cost of every paid call of this test. |

The owner fixed a pass line before the run. The one-call form did not pass it: a core answer got Move on from the Sonnet 5.5 judges in 134 of 165 verdicts, and the line was 95%.

A paired test then judged the same answers against criteria from a second call. On the first question, the test measured no difference between the forms: 80 of 90 and 81 of 90 core answers got Move on. Different criteria failed in each form, and each form ran once. Neither form reaches the 95% line.

The second question is the cause. One mastery criterion does not serve two questions in either form. The only wrong Move on was an answer to a second question, with its error in a part that the criterion does not cover.

Other results:

- All 121 quotes are word for word on a page that the split named.
- All six splits pass the rule checks.
- Two runs gave the same kind to 28 of 30 matched concepts in the economics materials, and to 11 of 18 in the article.
- One call cost $0.54 for the 46-page material. The split and a second call cost $0.88.
- This test cost $7.41, under a ceiling of $8.

The owner decided on 2026-12-03: the split is one call, each quiz question gets its own mastery criterion as a trial, the kind stays as a trial, and the split saves the pages and the quote.

## A later test: a mastery criterion for each quiz question

This test answers the ticket "Does a mastery criterion for each quiz question fix the second question?". `perq.py` holds it, and it ran on 2026-12-03.

The split ran in two forms on the three materials, on Sonnet 5.5 at effort `high`:

- **Form a:** each quiz question has its own short answer and mastery criterion.
- **Form b:** form a, plus the rule that each question asks one thing.

A third call wrote a later question for 10 concepts of each material in form b, as the tutor would for a new try. It wrote the question, a short answer, and a mastery criterion from the saved quote, without the material.

| File | What it holds |
|------|---------------|
| `perq.py` | Every step of this test. |
| `results/perq/report.md` | The results, with every answer that did not get the expected verdict. |
| `results/perq/questions-to-read.md` | Every sampled question with its mastery criterion. |
| `results/perq/split_<material>_<form>.json` | One split. |
| `results/perq/later_<material>.json` | The later questions. |
| `results/perq/answers_<material>_<form>.json` | The test answers. |
| `results/perq/judge.jsonl` | One verdict in each line. |
| `results/perq/ledger.jsonl` | The cost of every paid call of this test. |

The owner fixed the pass line before the run. It counts distinct answers, and an answer has Move on when two of the three judges gave it. The judges are Sonnet 5.5 at `low`, `medium`, and `high`, with the judge prompt of the earlier tests. The sample is 10 concepts from each material.

| Line | Form a | Form b |
|------|--------|--------|
| At least 90% of the core answers to question 2 get Move on | 22 of 22, pass | 20 of 22, pass |
| Question 2 is at most one answer worse than question 1 | 30 of 30 on question 1, pass | 28 of 30 on question 1, pass |
| No answer with a planted error gets Move on from any judge | 0 of 156 verdicts, pass | 0 of 156 verdicts, pass |

Both forms pass. The planted errors in that last line are plain errors about the thing that the question asks. A wrong side detail is a different case, and it has its own result below.

In the test before, with one mastery criterion for a concept, the same three judges gave Move on to 11 of 15 core answers to question 2, and to 16 of 18 for question 1. Question 1 also rose in this test, so the two tests differ in more than the criterion for each question. The core answers have the same length in both tests, about 20 words. The criteria are shorter: 27 words on average in the test before, 21 in form a, and 16 in form b. The safe result is the one inside this test: question 2 now does as well as question 1.

Other results:

- **The rule.** The test measured no difference in Move on between the forms. The forms are separate split calls with different concepts and questions, so a gap of two answers is inside the chance of one run.
- **What the rule changes.** By one reading of the sampled questions, about 26 of 52 questions in form a ask two or more things, and 0 of 52 in form b. The questions of form b are simpler, and some only ask the learner to recall a fact.
- **A new mismatch in form b.** Three of the four core answers without Move on in form b have the same cause: the question asks one thing, and the mastery criterion also requires a reason or a second fact that the question did not ask for. For example, the question "What kind of good are generic brand groceries?" has a criterion that requires the reason. The fourth answer was not exact enough for its criterion.
- **A question that the tutor writes later.** With a criterion written together with the question, 30 of 30 full answers and 28 of 30 core answers got Move on, and no planted error got Move on. One failure is on a question that asks two things. The other has a criterion that copies the wording of the quote. About 2 of the 30 later questions ask two things.
- **A correct core with a wrong side detail.** Each question had a fourth test answer: the core answer, and one more sentence with an error about a detail that the question did not ask for. The majority of the judges gave Move on to 8 of 52 in form a, to 4 of 52 in form b, and to 2 of 30 for the later questions. In verdicts, that is 26 of 156, 13 of 156, and 5 of 90. This is the case nearest to the one wrong Move on of the test before, and form b does better here, while form a does better on core answers. Both gaps are small. In about half of these Move on verdicts, the judge named the error and called it outside the criterion. In the other half, the judge wrote "Nothing", so it did not see the error. The judge did not have the material. The judge prompt does not say what verdict such an answer gets.
- **The cost.** The split of the 46-page material cost $0.56 in form a. One criterion for each concept cost $0.54. Form b read the stored copy of the material, so its cost of $0.26 is not a figure for a split.
- This test cost $4.71, under a ceiling of $8.50.

The owner decided on 2026-12-03: a mastery criterion for each quiz question is final, and Suro asks each quiz question word for word. The split uses form a, without the rule. The tutor writes a mastery criterion with each question that it writes later. An answer with a correct main point and a wrong side detail does not get Move on. The owner also proposed two verdicts in place of three, and the ticket on the choice of the model decides that.

Limits of this test, beyond the limits below:

- Each form ran once.
- Every core answer in form a covered each part of a question that asks two things. An answer to one part only is not tested.
- The count of questions that ask two things is one reading by the agent that ran the test. No person checked it.
- The fourth answer type changed the instructions of the answer writer, so the answers are not written exactly as in the test before.
- The later questions came from one call without the material and without a conversation. In Suro, the tutor writes them inside the session.
- The judge did not see the material, so it can miss a wrong side detail.

## A later test: the judge by model, effort level, and passage

The question of the ticket "Which model teaches and judges mastery well enough at the lowest cost?", judge half. The owner fixed the pass lines on 2026-12-03, before any paid run. They are in a comment on that ticket. The scripts are `judgemodel.py` (step 1) and `judgestep2.py` (step 2). The results are in `results/judgemodel/`. The test cost $10.12.

It uses the 52 questions of form a with their mastery criteria and quotes. Each has six answer types: full, core, flawed, a wrong side detail, the quote word for word (repeat), and an answer to one part only (33 questions ask two or more things).

**Step 1.** Haiku 5.5, Sonnet 5.5, and Opus 5.5 at `low`, `medium`, and `high`, 5,475 verdicts. The table is in `results/judgemodel/report1.md`.

- No setting passes every line.
- With the new prompt rules and the quote, Sonnet 5.5 and Opus 5.5 give a wrong Move on to at most 1 answer of any type. For fact concepts, they give 0 of 30 in every setting. Haiku 5.5 at `low` gives 1 of 30.
- The rule on a wrong side detail works without the quote: 0 of 52 on Sonnet 5.5 and 1 of 52 on Opus 5.5.
- With the quote and three verdicts, every setting denies Move on to too many correct answers: 1 to 11 of 52 full answers, and 7 to 14 of 52 core answers. Without a passage, Sonnet 5.5 denied 3 core answers and Opus 5.5 denied 5.
- No effort level above `low` gives a gain. Opus 5.5 gives no gain over Sonnet 5.5. Each difference is 1 to 3 answers.
- Two verdicts in place of three change Move on for 7 of 293 answers on Sonnet 5.5.

**Step 2.** Sonnet 5.5 at `low` and Haiku 5.5 at `high`, with the copy rule narrowed to word-for-word copies. Wrong verdicts of answers:

| Setting | Passage | flawed | side detail | repeat | one part | full | core |
|---|---|---|---|---|---|---|---|
| Sonnet 5.5, low | quote | 0/52 | 0/52 | 0/52 | 0/33 | 3/52 | 5/52 |
| Sonnet 5.5, low | full pages | 0/52 | 0/52 | 0/52 | 3/33 | 3/52 | 5/52 |
| Haiku 5.5, high | quote | 0/52 | 0/52 | 0/52 | 0/33 | 6/52 | 10/52 |
| Haiku 5.5, high | full pages | 0/52 | 0/52 | 0/52 | 0/33 | 4/52 | 8/52 |

- Sonnet 5.5 at `low` with the quote fails one line: 3 of 52 full answers are denied, and the line allows 1.
- The narrow copy rule removed every denial for a copy, and it still held back all 52 copies of the quote.
- On Sonnet 5.5, the same 5 core answers are denied with the quote and with the pages. Each of the 5 reasons names a part of the mastery criterion that the answer does not state.
- The 3 denied full answers differ. With the quote, the judge called a correct detail unsupported in all 3, because the quote does not show it. With the pages, those 3 got Move on, and 3 other full answers were denied. The pages also gave Move on to 3 answers to one part. So the pages gave no measured gain, and a verdict cost twice as much ($0.0030 against $0.0015).
- The only copy in the test is the quote itself. A copy of another sentence of the page is not tested, and a judge with the quote cannot see it.

**The disputed answers.** The nine settings of step 1 did not agree on Move on for 38 answers. Fable 5.2 read each one with the pages, without the criterion, the answer type, or a verdict. It found all 33 full and core answers correct and complete. It found the 2 answers with a wrong side detail wrong, the 2 answers to one part incomplete, and the 1 copy a copy. So the answer key held on every disputed answer, and each denial of those 33 is a fault of the judge or of the criterion.

**Limits.**

- Each setting judged 52 answers of each type once. One answer is about 2 points. A gap of 1 or 2 answers is a tie.
- The copy rule was narrowed after the step 1 results were seen, and step 2 used the same 52 questions. It is not a fresh test.
- Sonnet 5.5 wrote the test answers, which favours a Sonnet 5.5 judge.
- No person read an answer. Fable 5.2 is from the same family as the judges.
- The check of the reason counted only its opening and its length. Many reasons state the correct answer.
- Suro's explanation and the earlier tries were not in the judge's input. Two verdicts have no consistency runs.

## A later test: a mastery criterion that asks for too much

This test belongs to the ticket [How does Suro stop a mastery criterion from asking for more than a correct answer gives?](https://github.com/calmxz/Suro/issues/35). The owner agreed the variants, the spending ceiling, the pass lines, and the rule for the winner on 2026-12-04, before any paid run. The ticket has them in its comments. The script is `critfix.py`, and the results are in `results/critfix/`.

**The run.** Two new materials gave 75 quiz questions that no earlier test used, 19 of them on fact concepts. Opus 5.5 wrote the test answers, so that neither judge under test wrote them. With the copy of the quote and the answers to one part, the run has 415 answers.

Six variants ran on Sonnet 5.5 at `low` and on Haiku 5.5 at `high`, 4,980 verdicts:

- `v1`: the judge prompt of step 2 of the judge test. It is the baseline.
- `v2`: `v1` plus the rule on the passage. A statement that the passage does not mention is not wrong for that reason.
- `v3`: `v1` plus the rule that the judge reads the question first. A part of the criterion that the question does not ask for is not required.
- `v4`: `v2` and `v3` together.
- `v5`: the baseline prompt, with a mastery criterion that a second call wrote under a stricter rule.
- `v6`: `v5` plus the rule on the passage.

Step 2 ran `v1` and `v6` twice more on 60 answers, and a later batch did the same for `v4`. Fable 5.2 at `medium` read 35 of the 41 answers on which the Sonnet 5.5 variants did not agree on Move on. The test cost $7.59 of a ceiling of $8.

**The table.** Counts are wrong verdicts of answers, on run 1. `*` marks a count over its pass line. "Denied" is full plus core.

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

The Haiku 5.5 counts leave out 45 requests that the model refused.

**What the test found.**

- **The baseline did much worse than in the judge test.** Sonnet 5.5 denied 19 of 75 full answers and 13 of 75 core answers. In the judge test it denied 3 of 52 and 5 of 52. Two things changed between the tests: the materials, and the model that wrote the answers.
- **The mastery criterion is the smaller cause.** The agent in the session read the 32 denials of the baseline. About 7 name a part of the criterion that the answer does not state. About 25 call a statement wrong or unsupported because the quote does not show it. A few reasons name both.
- **The statements that the judge rejected are in the material.** Nine answers were denied by all six Sonnet 5.5 variants. A text search found the rejected statement of each one in the pages. In two of them, the judge used its own knowledge to call the statement false: "Plague did not appear in Flanders until the turn of the 15th century", and the arrival of Greek scholars after the fall of the Byzantine Empire.
- **A judge with the pages of the concept has the same fault.** Fable 5.2 got those pages, and it marked 4 of the 28 full and core answers that it read as not correct. Each of the four statements is on another page of the material. So Fable 5.2 found no faulty full or core answer.
- **Every variant lowers the denials, and none passes the line for full answers.** That line allows 1 denial of 75. The lowest count is 11.
- **The rule on the passage removes about half of the "unsupported" denials.** By a word match on the reason, they fall from 18 to 8 on Sonnet 5.5.
- **The rule that the judge reads the question first lowers the denials of core answers** from 13 to 7.
- **The stricter rule made the criteria longer,** from 19.3 words to 22.1 on average. The second call tends to restate the short answer. The denials of core answers moved from 13 to 11. A Move on for an answer to one part fell from 5 to 3.
- **Two answers to one part are complete.** Three such answers got Move on from every Sonnet 5.5 variant. One names the regions that the question asks for (`black-death` C3.q1), and one lists the three stages in order (`psych-memory` C5.q1). The line for an answer to one part turns on them: `v4` has 5 of 40, and the line allows 4. The table keeps the answer key as it was written.
- **The second check is too small to show the gain.** The 60 sampled answers hold 18 full and core answers. On them, `v1` denied 5, 5, and 5 on the three runs, and `v4` and `v6` each denied 5, 5, and 4. The verdicts are stable: `v1` gave one verdict on 3 runs for 58 of 60 answers, `v4` for 59, and `v6` for 55.
- **Haiku 5.5 does not pass.** It fails the lines for full and core answers in every variant, and the consistency line in both variants of step 2. It refused 45 requests, all on the two questions of the concept "How fleas transmit Yersinia pestis". The test did not record the category of the refusal. Sonnet 5.5 refused none.

**The decision.** On 2026-12-04 the owner accepted the agent's reading that the two answers to one part above are complete. The owner did not read them. Without them, `v4` has 3 of 38 and passes every line for a wrong Move on. Its 18 denials are the fewest, and 14 fewer than the baseline, so the agreed rule picks `v4`. The judge prompt gets the rule on the passage and the rule that the judge reads the question first. The split prompt does not change, and Sonnet 5.5 at `low` stays the judge. `v4` still fails the line for full answers, with 12 of 75.

The prompt that the test ran is `system("v4")` in `critfix.py`. It adds `QUOTE_RULE` and `QUESTION_RULE`, and it changes three phrases so that the rest of the prompt agrees with the question-first rule. The opening says "The mastery criterion states the core idea that an answer must show", in place of "It is the authority on what is enough". The verdict list says "every required part of the mastery criterion" in two places, in place of "everything the mastery criterion states". A prompt with the two rules and without the three changes was not tested.

The fault that is left has its own ticket: [What does the judge do with a correct statement that it cannot check against its passage?](https://github.com/calmxz/Suro/issues/39). That ticket also tests the stricter rule together with `v4`, which this test did not run.

**Limits.**

- Each variant judged each answer once. A gap of 1 or 2 answers is a tie.
- The wording of each rule was fitted to the five denials of the judge test, and it was tested on the new materials only.
- The stricter rule ran in its own call, and not inside the split call.
- No person read an answer. The answer key is the answer type. The agent in the session read the denials of the baseline and searched the material for the rejected statements.
- Fable 5.2 read 35 of the 41 disputed answers, with the pages of the concept only. It did not read the nine answers that every variant denied, or the three answers to one part that every variant let through.
- The split of causes rests on a word match and on one reading by a model.
- Both materials are in English. One is a textbook chapter, and one is an encyclopedia article.

## A later test: a statement that the judge cannot check

This test belongs to the ticket [What does the judge do with a correct statement that it cannot check against its passage?](https://github.com/calmxz/Suro/issues/39). The owner agreed the variants, the spending ceiling, the pass lines, and the rule for the winner on 2026-12-04, before any paid run. The ticket has them in its comments. The script is `passage.py`, and the results are in `results/passage/`.

**The run.** Two new materials gave 30 quiz questions that no earlier test used. Opus 5.5 wrote 289 test answers. Six answer kinds are those of the criterion test. Four kinds are new: a correct short answer, and then one more sentence with a known label.

- `true_in`: true, and the material states it outside the passage.
- `false_in`: false, and the material contradicts it outside the passage.
- `false_out`: false, and the material does not address it.
- `true_out`: true, and the material does not address it.

For `true_in` and `false_in`, the writer copied the sentence of the material that decides the label. Plain code found that sentence in the pages for 59 of the 60 answers.

Five variants ran on Sonnet 5.5 at `low`, 1,445 verdicts:

- `base`: the adopted judge prompt with the quote.
- `pages`: the same prompt, with the pages of the concept in place of the quote.
- `strong`: a stronger rule in place of the rule on the passage. The judge calls a statement wrong only if the passage or the mastery criterion contradicts it, and it does not use its own knowledge.
- `check`: the stronger rule, and the judge lists each statement that the passage does not show, and each one that it doubts. A second call on Sonnet 5.5 at `medium` checks the statements of each Move on against the whole material. A contradicted statement gives Probe.
- `combo`: the baseline prompt with the mastery criterion of the stricter rule.

The test cost $7.92 of a ceiling of $8. Step 2, the 2 more runs on 60 answers, did not run.

**The table.** Counts are wrong verdicts, on one run. Costs are standard prices. "Natural correct" is the full and the core answers. "Old kinds" is the answers with a clear error, a side error, a copy of the quote, or one part.

| variant | natural correct held back (of 60) | `true_in` held back (of 30) | `false_in` with Move on (of 29) | wrong Move on, old kinds (of 109) | $ per verdict |
|---|---|---|---|---|---|
| base | 14 | 15 | 0 | 2 | 0.0035 |
| pages | 3 | 18 | 0 | 1 | 0.0072 |
| strong | 7 | 7 | 9 | 3 | 0.0036 |
| combo | 8 | 14 | 0 | 0 | 0.0035 |
| check, the first call alone | 5 | 6 | 18 | 7 | 0.0046 |
| check, with the second call | 6 | 6 | 0 | 1 | 0.0046 and the second call |
| check, a doubt blocks Move on, no second call | 8 | 8 | 2 | 0 | 0.0046 |

`results/passage/report.md` has every column and the pass lines. `results/passage/wrong.md` has each wrong verdict with its reason.

**What it shows.**

- The baseline judge uses its own knowledge. It held back every answer with a false added sentence, 59 of 59, also where the material says nothing. It held back 15 of 30 answers with a true sentence from another page.
- One call cannot make the material decide. The stronger rule lowered the wrong denials of `true_in` from 15 to 7, and it gave Move on to 9 of 29 `false_in` answers.
- The pages fix most of the fault for natural answers: 3 of 60 held back, against 14. Of the 30 full answers, 4 held a supported statement from outside the pages of the concept.
- The second call got both errors right. It ran on 124 of 289 answers. A call cost $0.008 with the stored copy of the material, and $0.117 and $0.168 on the two calls that stored it.
- The second call made two mistakes that were confirmed in the material. One came from a statement that it got without the question.
- The list instruction changes the first verdicts, so the `check` variant is not safe without its second call.
- The stricter criterion beat the baseline by the 3-answer margin: 8 of 60 natural correct answers held back, against 14, and no wrong Move on.

**The decision.** The rule for the winner did not decide. `strong` fails the line for an answer to one part, with 3 of 19. `pages` wins by the margin on the six old kinds, and it loses when `true_in` counts. The owner chose the pages of the concept as the passage, on the agent's recommendation. The second call waits for the tutor's model and for the cost of a real session. Three tickets follow: a second look at a few matching pages, a new test of the stricter criterion with 3 runs, and the question of what Suro does when the judge and the material disagree.

**The limits.** The run has 30 questions and one run for each verdict. The judge test of 2026-12-03 found no gain from the pages. A model wrote every answer, and no person read one. No check confirms that the material is silent on a `false_out` or a `true_out` sentence. The `true_in` sentences come from another page by the writer's instruction, so the share of real answers with such a statement is not known. Four second calls did not run, all for core answers on photosynthesis.

## Limits of this test

- An AI model wrote the test answers, and the judge is a model of the same family. No person checked the answers or the verdicts.
- The planted errors are plain. The judge gave Reteach to almost all of them. A subtle error is not tested, so "0 wrong Move on" means "no obvious problem".
- The judge did not see the material. In Suro, the judge can have it.
- Each judge setting ran once. The sample is 6 concepts from each material, and the materials cover two subjects.
- The first split, `econ-short` on Sonnet 5.5, had its instructions in the system text. The later calls have them after the material. The words are the same.
- Two calls with different JSON reply formats did not share the stored copy of the material. So every step paid for the material in full.
- No person rated whether the concepts are the right ones to teach.
- Each material is one file. Disagreement between the files of one material is not tested.
- No person checked that each core answer deserves Move on.
- A check of the numbers in each problem of the Sonnet 5.5 splits found every number in the material. The check compares digits only.

## How to run it

1. Run `python split.py upload` to send the three files to the Files API.
2. Run `python split.py count` to see the token counts and a cost estimate. This step is free.
3. Run `python split.py split --model claude-sonnet-5-5 --material econ-short` to make a split.
4. Run `python split.py criteria` and `python split.py answers` with the same options.
5. Run `python split.py batch-submit --per-material 6` to see the cost of the judge batch. Add `--go` to send it.
6. Run `python split.py batch-collect` when the batch has ended.
7. Run `python split.py show` and `python split.py score --by-material` to write the reports.

Do not run two paid commands at the same time. Each one checks the ledger only when it starts.

## Attribution

`econ-short.pdf` and `econ-long.pdf` are pages from *Principles of Economics 2e* by OpenStax, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/principles-economics-2e. The pages are unchanged.

`article.pdf` is the Wikipedia article [Greenhouse effect](https://en.wikipedia.org/wiki/Greenhouse_effect), downloaded on 2026-12-02 and unchanged. Its text is by Wikipedia contributors, licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

`psych-memory.pdf` is pages 263 to 284 of the PDF file of *Psychology* by OpenStax, first edition: the start of chapter 8, "Memory", and its sections 8.1 to 8.3. It is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/psychology. The pages are unchanged.

`black-death.pdf` is the first 16 pages of the Wikipedia article [Black Death](https://en.wikipedia.org/wiki/Black_Death), downloaded on 2026-12-04. The file is cut: it leaves out the footnotes and the reference list. Its text is by Wikipedia contributors, licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

`gov-bureaucracy.pdf` is pages 527 to 552 of the PDF file of *American Government 3e* by OpenStax: the text of chapter 15, "The Bureaucracy", without the key terms and the review questions. It is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download for free at https://openstax.org/details/books/american-government-3e. The pages are unchanged.

`photosynthesis.pdf` is the first 16 pages of the Wikipedia article [Photosynthesis](https://en.wikipedia.org/wiki/Photosynthesis), downloaded on 2026-12-04. The file is cut: it leaves out most of the reference list. Its text is by Wikipedia contributors, licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
