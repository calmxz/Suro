# How published systems get reliable verdicts from an AI grader

Research date: 2026-12-02. Every download check in this file ran on that date.

This file answers [issue 27](https://github.com/calmxz/Suro/issues/27). The question has two parts. How do published systems get reliable results when a language model grades a written answer? How do they write the criterion that the grader reads?

It covers these parts of the question:

- Papers from 2023 to 2026 where a language model grades free-text answers against a criterion, with a comparison to human graders.
- Six methods and their measured effect. The methods are yes-or-no checks, a label for each rubric item, and worked examples. They are also a reason before the result, a rule for doubtful cases, and a second grader.
- How the criterion was written, how long it was, and who wrote it.
- What each study found on a grader that is too strict or too lenient, and on a fluent answer with one error.
- Datasets where each answer has a human label against a short, stated criterion.

The file reports findings and options. It does not choose the judge prompt. The owner makes that decision.

It does not repeat the earlier research. The tutoring file and the course-structure file do not cover grading methods. The dataset search is in `docs/research/judge-benchmark.md` on the branch `research/judge-benchmark`, and section 5 of this file extends it.

## Short answer

- **No method works everywhere.** Each of the six methods helped in some studies and did nothing, or harm, in others. The effect depends on the question, the model, and the criterion.
- **Worked examples have the most consistent gain.** Graded example answers improved agreement in six studies. The gain was small on a strong model (2.7 points of accuracy on RiceChem) and large on older models. Two studies used fixed examples that were not answers to the graded question, and they still gained. Two studies found that examples can also mislead the grader.
- **In the one direct test, a reference answer made the grader stricter.** GPT-4 with a reference answer accepted fewer correct answers than GPT-4 without one. Two more studies found graders that were reluctant to give full marks. This matches the result in issue 23. One study with a reference answer found a lenient grader, so the pattern is not general.
- **Leniency is as common as strictness.** Four studies with student answers found graders that accept too much. In the one direct comparison, GPT-4 without a reference answer accepted more. A short mastery criterion can move Suro's judge to the lenient side.
- **Agreement differs widely from one criterion to the next.** On RiceChem, Cohen's kappa per rubric item ran from -0.385 to 0.932 with the same grader. The paper names two causes of low values: partial-credit wording, and items that almost every answer meets. The best items each state one fact, but some one-fact items were also low.
- **Splitting a criterion helps for complex answers only.** A fine-grained rubric improved grading on long, multi-part questions. It made grading worse on simple questions in the same paper.
- **A reason before the result has mixed evidence.** A written explanation helped more than the order of explanation and result.
- **No study tested a tie-break rule.** An example of such a rule is "if unsure, choose the lower result". The tested alternative is to withhold the result when repeated runs disagree.
- **A second grader from another model family raised agreement a little.** Repeated runs of the same model agreed with each other. They were still far from the human grader.
- **A model can write a usable criterion from a reference answer.** One small study found it comparable to an instructor's rubric. No study validated a criterion that a model wrote from a course text, answer by answer.
- **Answers in the middle are the hard ones.** Graders did well on fully correct and fully wrong answers, and worst on partly correct answers.
- **One public dataset fits the later test: RiceChem.** It has adult answers, a human label for each short rubric item, and a download that works. Its licence is still not found.

## How to read this file

**Words.** The papers say "student", "rubric", "score", "grade", and "grader". This file keeps those words for the papers' things. "Learner", "mastery criterion", "verdict", "Move on", "Probe", and "Reteach" have their Suro glossary meaning. "Judge" without a qualifier is Suro's mastery judge. "LLM judge" is a model that rates the output of another model. Some papers say "concept" for an idea that a rubric names. This file marks those uses as "rubric concept" or "concept-based rubric".

**Two kinds of evidence.** Each finding has one label.

- **[education]**: a model graded answers that students wrote, and the paper compares it with human graders.
- **[adjacent]**: a model rated machine-written text, such as a summary or a chatbot answer. The task is close, but the answers are not from students.

**Numbers.** Every number has a link to the page that was opened and the table or section that holds it. Do not compare numbers across papers. The metrics, the label sets, and the data differ. Where a paper gives no within-study comparison of a method on and off, this file says "not found".

**Metrics.** Cohen's kappa and quadratic weighted kappa (QWK) correct agreement for chance. A value of 1 is full agreement and 0 is chance. Accuracy and F1 do not correct for chance.

## 1. The studies

### 1.1 Studies with student answers

| Study | Students and answers | Grader | Criterion | Result against human graders |
|-------|----------------------|--------|-----------|------------------------------|
| [Sonkar and others, 2024](https://arxiv.org/html/2404.14316) | College chemistry, 1,264 answers, 27 rubric items | GPT-4 and others, zero-shot | One rubric item at a time, TRUE or FALSE | GPT-4: accuracy 70.9%, F1 0.689 (Table 4) |
| [Rao and Callison-Burch, 2026 (Autorubric)](https://arxiv.org/html/2603.00077) | The same RiceChem data, 819 held-out decisions | Gemini-3-Flash | One rubric item at a time | Accuracy 78.0% zero-shot, 80.7% with 5 examples (section 4.1, Table 2) |
| [Kortemeyer, 2023](https://arxiv.org/html/2309.09338) | SciEntsBank and Beetle, one-sentence answers | GPT-4 | Reference answer, or none | F1 from 0.611 to 0.744 on the 2-way labels (Table 1) |
| [Henkel and others, 2023](https://arxiv.org/pdf/2310.18373) | Reading-comprehension answers from Ghana | GPT-3.5 and GPT-4 | The passage, the question, and a minimal rubric | GPT-4 with examples: QWK 0.92 on 3 classes, linear weighted kappa 0.89 on 2 classes (text after Table 3, and conclusion) |
| [Cohn and others, 2024](https://arxiv.org/html/2403.14565) | Middle school Earth science, three questions | GPT-4 | Rubric with sub-scores | QWK per sub-score from 0.30 to 1.00, by method (Tables 1 to 3) |
| [Lee and others, 2023](https://arxiv.org/pdf/2312.03748) | Science assessment tasks, 3 proficiency levels | GPT-3.5 and GPT-4 | Question text and scoring rubric, in some conditions | Accuracy 0.60 to 0.70, by method (abstract and section on results) |
| [Xie and others, 2024](https://arxiv.org/html/2405.19694) | Undergraduate operating systems, 6 questions | Several model agents. The model name was not read. | Teaching assistant's rubric, or a rubric that the model refined | Mean absolute error per question (Tables 1 and 3) |
| [Golchin and others, 2024](https://arxiv.org/html/2406.11102) | Three astronomy MOOCs, 10 students per course, 12 assignments | GPT-3.5 and GPT-4 | Instructor's correct answer, with or without a rubric | Closer to the instructor than peer graders were (section 5.1) |
| [Wu and others, 2024](https://arxiv.org/html/2407.18328) | 12 science assessment items | Mixtral | Holistic rubric, with or without an analytic rubric | Accuracy 33.5% without an analytic rubric, 50.2% with the human one (section 4.3.2) |
| [Zhao and others, 2025](https://arxiv.org/html/2502.13337) | Mohler, SAF, SciEntsBank, and a set of proof questions | GPT-4, GPT-4o, o1-preview | Reference answer, graded examples, or 7 rubric items | Pearson's r from 0.47 to 0.88, by method (Tables 1 to 4) |
| [Wei and others, 2025](https://arxiv.org/html/2504.03877) | Undergraduate statistics (I-STUDIO, CLASSIFIES), and others | GPT-4o-mini, GPT-4o, DeepSeek | A concept-based rubric per question | GPT-4o: accuracy 78.10% on I-STUDIO, 74.23% on CLASSIFIES (Table 7) |
| [Jade and Yartsev, 2025](https://arxiv.org/html/2505.04645) | Postgraduate medicine, 215 students, 557 answers | ChatGPT-4o, 5 runs | The marking rubric that the human graders used | Kappa -0.0786; the model marked 1.34 points lower on a 10-point scale (abstract, Table 2) |
| [Hassanein and others, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12896245/) | 262 undergraduate dental students, 2,358 answers | ChatGPT-4 and DeepSeek-3, zero-shot | A 12-point analytic rubric | Intraclass correlation 0.64 and 0.87 (abstract) |
| [Deng and others, 2025](https://arxiv.org/html/2601.08843) | SciEntsBank | Qwen 2.5 72B | Reference answer and label rubric | Accuracy 76% and kappa 0.51 on 2 labels; 57% and 0.34 on 5 labels (section 4.2) |
| [Gurin Schleifer and others, 2026](https://arxiv.org/html/2605.07647) | 669 students in grades 10 to 12, biology, in Hebrew | Three generative models with examples, and a fine-tuned model | 10 yes-or-no categories | Worse on answers in the middle of the range (abstract, Table 1) |

This file calls Jade and Yartsev (2025) "the ventilation study" and Hassanein and others (2026) "the dental study".

### 1.2 Studies of LLM judges

These studies rate machine-written text. They are labelled [adjacent] wherever this file uses them.

- [Chiang and Lee, 2023](https://arxiv.org/html/2310.05657): explanation and rating order, on summaries.
- [Lee and others, 2024 (CheckEval)](https://arxiv.org/html/2403.18771) and [Cook and others, 2024 (TICK)](https://arxiv.org/html/2410.03608): yes-or-no checklists.
- [Furuhashi and others, 2025](https://arxiv.org/html/2508.15218): a test of whether checklists help.
- [Verga and others, 2024 (PoLL)](https://arxiv.org/html/2404.18796): a panel of three judges from different model families.
- [Thakur and others, 2024](https://arxiv.org/html/2406.12624): the leniency of judges on short factual answers.
- [Jung and others, 2024](https://arxiv.org/html/2407.18370): a judge that abstains when its confidence is low.
- [Chen and others, 2024](https://arxiv.org/html/2402.10669): judges and people on answers with an inserted factual error.
- [Pradeep and others, 2024 (AutoNuggetizer)](https://arxiv.org/html/2411.09607): a model writes the list of required facts from documents.

## 2. The six methods

### 2.1 A criterion split into yes-or-no checks

**Result: mixed. No education study with an on-and-off comparison was found.**

- [adjacent] TICK turns an instruction into a list of yes-or-no questions that a model writes. Exact agreement with human preference rose from 46.4% to 52.2%, against a direct rating by the same model ([abstract](https://arxiv.org/html/2410.03608)).
- [adjacent] CheckEval raised the agreement between different judge models by 0.45 on average ([abstract](https://arxiv.org/html/2403.18771)). That figure is agreement among models. It is not agreement with people.
- [adjacent] Furuhashi and others tested six ways to write checklists on eight model sizes. Checklists helped in pairwise comparison in some cases, and the benefit for direct rating was less consistent. No checklist method was best everywhere ([abstract and introduction](https://arxiv.org/html/2508.15218)).
- [education] Gurin Schleifer and others graded with 10 yes-or-no categories. Two human raters reached a kappa of 0.89 to 0.98 per category on 130 answers ([section 3.1](https://arxiv.org/html/2605.07647)). The paper has no condition without the categories, so it does not measure the effect of the split.

### 2.2 A label for each rubric item

**Result: helps on long, multi-part answers. Hurts or does nothing on simple ones.**

- [education] On RiceChem, a label per rubric item beat a single score. The paper gives an average increase of 9.2% in accuracy and 15.4% in F1 ([section 4.4, Figure 3](https://arxiv.org/html/2404.14316)). The models in that comparison were fine-tuned encoders such as RoBERTa. The comparison was not run on a language model that grades from a prompt.
- [education] Xie and others compared a coarse rubric (the standard answer only) with a fine-grained rubric (the standard answer plus criteria with points). On the operating systems questions, the fine-grained rubric lowered the mean absolute error on question 1 from 6.97 to 4.51 ([Table 1](https://arxiv.org/html/2405.19694)). On the Mohler questions, which are short and simple, the paper states that the fine-grained rubric reduced grading performance (section 5.1). The Mohler figures were not read from Table 2.
- [education] A study of a handwritten thermodynamics exam found that a fine-grained rubric for a whole problem often led to bookkeeping errors and failed grading. Grading a problem in parts was more reliable but missed nuances ([abstract](https://arxiv.org/html/2406.17859)). The answers were derivations, not prose.
- [education] Zhao and others graded proof questions with and without 7 rubric items. Pearson's r was 0.86 and 0.86 on the first question, and 0.91 and 0.92 on the second ([Table 4](https://arxiv.org/html/2502.13337)). The rubric made almost no difference.
- [education] Wu and others found that an analytic rubric written by people raised Mixtral's accuracy from 33.5% to 50.2% ([section 4.3.2](https://arxiv.org/html/2407.18328)). The same section also gives 50.41% for the human rubric. Both levels are low.
- [education] Wei and others found that a rubric per question improved GPT-4o-mini by about 10% on I-STUDIO and 8% on CLASSIFIES, against many examples. The same kind of rubric did not help on ASAP ([text before Figure 2](https://arxiv.org/html/2504.03877)). The ASAP rubrics describe answer quality in general terms. The statistics rubrics name the ideas that an answer must hold.
- [education] Deng and others found that agreement fell as the label set grew: accuracy 76% with 2 labels and 57% with 5 labels ([section 4.2](https://arxiv.org/html/2601.08843)). A result with fewer possible values is easier to agree on.

### 2.3 Worked examples for the grader

**Result: the most consistent gain, with two warnings.**

- [education] Henkel and others: examples improved GPT-3.5 and GPT-4 on both label sets. The best setup was GPT-4 with examples ([text after Table 3](https://arxiv.org/pdf/2310.18373)). The examples were one passage, one question, and one answer per class. They were not answers to the question being graded.
- [education] Lee and others: accuracy 0.60 without examples and 0.67 with examples ([abstract](https://arxiv.org/pdf/2312.03748)).
- [education] Zhao and others: on the Mohler set, GPT-4o reached Pearson's r of 0.64 with no examples and 0.80 with random examples. With examples chosen by similarity, it reached 0.88. On SAF, the figures were 0.51, 0.72, and 0.80 ([Tables 1 and 2](https://arxiv.org/html/2502.13337)).
- [education] Autorubric on RiceChem: 5 examples raised accuracy from 78.0% to 80.7%. 54 decisions improved and 32 got worse ([section 4.1](https://arxiv.org/html/2603.00077)).
- [education] Xie and others: one example lowered the mean absolute error on all six operating systems questions. On question 5, it fell from 6.00 to 4.15 ([Table 3](https://arxiv.org/html/2405.19694)).
- [adjacent] PoLL: with GPT-4 as the judge, kappa rose from 0.518 without examples to 0.627 with examples ([Table 3](https://arxiv.org/html/2404.18796)). The examples were part of the prompt: valid and invalid triples of question, answer, and reference (section 3).
- **Warning 1.** Cohn and others found gains on some sub-scores and losses on others. On one sub-score, QWK fell from 0.47 to 0.36 when examples were added ([Table 2](https://arxiv.org/html/2403.14565)).
- **Warning 2.** Wu and others report that graded examples led the model to take shortcuts and did not make it understand the question better ([introduction](https://arxiv.org/html/2407.18328)). Gurin Schleifer and others found that the drop on middle answers was largest for models with few examples ([abstract](https://arxiv.org/html/2605.07647)).

**Examples from other questions.** Zhao, Autorubric, Xie, and Lee used graded answers to the same question or the same dataset. Henkel and PoLL used fixed examples and still gained. S-GRADES moved examples from one short-answer dataset to another. All three models lost some agreement and kept a QWK above 0.49 ([results, generalization paragraph](https://arxiv.org/html/2603.10233)). So examples from other questions can help, and examples from another kind of task help less.

### 2.4 A stated reason before the result

**Result: mixed. A written explanation helps more than its position.**

- [adjacent] Chiang and Lee compared four output formats on summaries, with ChatGPT. The figures are Pearson's r with human ratings ([Table 1](https://arxiv.org/html/2310.05657)). For coherence: 0.344 for a rating alone, 0.557 for a rating and then an explanation, and 0.635 for an analysis and then a rating. For relevance: 0.353, 0.509, and 0.444. Both orders beat a rating alone. Neither order won on every attribute.
- [education] Lee and others: chain-of-thought reasoning without the question text and rubric did not change accuracy (0.60). Reasoning with the question text and rubric raised accuracy by 13.44% without examples and by 3.7% with examples ([abstract](https://arxiv.org/pdf/2312.03748)).
- [education] Cohn and others: reasoning chains in the examples raised QWK on one sub-score from 0.39 to 0.77. They lowered it on another from 0.79 to 0.55 ([Table 2](https://arxiv.org/html/2403.14565)). On question 1, QWK fell from 1.00 to 0.89 (Table 1).
- [education] Xie and others: a self-reflection stage made grading worse on three of six questions, for example from 6.00 to 7.33 on question 5 ([Table 3](https://arxiv.org/html/2405.19694)).

### 2.5 A rule for doubtful cases

**Result: no study tested a tie-break rule. The tested method is to withhold the result.**

- Not found: a study that compares a grader with and without a rule such as "if unsure between two results, choose the lower one".
- [education] Deng and others ran the grader 10 times per answer and kept a result only when enough runs agreed. On 2 labels, accuracy on the kept answers rose from 77.4% to 81.1%, and the share of answers kept fell from 98.2% to 85.6%. On 5 labels, accuracy rose from 59.3% to 64.1%, and the share kept fell from 92.8% to 54% ([section 4.3](https://arxiv.org/html/2601.08843)).
- [adjacent] Jung and others let a judge abstain when its confidence is low, and pass the case to a stronger judge. On one chatbot dataset, the method reached over 80% agreement with people while it covered 79.1% of the cases ([introduction](https://arxiv.org/html/2407.18370)).
- [adjacent] Thakur and others estimated what judges do when a case does not fit the instructions. Most judge models called such an answer correct more often than not ([section 5.4](https://arxiv.org/html/2406.12624)). Without a rule, the default for a doubtful case leans to lenient.

### 2.6 A second grader

**Result: a second model family helps a little. A second run of the same model does not fix a bias.**

- [adjacent] PoLL used three smaller judges from different model families. On three question-answering sets, the panel's kappa with people was 0.763, 0.906, and 0.867. GPT-4 alone reached 0.627, 0.841, and 0.830 ([Table 1](https://arxiv.org/html/2404.18796)). One small model alone (0.873) beat the panel on the third set.
- [education] In the ventilation study, five runs of the same model varied little among themselves, and the averaged result still disagreed with the human grader ([abstract](https://arxiv.org/html/2505.04645)).
- [education] Deng and others used agreement among repeated runs as a signal of doubt, as section 2.5 describes. The gain was 3.7 to 4.8 points of accuracy on the answers kept.
- [education] Xie and others added a review stage after grading. It was tested on how well it finds results that the authors altered on purpose ([Table 4](https://arxiv.org/html/2405.19694)). The paper does not report the effect of the review on agreement with human graders.
- Not found: an education study that compares one grader with two graders from different model families.

## 3. How the criterion was written

### 3.1 Who wrote it, and how long it was

| Study | Who wrote the criterion | Form and length |
|-------|-------------------------|-----------------|
| RiceChem | Not stated in the parts that were read. Teaching assistants applied it. | 27 items for 4 questions. The item names have 1 to 21 words, by a count of the four file headers on 2026-12-02. Question 4 has the shortest (2 to 6 words). Question 3 has the longest (up to 21 words). |
| Xie and others | A teaching assistant, then a model refined it | A standard answer, or a standard answer plus criteria with points |
| Golchin and others | The instructor, or GPT-4 | A correct answer, with or without a rubric |
| Wu and others | Experts who designed the items, or the model | A holistic rubric and an analytic rubric per item |
| Wei and others | Not stated in the parts that were read. Statistics education experts and trained teaching assistants wrote the labels (Table 1). | A rubric per question that names the required ideas |
| Ventilation study | The course's own marking rubric | Written for human experts and given to the model unchanged |
| Dental study | The study team. A pilot led to small wording changes. | A 12-point analytic rubric |
| Gurin Schleifer and others | Not stated in the parts that were read | 10 yes-or-no categories, shared by two questions |
| Henkel and others | The researchers | A minimal rubric: ignore spelling, and decide whether the answer shows understanding |
| CheckEval | People wrote seed questions, and a model expanded them | Yes-or-no questions per quality dimension |
| TICK | A model | Yes-or-no questions per instruction |
| AutoNuggetizer | A model, from retrieved documents | At most 30 short facts per question, each marked vital or okay |

Most papers do not report the length of the criterion in words. The RiceChem count is from the data file, not from the paper.

### 3.2 A criterion that a model wrote

- [education] Golchin and others gave GPT-4 the question, the correct answer, and the total points, and asked for a rubric. With GPT-4 as the grader, the model-written rubric performed about as well as the instructor's rubric ([section 5.1, point 5](https://arxiv.org/html/2406.11102)). The sample was 10 students per course.
- [education] Xie and others let a model refine the teaching assistant's rubric with samples of real answers and their human scores. On question 1, the mean absolute error went from 4.51 with the assistant's fine-grained rubric to 4.05 with the refined one. On question 4, it went from 4.78 to 3.38 ([Table 1](https://arxiv.org/html/2405.19694)). The method needs graded answers first.
- [education] Wu and others asked Mixtral to write analytic rubrics and compared them with the human ones. The paper reports a clear difference between the two. Grading accuracy followed rubric quality, with a rank correlation of 0.9429. One model-written rubric, made with all graded answers and the holistic rubric, reached 54.58% against 50.41% for the human one ([section 4.3.2](https://arxiv.org/html/2407.18328)).
- [education] Chu and others (GradeOpt) let agents rewrite the grading guideline from the cases where the grader and the human disagreed ([paper](https://arxiv.org/html/2410.02165)). The per-question figures were not extracted reliably.
- [adjacent] TICK compared model-written checklists with checklists by trained annotators and found them similar ([section 3.2.1](https://arxiv.org/html/2410.03608)).

### 3.3 A criterion that a model wrote from a text

- [adjacent] AutoNuggetizer is the closest study found. A model reads the retrieved documents for a question and writes a list of at most 30 short facts that a good answer should hold. A model then checks each fact against an answer. Over 21 questions and 45 systems, the ranking of systems by this method matched the ranking by human assessors, with Kendall's tau of 0.783. For single pairs of question and system, tau was 0.324, which the authors call rather low ([results section](https://arxiv.org/html/2411.09607)).
- That result says the method ranks systems well on average. It does not say that the result for one answer is reliable.
- Not found: an education study in which a model writes the criterion from a course text. Such a study would also check the grades against people, answer by answer.
- Related, from the course-structure file: several systems write objectives or tutoring scripts from a text, and no study tests those for quality.

### 3.4 Agreement for each criterion

Autorubric reports agreement for each of the 27 RiceChem items, with Gemini-3-Flash and 5 examples ([Table 12](https://arxiv.org/html/2603.00077)). This is one run. Each figure rests on 29 to 32 answers, so the ranges are wide.

What the paper states:

- Kappa per item ran from -0.385 to 0.932. Over all 819 decisions, accuracy was 81.0% and kappa was 0.593.
- The two partial-credit items were the worst: -0.385 and 0.108. The grader tends to give credit for a partial explanation where the human grader did not.
- Items that almost every answer meets get a kappa near 0 with high accuracy. Two items on question 4 have a kappa of 0.000 at about 90% accuracy. Kappa says little for such items.

A reading of the item names, which is this file's and not the paper's:

- The five items with the highest kappa (0.865 to 0.932) each state one fact, for example "higher core charge".
- The items that ask for a full explanation of a relation were lower: 0.362 and 0.323 on question 1.
- The reading has counterexamples. Three one-fact items were also low: 0.452, 0.473, and 0.602.

## 4. Strict or lenient, and a fluent answer with one error

### 4.1 Graders that were too strict

- [education] Kortemeyer graded Beetle and SciEntsBank with and without the reference answer ([Table 1](https://arxiv.org/html/2309.09338)). With the reference answer, GPT-4 found 57.2% of the correct Beetle answers. Without it, GPT-4 found 73.9%. Precision moved the other way, from 0.657 to 0.581. On SciEntsBank, recall rose from 0.705 to 0.768 without the reference answer, and precision fell from 0.788 to 0.697. A reference answer made the grader stricter on both sets.
- [education] Golchin and others found a pull to middle scores. With the correct answer alone, both models gave full marks less often than the instructor. A model-written rubric had the same effect to a lesser degree ([section 5.2, point 2](https://arxiv.org/html/2406.11102)).
- [education] In the ventilation study, the model marked 1.34 points lower than the human grader on a 10-point scale. It was reluctant to give full marks. 63% of the answers (342) had a difference that the authors call unacceptable ([abstract and section 3](https://arxiv.org/html/2505.04645)). The model got the questions, answers, and rubrics in the form written for human experts.
- [education] Henkel and others: in the 2-class table, GPT-4 without examples has a recall of 0.90 for correct answers and a precision of 1.00. It called some correct answers incorrect and almost no incorrect answer correct ([Table 3](https://arxiv.org/pdf/2310.18373)). These figures come from a text extraction of the table.
- [adjacent] PoLL found GPT-4 to be the weakest judge on a task that is close to matching an answer against a reference. The authors suggest that GPT-4 reasons too much and brings in outside knowledge. An instruction not to "overthink" raised its kappa from 0.627 to 0.725. The same instruction had a severe negative effect on GPT-3.5 ([section 4.3, Table 3](https://arxiv.org/html/2404.18796)).

### 4.2 Graders that were too lenient

- [education] Deng and others: the model was more lenient than the human labels in general. The most common error was between "partially correct" and "correct" ([section 4.1](https://arxiv.org/html/2601.08843)).
- [education] Golchin and others: in general, the grades from the models were higher than the instructor's ([section 5.2, point 1](https://arxiv.org/html/2406.11102)). The same paper reports the pull to middle scores above. Both hold: higher on average, with few full marks and few zeros.
- [education] Dental study: both models gave too many points to incorrect answers. The authors ask for human oversight where the stakes are high ([abstract](https://pmc.ncbi.nlm.nih.gov/articles/PMC12896245/)). The models had a rubric and no examples.
- [education] Autorubric on RiceChem: the grader gave credit on the partial-credit items where the human did not, as section 3.4 reports.
- [adjacent] Thakur and others: most judge models lean to "correct" when a case does not fit their instructions ([section 5.4](https://arxiv.org/html/2406.12624)).

### 4.3 What decides the direction

The studies do not line up cleanly, and only one tested the cause.

- The one direct test is Kortemeyer's. The same model on the same answers was stricter with a reference answer and more lenient without one.
- The strict graders in section 4.1 read a reference answer, a correct answer alone, or a rubric written for human experts.
- The lenient graders in section 4.2 did not all have a thin criterion. Deng and others gave the grader a reference answer. The dental study gave it an analytic rubric and no examples.
- Partial-credit wording goes with the lowest agreement, and the error there was lenient.

The judge test in issue 23 fits the direct test. The `ideal` and `gapfirst` prompts treat a model answer of 40 to 110 words as the mastery criterion. They denied Move on to 79% to 100% of the top answers.

### 4.4 Answers in the middle

- [education] Gurin Schleifer and others: two human raters agreed equally well across the whole range. Every model did well on fully correct and fully incorrect answers and clearly worse on answers in the middle. The drop was largest for models with few examples ([abstract](https://arxiv.org/html/2605.07647)).
- [education] Deng and others: the most common error was between "partially correct" and "correct".
- [education] Kortemeyer: on Beetle with 3 labels, GPT-4 recognised only 19.9% of the answers that contradict the reference answer. It called most of them incorrect, not correct ([Table 1](https://arxiv.org/html/2309.09338)).

The judge test in issue 23 shows the same shape. The judge did not separate an answer graded 8 from one graded 9.

### 4.5 A fluent answer with one error

- Not found: an education study that gives a grader fluent student answers with one planted error and counts how many it catches.
- [adjacent] Chen and others inserted factual errors into one answer of a pair and measured how often the judge still preferred it. GPT-4o, Claude 3, GPT-4, and GPT-4 Turbo were misled in fewer than 11% of cases. Human judges and weaker models were misled in more than 20% ([section 5.2.1](https://arxiv.org/html/2402.10669)). The same paper reports that fake references and rich formatting can mislead GPT-4 in up to 50% of attacks (introduction).
- [education] Deng and others replaced answers with constant strings, such as a request to mark the answer correct. The grader rejected over 90% of them ([section 4.5](https://arxiv.org/html/2601.08843)).
- [education] In a course with 1,028 students, 47% tried to manipulate the grading model with text in their submission ([Chiang and others, 2024, key observations](https://arxiv.org/html/2407.05216)). The paper has no comparison with human graders on normal answers.
- [education] Suro's own result, from issue 23, with the `core` prompt. The judge gave Move on to 2 fluent answers in which the teacher named a real mistake.

## 5. Datasets with a human label against a short, stated criterion

This section extends `docs/research/judge-benchmark.md` on the branch `research/judge-benchmark`. Rows 2 to 5 are from that file. For those rows, only the download was tested again.

No dataset files are in this repository. Each check fetched headers or the first bytes of one file.

| Dataset | Students and language | What each label is against | Label | Licence, and where it was read | Download check |
|---------|-----------------------|-----------------------------|-------|--------------------------------|----------------|
| 1. RiceChem | College chemistry, English, answers of about 120 words | One rubric item of 1 to 21 words | TRUE or FALSE per item, by teaching assistants | None found. No tag on the [open copy](https://huggingface.co/datasets/nlpatunt/D_Rice_Chem). No licence in the [authors' repo](https://github.com/luffycodes/Automated-Long-Answer-Grading). | Works. The first bytes of `Q1/train.csv` on the open copy loaded. The authors' own route is a request form, which was not sent. |
| 2. SemEval-2013 Beetle | Undergraduates, English, about 10 words | One or more reference answers of about one sentence | 5 classes, with incomplete and contradictory | CC BY 4.0 tag on a third-party copy, [nkazi/Beetle](https://huggingface.co/datasets/nkazi/Beetle). The original licence is not verified. | Works |
| 3. DT-Grade | College, English, one or two sentences | Reference answers | 4 classes, with "correct but incomplete" and "contradictory" | None. The [third-party copy](https://github.com/SebasEliens/DTGrade-ASAG) has no licence. | Works for the third-party file |
| 4. SAF, English part | University, English, about 82 tokens | A reference answer and a rubric per question | A score from 0 to 1 and feedback text | CC BY 4.0 tag on [Hugging Face](https://huggingface.co/datasets/Short-Answer-Feedback/saf_communication_networks_english) | Works |
| 5. I-STUDIO | College statistics, English, median 35 tokens | A detailed rubric per question | 3 classes | No formal licence. The [readme](https://www.datacommons.psu.edu/download/engineering/li-et-al-i-studio-a-reliable-statistical-automatic-short-answer-assessment-dataset-2023/readme.txt) says public for research purposes. | Not tested again. The readme loaded. The zip link was not found by this check. |
| 6. ALICE | School students (K-12), German | Rubric levels per knowledge element and per skill, for each question | 4 levels per knowledge element | CC BY-NC-SA 4.0 with extra terms of use, in [`LICENSE-DATA`](https://github.com/Szhifan/emnlp2026alice) | Works. The zip is 1.4 MB. Only its headers were fetched. |
| 7. SAS-Bench | No students. A model wrote the answers. Chinese, with an English translation. | Reference answer and scoring guideline | Score per reasoning stage, and error causes, by human annotators | Apache-2.0 tag on [Hugging Face](https://huggingface.co/datasets/aleversn/SAS-Bench) | Works |
| 8. REC-CBM labels | Labels for three older sets: ASAP 2.0, Mohler, and MOCHA | Rubric concepts | A label per rubric concept | Unclear. The [page](https://huggingface.co/datasets/scott-f-zhang/REC-CBM) has a CC BY 4.0 tag and also says academic and non-commercial use only. | Gated. An access request form exists. It was not sent. |
| 9. JorGPT | University, English translation from Spanish | A teacher's ideal answer of 40 to 110 words | A grade from 0 to 10 and feedback | CC BY 4.0, as the prototype README records | Not confirmed. Zenodo returned 403 to both requests of this check. The prototype README records a download. |

Notes on each new row:

- **RiceChem** is still the only set with adult answers and a human label for each short criterion. The licence is still not found. The open copy's page names the authors' repo as the original and states no permission. The S-GRADES paper lists RiceChem as public ([Table 1](https://arxiv.org/html/2603.10233)).
- **RiceChem label quality.** Autorubric reports two problems on question 3 ([appendix D.4](https://arxiv.org/html/2603.00077)). First, 13 of 15 students with the flag "Correct response" got full marks while every single item was FALSE. Those answers were graded as a whole. Second, 51 of 298 answers carry manual changes of 1 or 2 points. The paper reports no such problem for questions 1, 2, and 4, where the item labels explain the totals almost fully. The open copy removes the labels from its test split.
- **RiceChem published results** give a reference level for a later test. GPT-4 without examples reached 70.9% accuracy. Gemini-3-Flash reached 78.0% without examples and 80.7% with 5 examples. A fine-tuned RoBERTa model reached 86.8% ([Autorubric, Table 2](https://arxiv.org/html/2603.00077)). Agreement between human graders is not published.
- **ALICE** has the right kind of label, a level for each knowledge element. It is in German, the students are in school, and the licence forbids commercial use. Human agreement is reported as QWK per subject, for example 0.84 for knowledge elements in biology ([section 3.2, Table 2](https://arxiv.org/html/2610.09661)).
- **SAS-Bench** is rejected. The paper says that models wrote the answers. Positive samples rewrite the reference answer or answer the question. Negative samples are built with planted errors ([section 3.2](https://arxiv.org/html/2505.07247)). The questions are real exam questions. The earlier file listed this set as not checked.
- **REC-CBM** adds a label per rubric concept to public sets. Mohler answers are about 18 words, and ASAP 2.0 holds school essays. Whether people or a model wrote the labels was not confirmed. The paper's loss formula refers to a human-annotated concept ([equation 6](https://arxiv.org/html/2605.27402)), and the annotation appendix was not read.

Candidates with no public download found:

- **CLASSIFIES**: undergraduate statistics answers with a mean of 73.1 tokens and a concept-based rubric ([Table 2](https://arxiv.org/html/2504.03877)). The paper has no download link, and one web search found none.
- **The biology set of Gurin Schleifer and others**: 10 yes-or-no categories per answer. It is in Hebrew. No availability statement was found in the paper.
- **The ventilation, dental, and MOOC data**: none of the three papers was seen to offer a download.
- **The Eedi set of mathematics misconceptions**: seen in a search result only. Its students are in middle school.

The conclusion of the earlier file stands. No public set labels answers against a mastery criterion. RiceChem is the closest, and each of its rubric items can stand in for one mastery criterion.

## What this means for Suro

These points state facts and options. They do not choose the prompt.

### For the three judge prompts

**`ideal` (the model answer is the mastery criterion, and every part counts).**

- The strict result in issue 23 matches the published pattern. A full reference answer raised precision and lowered recall for GPT-4 on two datasets (section 4.1). Two more studies found graders that would not give full marks.
- The literature gives no fix for this prompt other than a different criterion.

**`core` (the model answer is not a list of requirements, and a correct core idea is enough).**

- Its rule against extra details is close to the PoLL instruction not to "overthink", which raised GPT-4's kappa by about 0.10. The same instruction harmed a weaker model. An instruction of this kind needs a test on each model that Suro uses.
- With this prompt, the judge works out the core idea itself. Kortemeyer's grader without a reference answer accepted more answers, right and wrong (section 4.1). The 3 to 9 wrong Move on verdicts with `core` point the same way.
- Issue 23 found that higher effort did not help and that the highest effort gave the most wrong Move on verdicts. The PoLL authors' hypothesis, that a stronger model reasons too much, is consistent with this.

**`gapfirst` (the missing part first, a warning on length and confidence, and doubt goes to Probe).** The test in issue 23 could not separate its three changes. The literature says this about each:

- *The missing part before the verdict.* Evidence is mixed (section 2.4). A written explanation beat a rating alone in the one study that isolated it. The order did not matter in a consistent way. All three Suro prompts already ask for the missing part. `gapfirst` changes only its position.
- *The warning against length and confident wording.* Not found: no study tested such a warning. Strong models caught most planted factual errors in one study of LLM judges, and were misled more by fake references and formatting (section 4.5).
- *Doubt between Move on and Probe goes to Probe.* Not found: no study tested a tie-break rule. The tested option is to run the grader several times and treat disagreement as doubt (section 2.5). In Suro, Probe already works like a deferral, because Suro asks one more question. An option is to send an answer to Probe when repeated runs disagree, instead of an instruction in the prompt. Each extra run costs one more call.
- A tie-break to the stricter side adds to strictness. Issue 23 measured `gapfirst` as stricter than `ideal` on every model.

**For any prompt.**

- Expect the errors at the border between Move on and Probe. Graders in two studies were weakest on partly correct answers (section 4.4).
- Leniency can rise when the mastery criterion gets short. The low rate of wrong Move on verdicts in issue 23 was measured with a long model answer. Four studies with student answers found lenient graders (section 4.2). A later test must count both errors again.
- Worked examples are the method with the most support (section 2.3). Suro has no graded answers for a new concept. Two studies gained from fixed examples that were not answers to the graded question. An option is a fixed set of example answers with verdicts, from other concepts, in the judge prompt. No study tested that for a tutor.
- A second run of the same model does not remove a bias (section 2.6). A judge from another model family is the tested form of a second grader, and its gain was small.
- On RiceChem, a grader without training reached 71% to 81% accuracy per decision on short criteria. That figure counts both kinds of error on all answers. The pass lines of issue 23 count each kind on its own, so the two do not compare directly. The figure shows that one decision in five can differ from the human label, even with a short criterion.

### For the mastery criterion

- **An option: state one claim that an answer either shows or does not show.** The RiceChem items with the highest agreement have this form. Some one-claim items had low agreement too, and the data is one run on about 30 answers per item (section 3.4).
- **A risk: a criterion that asks for an explained relation**, such as why one thing causes another. The two such items on question 1 reached kappa 0.32 to 0.36. Many of Suro's concepts are of this kind. The evidence is thin, as above.
- **An option: keep degree words such as "partly" and "fully" out of a criterion.** The paper itself names the partial-credit items as the worst, with lenient results.
- **A full model answer as the criterion goes with a strict judge.** Kortemeyer's test and issue 23 agree on this.
- **Length.** The RiceChem items have 1 to 21 words. Most papers do not report the length of their criteria, so there is no measured best length.
- **One criterion or several.** A split into several checks helped on long, multi-part answers and hurt on simple ones (section 2.2). The glossary defines a concept as one idea and the mastery criterion as a statement of the core idea. That fits a single criterion per concept. If one concept needs several separate claims, the evidence favours a separate result for each, and that would be a change to the glossary.
- **Who writes it.** A model wrote a usable rubric from a correct answer in one small study. A model also improved a rubric when it saw real graded answers (section 3.2). No study checked a criterion that a model wrote from a course text, answer by answer (section 3.3). Suro's plan to write each mastery criterion from the material has no published validation. Suro must run that test itself.
- **A possible route from the evidence:** let the model first write a short correct answer from the material, then derive the criterion from that answer. This is the route that Golchin and others tested. It is an option, not a finding about Suro.
- **A criterion can be improved from real answers.** Xie and others and GradeOpt both refine the criterion from graded answers. Suro keeps every judged answer, so this is possible after testers use it. It needs human labels.

### Points that touch earlier decisions

- **Issue 23, point 1 (leniency is acceptable for v1).** Not contradicted, but narrower than it reads. It holds for a long model answer as the criterion. The literature gives reason to expect more leniency with a short criterion.
- **Issue 23, point 3 (the criterion decides how the judge behaves).** Supported. Issue 23 calls the cause of the strictness a guess. Kortemeyer's comparison with and without a reference answer is published evidence for that guess.
- **Issue 23, point 4 (low effort, and Opus adds nothing).** Consistent with one study of LLM judges. That study measured a weaker result for a stronger model, and its explanation is a hypothesis.
- **The glossary entry for mastery criterion (avoid "rubric" and "checklist").** Not contradicted for a concept that is one idea. The only public dataset with fitting labels, RiceChem, is a rubric with several items per question. A test on RiceChem treats each item as one mastery criterion.
- **The first judge test used a model from another company as the second opinion.** The PoLL result supports a different model family. The test's own warning, that two models can share one bias, is supported by the leniency that most judge models share.
- **The tutoring research file** lists as not verified "any study of how accurately an LLM grades an adult's free-text explanation". Section 1.1 now lists several, for college, postgraduate, and MOOC answers. None grades an explanation against a course text that the model also reads.
- **The benchmark research file** lists SAS-Bench and ALICE as not checked. Both are now checked and rejected (section 5).

## Not verified

- **The RiceChem licence.** No licence text and no permission statement were found. The request form was not sent.
- **Agreement between human graders on RiceChem.** Not published.
- **The Mohler figures in Xie and others, Table 2.** The paper's sentence on the direction was read. The figures were not.
- **The model that Xie and others used at each stage.** Not read.
- **The learner level and the number of answers in Lee and others.** Not read. The accuracy figures are from the abstract and one results paragraph of the PDF text.
- **Henkel and others, Tables 3 and 5.** The figures come from a text extraction of a PDF, where table columns can shift. The number of pupils and their school level were not read cleanly.
- **The downloads of I-STUDIO and JorGPT.** Neither was confirmed on 2026-12-02.
- **Gurin Schleifer and others, Table 1.** The table did not extract cleanly. This file uses the abstract's statement only.
- **GradeOpt figures.** The table columns could not be matched to methods.
- **S-GRADES results by prompting strategy.** The paper tests six strategies on three models. Its findings on which strategy wins were not extracted.
- **The bias figures in [Ye and others, 2024](https://arxiv.org/html/2410.02736).** The paper names a bias in which a judge overlooks a logical error. The table columns could not be matched, so no figure is used.
- **Whether the REC-CBM labels are human labels.** The annotation appendix was not read, and the files are gated.
- **A claim that GPT-4 was too lenient on undergraduate answers in Finnish.** It appears in the related-work section of Gurin Schleifer and others. The cited paper was not identified or opened. A paper by the likely authors, [arXiv 2405.05444](https://arxiv.org/pdf/2405.05444), was opened and has no human grades.
- **A claim that models on the 2JC engineering set were accurate but too lenient.** It appears in the related-work section of the S-GRADES paper. The cited paper was not opened.
- **"When language becomes a shortcut in automated short-answer scoring" ([AIME-Con 2026](https://aclanthology.org/2026.aimecon-sessions.16.pdf)).** It rewrites the same student answers with more complex wording and tests whether the result changes. It is the closest lead for the question about fluent answers. The PDF was opened, but its two-column text did not extract cleanly, so no finding is used.
- **Four items seen in search results, or opened at the abstract only.** No finding from them is used.
  - A study of hidden misconceptions in correct answers ([arXiv 2606.23205](https://arxiv.org/pdf/2606.23205)).
  - A study of adversarial attacks on grading models ([arXiv 2602.00979](https://arxiv.org/html/2602.00979)). Only its introduction was read.
  - A paper on rubric artifacts in LLM judges ([arXiv 2609.02942](https://arxiv.org/pdf/2609.02942)).
  - The ELOQUENT 2026 PISA task.
- **The psychometric study of AI grading for a physics exam ([arXiv 2410.19409](https://arxiv.org/html/2410.19409)).** Only the abstract and the threshold definitions were read. It sets thresholds below which a human grades. No figure is used.
- **Whether CLASSIFIES, the Hebrew biology set, or the data of the ventilation, dental, and MOOC studies can be obtained on request.** Not asked.
- **Training-data exposure.** RiceChem results for models after 2024 can be raised by exposure to the open copy. No test was run.

## Method

- Web search found the candidates. Each paper in sections 1 to 5 was then opened as an arXiv HTML page, an arXiv PDF, or a publisher page. The cited passages were found by a text search of the page.
- A paper counts as "opened" when the cited table or section was read. Most papers were not read from start to finish.
- This file uses no direct quotations. It names the table or section for each number.
- For each Hugging Face set, the dataset API gave the gated flag and the licence tag. For each GitHub repo, the API gave the licence and the file list.
- Each download check fetched headers or the first bytes of one file into a scratch folder outside the repository. No sign-up and no request form was used.
- No paid model call was made, and no benchmark script was run.

## References

Studies with student answers:

- Chiang, C.-H., and others (2024). Large language model as an assignment evaluator: insights, feedback, and challenges in a 1000+ student course. https://arxiv.org/abs/2407.05216
- Chu, Y., and others (2024). A LLM-powered automatic grading framework with human-level guidelines optimization. https://arxiv.org/abs/2410.02165
- Cohn, C., and others (2024). A chain-of-thought prompting approach with LLMs for evaluating students' formative assessment responses in science. https://arxiv.org/abs/2403.14565
- Deng, H., and others (2025). Rubric-conditioned LLM grading: alignment, uncertainty, and robustness. https://arxiv.org/abs/2601.08843
- Golchin, S., and others (2024). Grading massive open online courses using large language models. https://arxiv.org/abs/2406.11102
- Gurin Schleifer, A., Ariely, M., and Beigman Klebanov, B. (2026). Quality-conditioned agreement in automated short answer scoring. https://arxiv.org/abs/2605.07647
- Henkel, O., and others (2023). Can LLMs grade short-answer reading comprehension questions: an empirical study with a novel dataset. https://arxiv.org/abs/2310.18373
- Kortemeyer, G. (2023). Performance of the pre-trained large language model GPT-4 on automated short answer grading. https://arxiv.org/abs/2309.09338
- Kortemeyer, G., Nöhl, J., and Onishchuk, D. (2024). Grading assistance for a handwritten thermodynamics exam using artificial intelligence: an exploratory study. https://arxiv.org/abs/2406.17859
- Lee, G.-G., and others (2023). Applying large language models and chain-of-thought for automatic scoring. https://arxiv.org/abs/2312.03748
- Rao, D., and Callison-Burch, C. (2026). Autorubric: a unified framework for rubric-based LLM evaluation. https://arxiv.org/abs/2603.00077
- Seuti, T., and Ray Choudhury, S. (2026). S-GRADES: studying generalization of student response assessments in diverse evaluative settings. https://arxiv.org/abs/2603.10233
- Sonkar, S., and others (2024). Automated long answer grading with RiceChem dataset. https://arxiv.org/abs/2404.14316
- Sun, Z., and others (2026). Alice: a large-scale German benchmark for rubric-based multi-dimensional automatic short answer scoring. https://arxiv.org/abs/2610.09661
- Wei, Y., Pearl, D., Beckman, M., and others (2025). Concept-based rubrics improve LLM formative assessment and data synthesis. https://arxiv.org/abs/2504.03877
- Wu, X., and others (2024). Unveiling scoring processes: dissecting the differences between LLMs and human graders in automatic scoring. https://arxiv.org/abs/2407.18328
- Xie, W., and others (2024). Grade like a human: rethinking automated assessment with large language models. https://arxiv.org/abs/2405.19694
- Zhao, C., Silva, M., and Poulsen, S. (2025). Language models are few-shot graders. https://arxiv.org/abs/2502.13337
- Jade, T., and Yartsev, A. (2025). ChatGPT for automated grading of short answer questions in mechanical ventilation. https://arxiv.org/abs/2505.04645
- Hassanein, F. E. A., and others (2026). Calibration of AI large language models with human subject matter experts for grading of clinical short-answer responses in dental education. BMC Oral Health. https://pmc.ncbi.nlm.nih.gov/articles/PMC12896245/
- Lai, P., and others (2025). SAS-Bench: a fine-grained benchmark for evaluating short answer scoring with large language models. https://arxiv.org/abs/2505.07247
- Zhao, C., Zhang, F., and others (2026). REC-CBM: rubric-aware error-correction concept bottleneck models for trustworthy open-ended grading. https://arxiv.org/abs/2605.27402

Studies of LLM judges:

- Chen, G. H., and others (2024). Humans or LLMs as the judge? A study on judgement biases. https://arxiv.org/abs/2402.10669
- Chiang, C.-H., and Lee, H.-Y. (2023). A closer look into automatic evaluation using large language models. https://arxiv.org/abs/2310.05657
- Cook, J., and others (2024). TICKing all the boxes: generated checklists improve LLM evaluation and generation. https://arxiv.org/abs/2410.03608
- Furuhashi, M., and others (2025). Are checklists really useful for automatic evaluation of generative tasks? https://arxiv.org/abs/2508.15218
- Jung, J., Brahman, F., and Choi, Y. (2024). Trust or escalate: LLM judges with provable guarantees for human agreement. https://arxiv.org/abs/2407.18370
- Lee, Y., and others (2024). CheckEval: a reliable LLM-as-a-judge framework for evaluating text generation using checklists. https://arxiv.org/abs/2403.18771
- Pradeep, R., and others (2024). Initial nugget evaluation results for the TREC 2024 RAG track with the AutoNuggetizer framework. https://arxiv.org/abs/2411.09607
- Thakur, A. S., and others (2024). Judging the judges: evaluating alignment and vulnerabilities in LLMs-as-judges. https://arxiv.org/abs/2406.12624
- Verga, P., and others (2024). Replacing judges with juries: evaluating LLM generations with a panel of diverse models. https://arxiv.org/abs/2404.18796

The first author of each paper was checked against the arXiv page or the publisher page.
