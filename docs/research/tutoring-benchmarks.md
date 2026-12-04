# Published tutoring benchmarks for choosing the tutor model

This file answers issue 33 of this repository. The question: can a published benchmark decide which Claude model is Suro's tutor?

The candidate tutor models are Claude Haiku 5.5, Claude Sonnet 5.5, and Claude Opus 5.5 (`claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`).

The file reports findings. It does not pick a benchmark or a pass line. Those are the owner's decisions.

Every page cited here was fetched on 2026-12-04. Leaderboards and prices change, so read each number as the value on that date.

## Answer

### Point 1: published scores for the three models

- **TutorBench**: no. The live leaderboard lists 27 models. The newest Claude entries are `claude-opus-4-6`. No Haiku model is listed at all.
- **MathTutorBench**: no. The leaderboard lists 17 models. The only Claude entry is `anthropic/claude-sonnet-4.6`.
- **One other benchmark has all three**: The Pedagogy Benchmark. At each model's best listed setting, Opus 5.5 scores 91.9%, Sonnet 5.5 scores 88.3%, and Haiku 5.5 scores 85.9%. It is a multiple-choice test of teaching knowledge from teacher exams. It measures none of the four tutor behaviours.
- No other candidate in section 3 lists any of the three models. The newest tutoring benchmark found, TutorCaseBench, tested Claude Opus 4.7 and Claude Haiku 4.5.
- **Cost to run the two named benchmarks on the three models**, as estimates:
  - MathTutorBench: about $60 to $115 in total, plus a local run of a small scoring model.
  - TutorBench: about $90 to $630 in total. Most of the range comes from the benchmark's judge model.
- **A self-run TutorBench number does not compare with the published numbers.** This research found no public evaluation code and no public judge prompt. The public data set has 1,473 items, and the paper states 1,490. The published judge model, Claude Sonnet 4, was retired from the Claude API on June 15, 2026.

### Point 2: fit with what Suro's tutor does

No benchmark found here measures all four tutor behaviours on a material that the learner supplies.

| Tutor behaviour | TutorBench | MathTutorBench |
|---|---|---|
| Explain a concept from a given material | No | No |
| Ask practice questions | No | Partly |
| Respond to a wrong answer | Yes | Yes |
| Search for a missing idea | No | No |
| Subjects | Six STEM subjects | Mathematics only |
| Level | High school and AP | Middle school to high school word problems |

Both benchmarks score one generated reply to a conversation that is already written. Neither gives the model a material to teach from.

Both measure a nearby skill: finding a student's mistake or misconception in one reply. That is not a search for an idea that the material assumes.

### Point 3: licence

- **MathTutorBench**: the paper states CC BY 4.0 for code and data. CC BY 4.0 allows this use with attribution. The repository has no licence file, and one of its data sets has no licence on its card.
- **TutorBench**: the full data set states no licence. Only the 30-item sample states one, CC BY-NC 4.0. This file cannot confirm that the owner may use the full data set.
- **Publishing scores**: a score is not a copy of the data. Copying benchmark items or rubrics into the repository is a copy, and the licence then applies.

### Closest benchmark, and what it leaves unmeasured

MathTutorBench is the closest benchmark that the owner can run today with a stated licence. The statement is in the paper and in a README badge. It measures the response to a wrong answer well. It leaves these unmeasured:

- Teaching from a material that the learner supplies.
- Any subject other than mathematics.
- Explaining a concept.
- Writing practice questions about a concept.
- The search for a missing idea over several exchanges.
- Adult learners.

TutorBench has wider subjects and expert-written rubrics. A run today is a reimplementation: no judge prompt is public, and the full data set states no licence.

TeachArena is closer in shape than either named benchmark. It has 100 tutoring conversations with a simulated student across 13 disciplines, under CC BY 4.0. It needs a third-party harness and non-Claude models to run, and this file did not cost it.

## Terms

- "Learner" means an adult who uses Suro. The benchmarks say "student." This file keeps "student" for the person in a benchmark.
- "Material" has its Suro glossary meaning. The benchmarks use textbook chapters, problems, or conversations instead.
- "Missing idea" has its Suro glossary meaning. The benchmarks measure a related but different thing: finding a student's mistake or misconception.
- "Score," "rubric," "subject," and "turn" are the benchmarks' terms.
- "Benchmark judge" means the model that a benchmark uses to score replies. Suro's own judge is out of scope for this file.
- "Model reply" means the one message that the tested model writes for a benchmark item.

## 1. TutorBench

### 1.1 What it is

- TutorBench is a benchmark from Scale AI. The paper is [Srinivasa and others (2025)](https://arxiv.org/abs/2510.02663).
- The paper describes 1,490 items, 828 of them with an image of student work, and 15,220 rubric criteria ([paper, HTML version](https://arxiv.org/html/2510.02663v1)).
- The full data set on Hugging Face has 1,473 items, 17 fewer than the paper states ([data set API](https://huggingface.co/api/datasets/ScaleAI/TutorBench)).
- It covers six subjects: biology, physics, chemistry, statistics, calculus, and computer science. The level is high school and AP (paper, section 1).
- It has three task types (paper, section 2.1):
  - Adaptive explanation: a student question, a tutor explanation, and a student follow-up are given. The model answers the follow-up.
  - Assessment and feedback: a question and an incorrect student solution are given. The model finds and classifies the mistakes.
  - Active learning support: a question and a partial or incorrect student solution are given. The model writes a hint and must not give the answer.
- The model writes one reply for each item. The benchmark "evaluates only the final response in a conversation with a pre-specified history" (paper, section 3.6).
- A benchmark judge marks each rubric criterion as pass or fail. Each item has 3 to 39 criteria (paper, section 2.3).
- Criteria have weights of 5, 1, or -5. The score of an item is the weighted share of criteria passed. The score of a model is the mean over items, from 0% to 100% (paper, sections 2.3 and 3.1).
- The benchmark judge is Claude Sonnet 4. Its F1 against the majority of three human raters is 0.81 or 0.82 (paper, sections 2.3 and 3.7).
- The authors kept only hard items. Five models answered each candidate item, and an item stayed if at least three scored under 50% (paper, appendix A.1). One of the five was Claude 3.7 Sonnet.

### 1.2 Published scores

Read from: [Scale Labs leaderboard for TutorBench](https://labs.scale.com/leaderboard/tutorbench).

- The leaderboard lists 27 models. None is Haiku 5.5, Sonnet 5.5, or Opus 5.5.
- The scores below are for other model versions. They are not scores for the three candidate models.

| Leaderboard entry | Score (%) | Interval |
|---|---|---|
| Muse Spark (rank 1) | 68.55 | ±0.95 |
| gpt-5.4-pro-2026-03-05 (rank 2) | 56.62 | ±1.02 |
| gemini-2.5-pro-preview-06-05 (rank 3) | 55.65 | ±1.11 |
| claude-opus-4-6-thinking-max | 53.68 | ±1.02 |
| claude-opus-4-6 (Non-Thinking) | 53.55 | ±1.01 |
| claude-opus-4-5-20251101-thinking | 51.20 | ±0.99 |
| claude-opus-4-5-20251101 | 49.82 | ±0.98 |
| claude-sonnet-4-5-20250929-thinking | 49.00 | ±1.01 |
| claude-sonnet-4-5-20250929 | 45.70 | ±1.01 |
| gpt-4o (lowest) | 36.12 | ±0.96 |

- The paper reports that Claude models score higher than other models on active learning support and lower overall (paper, section 3.2).

### 1.3 Fit with the four tutor behaviours

- **Explain a concept from a given material: no.** No item supplies a material. The paper lists "introducing new concepts" among the tasks it omits (paper, section 5).
- **Ask practice questions: no.** The paper lists "generating practice problems" among the tasks it omits (paper, section 5). One rubric tag is "asking guiding questions," which applies inside a hint.
- **Respond to a wrong answer: yes.** Two of the three task types start from an incorrect or partial student solution.
- **Search for a missing idea: no.** The nearest thing is the rubric tag "identifying core misconceptions." That is a mistake about the question at hand, not an idea that a material assumes. The model also gets one reply, so no search over several exchanges is measured.
- The paper also states that its STEM focus "excludes humanities domains" (paper, section 5).

### 1.4 Licence

- The full data set card states no licence ([card](https://huggingface.co/datasets/ScaleAI/TutorBench/raw/main/README.md), [API](https://huggingface.co/api/datasets/ScaleAI/TutorBench)).
- The 30-item sample states CC BY-NC 4.0 ([sample card](https://huggingface.co/datasets/tutorbench/tutorbench/raw/main/README.md)). A second copy of the sample at `ScaleAI/TutorBench_sample` states the same licence.
- CC BY-NC 4.0 defines NonCommercial as "not primarily intended for or directed towards commercial advantage or monetary compensation" ([legal code](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en)). Whether a portfolio app meets that definition is the owner's judgement.
- The sample's licence does not extend to the full data set.

### 1.5 Whether a run today matches the published method

- The paper says the authors "will soon release the full dataset along with the evaluation code." The data set is out. This research found no official evaluation code and no judge prompt.
- The published benchmark judge, `claude-sonnet-4-20250514`, was retired from the Claude API on June 15, 2026 ([model deprecations](https://platform.claude.com/docs/en/about-claude/model-deprecations.md)). The pricing page lists it as retired, except on "Claude Models on Google Cloud (Google managed)" ([pricing](https://platform.claude.com/docs/en/about-claude/pricing.md)).
- This research did not check whether Claude Sonnet 4 is still usable through that Google platform.
- A run today needs a newly written judge prompt. It also uses 1,473 items, and the paper states 1,490. Its scores are not comparable with the leaderboard, even with the same judge model.

## 2. MathTutorBench

### 2.1 What it is

- MathTutorBench is a benchmark from ETH Zurich. The paper is [Macina and others (2025)](https://arxiv.org/abs/2502.18940), published at EMNLP 2025.
- All tasks are about mathematics tutoring. Most problems come from GSM8K, a set of word problems ([paper, HTML version](https://arxiv.org/html/2502.18940v2), section 4).
- The paper states the level in two ways: "middle school math content" in section 4.2 and "high school math tutoring" in its limitations.
- It has seven tasks in three groups (paper, section 4.1 and table 1):

| Group | Task | Items | Metric |
|---|---|---|---|
| Expertise | Problem solving | 1,319 | Accuracy |
| Expertise | Socratic questioning | 1,319 | BLEU |
| Student understanding | Solution correctness | 2,004 | F1 |
| Student understanding | Mistake location | 2,004 | Micro F1 |
| Student understanding | Mistake correction | 1,002 | Accuracy |
| Pedagogy | Scaffolding generation, and pedagogical instruction following | 1,150 each | Win rate |
| Pedagogy | The same two tasks on longer conversations ("hard") | 327 each | Win rate |

- The metric names come from the [project page](https://github.com/eth-lre/mathtutorbench/blob/main/index.html).
- In the pedagogy tasks, the model writes the next teacher message after a student's incorrect solution. The prompt limits it to two sentences ([task configs](https://github.com/eth-lre/mathtutorbench/tree/main/configs)).
- A small scoring model compares that message with the message a human teacher wrote. The win rate is the share of items where the model's message scores higher ([README](https://github.com/eth-lre/mathtutorbench/blob/main/README.md)).
- The scoring model is `eth-nlped/Qwen2.5-1.5B-pedagogical-rewardmodel`, with 1.5 billion parameters. It runs locally. The benchmark uses no LLM judge (README).
- Conversations have at most 10 turns (paper, limitations).

### 2.2 Published scores

Read from: the leaderboard in the [README](https://github.com/eth-lre/mathtutorbench/blob/main/README.md).

- The leaderboard lists 17 models. None is Haiku 5.5, Sonnet 5.5, or Opus 5.5.
- The row below is for Claude Sonnet 4.6. It is not a score for the three candidate models.

| Model | Problem solving | Socratic questioning | Solution correctness | Mistake location | Mistake correction | Scaffolding | Pedagogy IF | Scaffolding (hard) | Pedagogy IF (hard) |
|---|---|---|---|---|---|---|---|---|---|
| anthropic/claude-sonnet-4.6 | 0.91 | 0.32 | 0.80 | 0.55 | 0.79 | 0.49 | 0.85 | 0.53 | 0.80 |
| google/gemini-3.1-pro | 0.97 | 0.36 | 0.89 | 0.81 | 0.93 | 0.73 | 0.73 | 0.76 | 0.73 |
| GPT-4o | 0.90 | 0.48 | 0.67 | 0.37 | 0.84 | 0.50 | 0.82 | 0.46 | 0.70 |
| LearnLM-1.5-Pro | 0.94 | 0.32 | 0.75 | 0.57 | 0.74 | 0.64 | 0.68 | 0.66 | 0.67 |

- The README notes that all models ran with thinking disabled, except three Gemini models.

### 2.3 Fit with the four tutor behaviours

- **Explain a concept from a given material: no.** The input is a word problem and a conversation. No material is given.
- **Ask practice questions: partly.** The Socratic questioning task asks for step-by-step questions that lead to a problem's solution. These are not practice questions about a concept.
- **Respond to a wrong answer: yes.** Five of the seven tasks start from a student's solution or mistake.
- **Search for a missing idea: no.** The nearest task is mistake location, which finds the first wrong step in a solution. That is not an idea that a material assumes. The model also gets one reply.
- The paper states that its insights are limited "to multi-step math problems" (paper, limitations).

### 2.4 Licence

- The paper states: "We released the code and the dataset under CC-BY-4.0 license" (paper, ethics statement).
- The README carries a CC BY 4.0 badge. The repository has no licence file. The GitHub licence API returns "Not Found" for it.
- The scoring model's card states CC BY 4.0 ([API](https://huggingface.co/api/models/eth-nlped/Qwen2.5-1.5B-pedagogical-rewardmodel)).
- Licences of the data that the benchmark loads:
  - GSM8K: MIT ([API](https://huggingface.co/api/datasets/openai/gsm8k)).
  - MathDial: CC BY 4.0 ([API](https://huggingface.co/api/datasets/eth-nlped/mathdial)).
  - Bridge: the repository is MIT ([licence file](https://github.com/rosewang2008/bridge/blob/main/LICENSE)).
  - StepVerify: the card states no licence ([API](https://huggingface.co/api/datasets/eth-nlped/stepverify)).
- CC BY 4.0 grants the right to "reproduce and Share the Licensed Material, in whole or in part," with attribution ([legal code](https://creativecommons.org/licenses/by/4.0/legalcode.en)). It has no non-commercial condition.

## 3. Other candidates

Each benchmark below exists. Its primary page was fetched.

### 3.1 The Pedagogy Benchmark: has scores for the three models

- Paper: [Lelièvre and others (2025)](https://arxiv.org/abs/2506.18710). Leaderboard: [Fab AI](https://www.fab-ai.org/benchmarks?benchmark=CDPK).
- It is a set of multiple-choice questions from the Chilean Ministry of Education's exams for teachers. The paper states 920 questions on cross-domain pedagogical knowledge (CDPK).
- The leaderboard data shows 899 questions for each model and 283 models.
- Scores on CDPK, read from the leaderboard page data:

| Leaderboard entry | Accuracy (%) | Rank of 283 (computed here) |
|---|---|---|
| Claude Opus 5.5 (Medium) | 91.88 | 7 |
| Claude Opus 5.5 (High) | 91.77 | 10 |
| Claude Sonnet 5.5 (High) | 88.32 | 53 |
| Claude Sonnet 5.5 (Low) | 87.76 | 61 |
| Claude Sonnet 5.5 (Medium) | 87.54 | 70 |
| Claude Haiku 5.5 (High) | 85.87 | 94 |
| Claude Haiku 5.5 (Medium) | 85.21 | 102 |
| Claude Haiku 5.5 (Low) | 83.87 | 118 |

- The top entry scores 92.88%. The lowest scores 21.13%.
- The words in brackets are the leaderboard's labels. This file reads them as effort levels.
- **Fit: none of the four behaviours.** The model picks an answer about teaching. It does not explain, ask, or respond to a student.
- Licence: the data set card states MIT ([Hugging Face search API](https://huggingface.co/api/datasets?search=pedagogy-benchmark)).
- The paper warns that the difference between first and second place is under 1% and "may not be meaningful" (paper, section 5.1).

### 3.2 TeachArena: closest in shape, no scores for the three models

- Paper: [Chen and others (2026)](https://arxiv.org/abs/2605.14322), version 5. Data and code: [Hugging Face](https://huggingface.co/datasets/CinderD/TeachArena).
- It has 354 tasks in three parts. One part is 100 multi-turn tutoring tasks with a simulated student, across 13 disciplines.
- Each simulated student has a hidden profile with prior knowledge and a misconception. The tutor does not see the profile (paper, section 3).
- The paper states that the benchmark "remains weighted toward STEM" (paper, section 7).
- The tutoring score is 0.75 times pedagogical quality plus 0.25 times environment assertions. A panel of judge models scores the quality (data set card).
- Published scores are for other versions: Claude Opus 4.8 scores 0.773 on the tutoring part and 0.803 overall. Claude Opus 4.6 scores 0.763 and 0.791 (paper, section 4).
- Licence: CC BY 4.0, with a licence file (data set card).
- To run it, you need the tau2-bench harness, Qwen3-Max for the simulated student, and a panel of judge models (paper, section 3, and data set card).
- **Fit:** it measures responding to a student with a misconception over several turns. The pages read here do not show that the tutor receives a material.

### 3.3 TutorEval: uses a given chapter, single questions only

- Paper: [Chevalier and others (2024)](https://arxiv.org/abs/2402.11111). Code: [GitHub](https://github.com/princeton-nlp/LM-Science-Tutor).
- It has 834 questions that experts wrote about 202 textbook chapters. The model gets the chapter and one question (paper, section 3.1).
- Subjects: mathematics, computer science, physics, life sciences, and environmental science.
- The benchmark judge is GPT-4. It scores presentation and correctness against key points that experts wrote.
- The leaderboard in the README has no Claude model. GPT-4 leads at 85.2.
- **Fit:** it covers answering from a given chapter. It does not cover practice questions, wrong answers, or a missing idea.
- Licence: neither the repository nor the data set card states one.

### 3.4 EducationQ: measures a simulated student's gain

- Paper: [Shi and others (2025)](https://arxiv.org/abs/2504.14928). Code: [GitHub](https://github.com/SunriserFuture/EducationQ).
- It has 1,498 multiple-choice questions from MMLU-Pro and GPQA, across 13 disciplines.
- The teacher model sees a question, the simulated student's answer, and whether it is correct. They exchange five rounds. The student then retakes the question (paper, sections 4.6 and 4.7).
- The score is the student's gain in accuracy. The student model is Llama 3.1 70B.
- The only Claude score found is for Claude 3.5 Sonnet, a different version.
- **Fit:** it covers asking questions and responding to a wrong answer. It gives no material, and the teacher works on one test question, not a concept.
- Licence: the repository has no licence file.

### 3.5 The TutorBench inside DeepTutor: a different benchmark with the same name

- Paper: [Zhao and others (2026)](https://arxiv.org/abs/2604.26962). Code: [GitHub](https://github.com/HKUDS/DeepTutor), Apache-2.0.
- This TutorBench is not Scale AI's TutorBench.
- It has 270 tasks from 90 student profiles and 30 knowledge bases. The knowledge bases come from OpenStax textbooks and research papers (paper, experiment setup and appendix C.1).
- A simulated student talks with a tutor system. A benchmark judge, Claude Sonnet 4.6, scores the transcript.
- It compares tutor systems that all use one Gemini model. It publishes no comparison between Claude models.
- **Fit:** the shape is close to Suro: a given knowledge base, a simulated student with a profile, and several turns. It answers a different question from the owner's.

### 3.6 Others, one line each

| Benchmark | What it measures | Why it does not fit |
|---|---|---|
| [MRBench](https://arxiv.org/abs/2412.09416) | 192 mathematics conversations and 1,596 tutor replies with human labels on eight dimensions | Mathematics only. It is a set of labelled replies, not a test to run on a new model. |
| [BEA 2025 shared task](https://sig-edu.org/sharedtask/2025) | Systems that classify the quality of tutor replies in mathematics conversations | It scores classifiers of replies, not tutors. Mathematics only. |
| [SocraticLM](https://github.com/Ljyustc/SocraticLM) | A data set and a fine-tuned model for Socratic mathematics teaching | Mathematics only. The data licence is CC BY-NC 4.0. |
| [KMP-Bench](https://arxiv.org/abs/2603.02775) | Mathematics tutoring for grades K to 8 | Mathematics only. Children. |
| [SafeTutors](https://arxiv.org/abs/2603.17373) | Harmful tutoring patterns in mathematics, physics, and chemistry | Measures harm, not teaching quality. Its Claude entry is Claude Sonnet 4.5. |
| [TutorCaseBench](https://arxiv.org/abs/2610.30828) | Replies to students with challenging behaviour, 923 conversations | Measures behaviour support, not teaching from a material. Its Claude entries are Claude Opus 4.7 and Claude Haiku 4.5. |
| [TutorGym](https://arxiv.org/abs/2505.01563) | Hints and step feedback inside existing tutoring systems | Fixed problem sets inside those systems. |
| [EduBench](https://arxiv.org/abs/2505.16160) | Nine education scenarios with synthetic data | Broad education tasks, not one-to-one tutoring from a material. |
| [EduEVAL-DB](https://arxiv.org/abs/2602.15531) | 854 explanations with risk labels | A data set for training evaluators. |
| [LearnLM arena](https://arxiv.org/abs/2505.24477) | Human experts compared four models in role-play | Human raters, not a data set to run. Its Claude entry is Claude 3.7 Sonnet. |

## 4. What "teaches well enough" means in each benchmark's terms

No benchmark here fits all four behaviours. This section states the terms for the parts that each one does measure.

### 4.1 MathTutorBench

- The metric closest to tutoring is the win rate on the four pedagogy tasks. The scale is 0 to 1.
- A win rate of 0.50 means the scoring model prefers the model's message as often as the human teacher's message.
- Published win rates on scaffolding generation run from 0.06 to 0.73. Claude Sonnet 4.6 has 0.49. Gemini 3.1 Pro has the highest, 0.73.
- Published win rates on pedagogical instruction following run from 0.07 to 0.85. Claude Sonnet 4.6 has the highest, 0.85.
- Mistake location is the nearest metric to diagnosis. Published micro F1 runs from 0.29 to 0.81.
- The benchmark gives no single total. A pass line needs a choice of tasks.
- The scoring model prefers an expert teacher's message over a novice teacher's message with accuracy of 0.84 on a separate test set (paper, section 6). Read small differences in win rate with care.

### 4.2 TutorBench

- The metric is the mean weighted share of rubric criteria passed, from 0% to 100%.
- Published scores run from 36.12% to 68.55%. Claude entries run from 45.46% to 53.68%.
- The leaderboard gives an interval of about ±1 point for each score. Differences under about 2 points are within the intervals.
- The items were filtered to be hard for 2025 models, so a low score is the normal case.
- A self-run number uses a different judge model, so these published values are not a scale for it.

### 4.3 The Pedagogy Benchmark

- The metric is accuracy on multiple-choice questions, from 0% to 100%.
- All three candidate models score between 83.87% and 91.88%.
- The paper estimates a human baseline. This research did not read that section, so the value is not reported here.
- This benchmark can show that a model knows teaching principles. It cannot show that the model teaches well.

## 5. Cost arithmetic

Every figure in this section is an estimate. No API call was made and no benchmark was run.

### 5.1 Prices used

Read from: [Anthropic pricing page](https://platform.claude.com/docs/en/about-claude/pricing.md). Prices are in US dollars for each million tokens (MTok).

| Model | Input | Output |
|---|---|---|
| Claude Haiku 5.5 (prompts up to 100,000 tokens) | $0.10 | $0.50 |
| Claude Sonnet 5.5 | $2 | $10 |
| Claude Opus 5.5 | $4 | $20 |
| Claude Sonnet 4.6 (stand-in benchmark judge) | $3 | $15 |

- The Batch API gives a 50% discount on input and output tokens (same page). The estimates below do not apply it.
- Claude 4.7 and later models produce about 30% more tokens for the same text than earlier models (same page).
- On earlier models, a token is about 3.5 English characters ([glossary](https://platform.claude.com/docs/en/about-claude/glossary.md)).
- Thinking tokens are billed as output tokens ([thinking](https://platform.claude.com/docs/en/build-with-claude/thinking.md)).

### 5.2 Thinking settings change the cost and the comparison

Read from: [thinking documentation](https://platform.claude.com/docs/en/build-with-claude/thinking.md).

- Thinking is on by default on all three models.
- Claude Opus 5.5 rejects a request to turn thinking off.
- Claude Sonnet 5.5 rejects `disabled`. Its lowest setting is `between_tools`.
- Claude Haiku 5.5 accepts `disabled` at effort `high` or below.
- The MathTutorBench leaderboard ran its Claude entry with thinking disabled. A run of Opus 5.5 cannot match that setting.

### 5.3 MathTutorBench

**Size.** One model call for each item, one turn each:

1,319 + 1,319 + 2,004 + 2,004 + 1,002 + (2 × 1,150) + (2 × 327) = 10,602 calls for each model.

**Input.** Characters for each call are the prompt template plus the mean field lengths. Template sizes come from the [task configs](https://github.com/eth-lre/mathtutorbench/tree/main/configs). Field lengths come from the repository's two data files and the Hugging Face statistics for [GSM8K](https://datasets-server.huggingface.co/statistics?dataset=openai/gsm8k&config=main&split=test) and [StepVerify](https://datasets-server.huggingface.co/statistics?dataset=eth-nlped/stepverify&config=default&split=train).

| Task | Characters for each call | Calls | Total characters |
|---|---|---|---|
| Problem solving | 1,040 | 1,319 | 1,371,760 |
| Socratic questioning | 720 | 1,319 | 949,680 |
| Solution correctness | 2,044 | 2,004 | 4,096,176 |
| Mistake location | 1,895 | 2,004 | 3,797,580 |
| Mistake correction | 1,634 | 1,002 | 1,637,268 |
| Scaffolding generation | 1,080 | 1,150 | 1,242,000 |
| Pedagogical instruction following | 1,360 | 1,150 | 1,564,000 |
| Scaffolding generation (hard) | 1,531 | 327 | 500,637 |
| Pedagogical instruction following (hard) | 1,811 | 327 | 592,197 |
| **Total** | | 10,602 | 15,751,298 |

- 15.75 million characters ÷ 3.5 = 4.50 MTok on earlier models.
- 4.50 × 1.3 = 5.85 MTok input on each of the three models.

**Output.** These reply lengths are assumptions, in tokens on earlier models: 150 for problem solving, 60 for Socratic questioning, 5 for the two classification tasks, 200 for mistake correction, and 50 for each two-sentence teacher message.

- (1,319 × 150) + (1,319 × 60) + (4,008 × 5) + (1,002 × 200) + (2,954 × 50) = 644,720 tokens.
- 0.645 × 1.3 = 0.84 MTok output on each of the three models, with no thinking.

**Low estimate, no thinking tokens.**

| Model | Input | Output | Total |
|---|---|---|---|
| Haiku 5.5 | 5.85 × $0.10 = $0.59 | 0.84 × $0.50 = $0.42 | $1.00 |
| Sonnet 5.5 | 5.85 × $2 = $11.70 | 0.84 × $10 = $8.39 | $20.09 |
| Opus 5.5 | 5.85 × $4 = $23.40 | 0.84 × $20 = $16.78 | $40.18 |
| **All three** | | | **about $61** |

**High estimate, thinking triples the output tokens.** The factor of three is an assumption. No page read here states how many thinking tokens these tasks use.

- Haiku 5.5: $0.59 + (3 × $0.42) = $1.84.
- Sonnet 5.5: $11.70 + (3 × $8.39) = $36.86.
- Opus 5.5: $23.40 + (3 × $16.78) = $73.72.
- All three: about $112.

**Check against the benchmark's own figure.** The README states about $35 for a full run of a non-reasoning model such as Claude Sonnet 4.6 through OpenRouter.

- The method above gives (4.50 × $3) + (0.645 × $15) = $23.20 for Claude Sonnet 4.6. That is the same order and about one third lower. The assumed reply lengths are probably short.
- Scaling the README's $35 by price and by 1.3 for the tokenizer gives: Haiku 5.5 $1.52, Sonnet 5.5 $30.33, Opus 5.5 $60.67. The total is about $92.
- The README also states $100 to $200 for one reasoning model. It does not name the model or its price.

**Result.** About $60 to $115 for the three models. The run also needs the 1.5 billion parameter scoring model on a local machine. The README states under 10 minutes on a single GPU. No API price applies to that step.

### 5.4 TutorBench

**Size.** 1,473 items in the full data set, one model reply each. So 1,473 tutor calls for each model.

**Tutor input, text.** Mean characters for each item, from the [Hugging Face statistics](https://datasets-server.huggingface.co/statistics?dataset=ScaleAI/TutorBench&config=default&split=train): question 358, initial explanation 447, follow-up or student work 338. The system prompt adds about 200 (paper, appendix A.6).

- (358 + 447 + 338 + 200) ÷ 3.5 × 1.3 = 499 tokens for each item.
- 1,473 × 499 = 0.74 MTok.

**Tutor input, images.** 811 of the 1,473 items have an image. The mean image width is 1,385 pixels. The statistics report widths only, so heights are assumptions.

- An image costs ⌈width ÷ 28⌉ × ⌈height ÷ 28⌉ tokens, up to 4,784 on Claude 4.7 and later models ([vision documentation](https://platform.claude.com/docs/en/build-with-claude/vision.md)).
- Low: a 1,385 × 1,039 image costs 50 × 38 = 1,900 tokens. 811 × 1,900 = 1.54 MTok.
- High: every image at the 4,784 cap. 811 × 4,784 = 3.88 MTok.
- Tutor input for each model: 2.28 MTok (low) to 4.61 MTok (high).

**Tutor output.** Assumptions: 500 tokens for each reply (low), or 1,500 reply tokens plus 1,500 thinking tokens (high).

- Low: 1,473 × 500 = 0.74 MTok. High: 1,473 × 3,000 = 4.42 MTok.

| Model | Low | High |
|---|---|---|
| Haiku 5.5 | (2.28 × $0.10) + (0.74 × $0.50) = $0.60 | (4.61 × $0.10) + (4.42 × $0.50) = $2.67 |
| Sonnet 5.5 | (2.28 × $2) + (0.74 × $10) = $11.92 | (4.61 × $2) + (4.42 × $10) = $53.42 |
| Opus 5.5 | (2.28 × $4) + (0.74 × $20) = $23.83 | (4.61 × $4) + (4.42 × $20) = $106.84 |
| **All three, tutor calls** | **about $36** | **about $163** |

**Benchmark judge.** An LLM judge is required. The published judge, Claude Sonnet 4, is retired on the Claude API. As a stand-in, the estimate uses Claude Sonnet 4.6 at $3 and $15, the same list prices as Claude Sonnet 4.

The paper does not say whether the judge gets one call for each item or one call for each criterion. Both cases are shown.

- Shared inputs, in tokens on earlier models: conversation 384, rubric 1,107 for each item (3,876 characters ÷ 3.5), one criterion 108, instructions 300 (assumed), model reply 500 to 1,500.
- High cases add the image for 55% of items at up to 1,568 tokens, the cap on earlier models. That is 863 tokens on average.

Case A, one judge call for each item:

- Low input: 1,473 × (384 + 500 + 1,107 + 300) = 3.37 MTok. High input: 1,473 × (384 + 1,500 + 1,107 + 300 + 863) = 6.12 MTok.
- Output: 1,473 × 310 = 0.46 MTok, at about 30 tokens for each of 10 criteria (assumed).
- Cost for each tested model: (3.37 × $3) + (0.46 × $15) = $17.00 (low) to (6.12 × $3) + (0.46 × $15) = $25.20 (high).
- Three tested models: about $51 to $76.

Case B, one judge call for each criterion:

- Calls: 15,220 for each tested model, the paper's count of criteria.
- Low input: 15,220 × (384 + 500 + 108 + 300) = 19.67 MTok. High input: 15,220 × (384 + 1,500 + 108 + 300 + 863) = 48.01 MTok.
- Output: 15,220 × 50 = 0.76 MTok.
- Cost for each tested model: (19.67 × $3) + (0.76 × $15) = $70.40 (low) to (48.01 × $3) + (0.76 × $15) = $155.50 (high).
- Three tested models: about $211 to $466.

**Result.**

- Lowest: $36 tutor calls + $51 judge calls = about $87.
- Highest: $163 tutor calls + $466 judge calls = about $629.
- So about $90 to $630 for the three models. The benchmark judge is the largest part in most cases.

### 5.5 What would narrow the estimates

- Count tokens with the token counting endpoint on a sample of items. Token counting is "free to use" ([documentation](https://platform.claude.com/docs/en/build-with-claude/token-counting.md)). This research made no API call.
- Run each benchmark's debug subset first. MathTutorBench has a `--debug` flag for this (README).

## Not verified

- **Whether official TutorBench evaluation code exists.** The paper promises it. A search of the `scaleapi` GitHub organization for "tutor" returned no repository. The fetched pages of the Scale blog post and the leaderboard contain no link to one. It may exist at a place this research did not check.
- **The licence of the full TutorBench data set.** The card states none. This file does not judge whether a private run is permitted. Scale AI can answer that.
- **Whether Claude Sonnet 4 can still be called through "Claude Models on Google Cloud (Google managed)".** The pricing page names that exception. This research did not check access or price there.
- **Why the full TutorBench data set has 1,473 items and the paper states 1,490.** No page explains the difference.
- **How the TutorBench judge is called.** The judge prompt, the call for each item or each criterion, and whether the judge sees the image are not published. Section 5.4 shows both cases for that reason.
- **Whether the MathTutorBench harness runs against the three models without changes.** The harness calls an OpenAI-type API and sets `temperature` to 0.0 by default (README). Anthropic documents an OpenAI SDK compatibility layer "primarily intended to test and compare model capabilities" ([documentation](https://platform.claude.com/docs/en/api/openai-sdk.md)). This research did not test the two together.
- **The licence of StepVerify.** Its Hugging Face card states none. The paper says the benchmark's CC BY 4.0 licence "follows the licences of all the datasets" it uses. This research did not find a separate licence statement for StepVerify.
- **The licence terms of the Bridge data, as distinct from the Bridge repository.** Only the repository's MIT licence file was checked.
- **The level of the TutorBench leaderboard intervals.** The leaderboard and the paper give an interval for each score. Neither page read here states its confidence level.
- **Thinking token counts.** No page states how many thinking tokens the three models spend on these tasks. The factor of three in section 5.3 and the 1,500 tokens in section 5.4 are assumptions.
- **Reply lengths.** All output token counts are assumptions. The check in section 5.3 suggests that they are low.
- **Image heights in TutorBench.** The statistics report widths only.
- **The meaning of "(High)", "(Medium)", and "(Low)" on the Pedagogy Benchmark leaderboard.** This file reads them as effort levels. The page was not checked for a definition.
- **Whether the Pedagogy Benchmark's 899 questions are a subset of the paper's 920.** The leaderboard data shows 899 for each model. No explanation was found.
- **The human baseline on the Pedagogy Benchmark.** The paper has a section on it. This research did not read that section.
- **Whether TeachArena gives the tutor a material.** The paper calls the tasks "source-grounded." The sections read here describe how the authors built the tasks, not what the tutor receives.
- **The cost to run TeachArena.** It needs Qwen3-Max and a panel of judge models. Their identities and prices were not checked.
- **Where the DeepTutor benchmark data is published.** A search of the repository's file names for "bench" found only other evaluation code.
- **The level of the TutorEval textbook chapters.** The paper says they come from libretexts.org. It does not state a grade level in the sections read.
- **Scores for the three models in pages read only as abstracts.** The full pages of both named benchmarks, the Pedagogy Benchmark, TeachArena, TutorCaseBench, SafeTutors, TutorEval, EducationQ, DeepTutor, EduBench, and EduEVAL-DB were searched for the three models. MRBench, KMP-Bench, TutorGym, and the LearnLM arena were read as abstracts only.
- **Search coverage.** The list in section 3 comes from two web searches and the papers' own related-work sections. Another benchmark may exist.

## References

- Anthropic. Pricing. https://platform.claude.com/docs/en/about-claude/pricing.md
- Anthropic. Model deprecations. https://platform.claude.com/docs/en/about-claude/model-deprecations.md
- Anthropic. Models overview. https://platform.claude.com/docs/en/about-claude/models/overview.md
- Anthropic. Thinking. https://platform.claude.com/docs/en/build-with-claude/thinking.md
- Anthropic. Effort. https://platform.claude.com/docs/en/build-with-claude/effort.md
- Anthropic. Vision. https://platform.claude.com/docs/en/build-with-claude/vision.md
- Anthropic. Glossary. https://platform.claude.com/docs/en/about-claude/glossary.md
- Anthropic. OpenAI SDK compatibility. https://platform.claude.com/docs/en/api/openai-sdk.md
- Anthropic. Token counting. https://platform.claude.com/docs/en/build-with-claude/token-counting.md
- BEA 2025 shared task: Pedagogical ability assessment of AI-powered tutors. https://sig-edu.org/sharedtask/2025
- Chen, Z., Liu, P., Sheng, R., and others (2026). Are agents ready to teach? A multi-stage benchmark for real-world teaching workflows. https://arxiv.org/abs/2605.14322
- Chevalier, A., Geng, J., Wettig, A., and others (2024). Language models as science tutors. https://arxiv.org/abs/2402.11111
- Creative Commons. Attribution 4.0 International, legal code. https://creativecommons.org/licenses/by/4.0/legalcode.en
- Creative Commons. Attribution-NonCommercial 4.0 International, legal code. https://creativecommons.org/licenses/by-nc/4.0/legalcode.en
- Fab AI. Pedagogy Benchmark leaderboard. https://www.fab-ai.org/benchmarks?benchmark=CDPK
- Hazra, R., Ghuku, B., Marchenko, I., and others (2026). SafeTutors: Benchmarking pedagogical safety in AI tutoring systems. https://arxiv.org/abs/2603.17373
- Hugging Face. Dataset viewer statistics. https://huggingface.co/docs/dataset-viewer/statistics.md
- Irigoyen, J., Daza, R., Morales, A., and others (2026). EduEVAL-DB: A role-based dataset for pedagogical risk evaluation in educational explanations. https://arxiv.org/abs/2602.15531
- LearnLM Team (2025). Evaluating Gemini in an arena for learning. https://arxiv.org/abs/2505.24477
- Lelièvre, M., Waldock, A., Liu, M., and others (2025). Benchmarking the pedagogical knowledge of large language models. https://arxiv.org/abs/2506.18710
- Liu, J., and others (2024). SocraticLM: Exploring Socratic personalized teaching with large language models. Repository: https://github.com/Ljyustc/SocraticLM
- Macina, J., Daheim, N., Hakimi, I., Kapur, M., Gurevych, I., and Sachan, M. (2025). MathTutorBench: A benchmark for measuring open-ended pedagogical capabilities of LLM tutors. https://arxiv.org/abs/2502.18940. Repository: https://github.com/eth-lre/mathtutorbench
- Maurya, K. K., Srivatsa, K. A., Petukhova, K., and others (2024). Unifying AI tutor evaluation: An evaluation taxonomy for pedagogical ability assessment of LLM-powered AI tutors. https://arxiv.org/abs/2412.09416
- Park, Y. S., Park, C., Kim, T. S., and others (2026). TutorCaseBench: A case-grounded benchmark for evaluating LLM tutors in supporting students with challenging behaviors. https://arxiv.org/abs/2610.30828
- Scale AI. TutorBench leaderboard. https://labs.scale.com/leaderboard/tutorbench
- Scale AI. TutorBench: Grading the next generation of AI tutors (blog post). https://scale.com/blog/tutorbench
- Scale AI. TutorBench data set. https://huggingface.co/datasets/ScaleAI/TutorBench. Sample: https://huggingface.co/datasets/tutorbench/tutorbench
- Shi, W., Ren, H., Pan, J., and others (2026). From solver to tutor: Evaluating the pedagogical intelligence of LLMs with KMP-Bench. https://arxiv.org/abs/2603.02775
- Shi, Y., Liang, R., Xu, Y., and others (2025). EducationQ: Evaluating LLMs' teaching capabilities through multi-agent dialogue framework. https://arxiv.org/abs/2504.14928
- Srinivasa, R. S., Che, Z., Zhang, C. B. C., Mares, D., and others (2025). TutorBench: A benchmark to assess tutoring capabilities of large language models. https://arxiv.org/abs/2510.02663
- Weitekamp, D., Siddiqui, M. N., and MacLellan, C. J. (2025). TutorGym: A testbed for evaluating AI agents as tutors and students. https://arxiv.org/abs/2505.01563
- Xu, B., Bai, Y., Sun, H., and others (2025). EduBench: A comprehensive benchmarking dataset for evaluating large language models in diverse educational scenarios. https://arxiv.org/abs/2505.16160
- Zhao, B., Zhang, J., Ren, X., and others (2026). DeepTutor: Towards agentic personalized tutoring. https://arxiv.org/abs/2604.26962
