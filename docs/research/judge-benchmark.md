# Public datasets for a test of the mastery judge

Research date: 2026-12-01. Every download check in this file ran on that date.

This file extends the shortlist in issue 23. It does not repeat that shortlist. It fills the "Not verified" gaps and adds new candidates.

## Short answer

No public dataset meets all four points. Point 3 is the gap. No set with adult learners and usable labels also ships the lesson or text that the answers are about.

The recommended pair is RiceChem and the English part of SAF.

- **RiceChem** is the closest fit for points 1 and 2. College students wrote answers of about 120 words. Teaching assistants marked each answer TRUE or FALSE against each rubric item. Each of the four questions has at least one error item. An error item separates "wrong" from "incomplete", but only for the errors that the rubric names.
- **SAF (English)** is the closest fit for point 4, and a good fit for point 1. University students wrote answers of about 82 tokens. The licence is clear, and the download is open.

What each one lacks:

- RiceChem has no source text, no stated licence, and no published agreement between graders. The authors' own repo gives the data only through a request form. The open copy is a third-party copy on Hugging Face, and no permission statement for it was found. The request form is the only route that the authors approve.
- SAF has no source text. Its "partially correct" label comes from a score, so it mixes "a part is missing" with "a part is wrong".

The third candidate is I-STUDIO: college students, a rubric, a short scenario per question, and an open download. Its answers are short, with a median of 35 tokens.

SemEval-2013 Beetle stays useful as a small extra check on the labels. It is the only set with an open, working download where people labelled "incomplete" and "contradictory" as separate classes. Its learners were undergraduates, which the earlier shortlist did not know. Its answers are still about ten words long, so it ranks below I-STUDIO.

CLASSE is the only open set with a real source text. Use it only for a side test, because its scores are continuous.

No public set labels answers against a mastery criterion. In every set, the mapping to Move on, Probe, and Reteach is a rule that you write. It is not a human verdict.

## Comparison table

The four points are: (1) adult learners and answers longer than one sentence, (2) labels against a rubric that separate incomplete from wrong, (3) a source text with the data, (4) a clear licence and a download that works.

| Candidate | 1. Learners and length | 2. Labels | 3. Source text | 4. Licence and download | Overall |
|-----------|------------------------|-----------|----------------|-------------------------|---------|
| RiceChem | Yes. College chemistry, mean 120 words | Yes. TRUE or FALSE per rubric item, with error items | No. Question text only | Partly. Open third-party copy, no licence and no permission statement. Authors use a request form | Best for 1 and 2 |
| SAF, English | Yes. University, mean 82 tokens | Partly. Score from 0 to 1, a 3-way label, and written feedback | No. Question and reference answer only | Yes. MIT on GitHub, CC BY 4.0 on Hugging Face | Best for 4 |
| I-STUDIO | Partly. College, median 35 tokens | Partly. 3-way label from a detailed rubric | Partly. A short scenario per question, not a lesson | Mostly. Open zip, "public for research purposes", no formal licence | Third |
| DT-Grade | Partly. College juniors, one or two sentences | Yes. Correct, correct but incomplete, contradictory, incorrect | Partly. Problem description and tutor question | No. Authors' link is dead. One unlicensed third-party copy | Best labels, weak access |
| SemEval-2013 Beetle | Partly. Undergraduates, about 10 words | Yes. 5-way, with incomplete and contradictory | No. Lesson slides are not in the data | Mostly. Open third-party copy tagged CC BY 4.0 | Small extra check |
| CLASSE (CommonLit) | Partly. Grades 3 to 12, about 6,858 summaries from grades 9 to 12, mean about 75 words | No. Two continuous scores, content and wording | Yes. Full source text for each prompt | Yes. MIT on GitHub | Only set with real source text |
| OS dataset | Yes. Undergraduates, multi-sentence | Partly. Total score from three graders, criteria with points | Partly. Tutorial code files | No licence. Open on GitHub | Small, about 240 answers |
| Mohler | Partly. Undergraduates, mean 18 words | No. Score from 0 to 5 only | No | Open third-party copy tagged CC BY 4.0 | Old and short |
| ASAP-SAS | No. School grades 7, 8, and 10 | No. Score from 0 to 3 with a rubric | Some prompts | Licence not verified. The Kaggle page did not load. An open third-party copy exists | Rejected |
| EngSAF | Yes. University exams | Partly. 3-way from marks | No | No. Request form, redistribution prohibited | Rejected on access |
| SemEval-2013 SciEntsBank | No. Grades 3 to 6 | Yes. 5-way | No | Open copy | Rejected on learners |

## RiceChem

- Paper: [Automated Long Answer Grading with RiceChem Dataset](https://arxiv.org/abs/2404.14316), Sonkar and others, AIED 2024.
- Authors' repo: [luffycodes/Automated-Long-Answer-Grading](https://github.com/luffycodes/Automated-Long-Answer-Grading). It holds code only. The README says to fill in a Google form to request the data. The repo has no licence file.
- Open copy: [nlpatunt/D_Rice_Chem](https://huggingface.co/datasets/nlpatunt/D_Rice_Chem) on Hugging Face, from the authors of the [S-GRADES benchmark](https://arxiv.org/abs/2603.10233).

Facts from the paper:

- Size: 1,264 answers to 4 exam questions, with 27 rubric items. That gives 8,392 answer and rubric-item pairs, 4,880 TRUE and 3,512 FALSE.
- Learners: students in a college-level chemistry course at Rice University.
- Length: an average of 120 words. The paper gives 13 words for SciEntsBank, 10 for Beetle, and 18 for the Mohler set.
- Labels: "Multiple teaching assistants graded the student responses against individual rubric items by assigning a TRUE or FALSE label."
- Agreement between graders: not published.
- Language: English. Subject: general chemistry.
- Published model result: GPT-4 reached 70.9% accuracy and an F1 score of 0.689 on the rubric-item task. That was the best of the models tested.

Facts from the open copy, checked from the first rows of `Q1/train.csv` and `Q3/train.csv`:

- The copy is not gated. It has no licence tag. It was created on 2025-08-18 and has about 100 downloads.
- Each row holds the question text, the answer, a total score, and one TRUE or FALSE column per rubric item.
- Every question has error items. The column headers of all four train files were read.
  - Question 1: `incorrect`, `Core charge calculation error`, and `partially explains relationship between potential energy and ionization energy`.
  - Question 2: `Incorrect statement included`, `Incorrect`, `Blank`, and one item that starts with `PARTIALLY explains`.
  - Question 3: `Correct response` and `Incorrect/Blank response`.
  - Question 4: `incorrect/misleading statement` and `incorrect/missing answer`.
- The README says the labels are removed from the test split. The S-GRADES table gives 254 test answers. That leaves about 1,000 labelled answers in the train and validation splits. This count is an estimate.
- No permission statement for this copy was found. The S-GRADES paper says it got creator permission for datasets "that are not currently publicly hosted online". Its table marks RiceChem as public, so that sentence does not cover RiceChem. The dataset card has no permission line.

Mapping to verdicts:

1. For each question, write the mastery criterion from the rubric items that carry the core idea.
2. Give Move on when every core item is TRUE and no error item is TRUE.
3. Give Probe when a core item is FALSE and no error item is TRUE.
4. Give Reteach when an error item is TRUE, or when almost no item is TRUE.

Weaknesses:

- No lesson or textbook passage. The judge gets the question and the rubric only.
- One subject and four questions. A result here is narrow.
- No stated licence. The authors gate the data behind a form. The open copy states no permission. To be safe, send the authors' form, which the owner must do.
- Move on is clear from the labels. Probe against Reteach is clear only when an error item is TRUE.
- A FALSE on a "correct" item does not say why. The answer can be silent or wrong. Only the explicit error items settle that.
- Some answers hold LaTeX markup and encoding damage from the learning platform.

Training-data exposure: low. This is an estimate. The authors never posted the data openly, and the open copy is recent and little used.

## SAF, English part

- Paper: [Your Answer is Incorrect... Would you like to know why? Introducing a Bilingual Short Answer Feedback Dataset](https://aclanthology.org/2022.acl-long.587), Filighera and others, ACL 2022.
- Repo: [SebOchs/SAF](https://github.com/SebOchs/SAF), MIT licence. The paper says: "Our code, scoring rubrics and dataset are available at https://github.com/SebOchs/SAF under an MIT license".
- Hugging Face: [Short-Answer-Feedback/saf_communication_networks_english](https://huggingface.co/datasets/Short-Answer-Feedback/saf_communication_networks_english), from an organisation named Short-Answer-Feedback, tagged CC BY 4.0, not gated. The link between that organisation and the authors was not checked.

Facts:

- Size: 2,981 rows in the English set on Hugging Face. The splits are 1,700 train, 427 validation, 375 unseen answers, and 479 unseen questions. The paper counts 22 English questions. The dataset card counts 31.
- Learners: university students in a communication networks course. The questions cover "college-level communication network topics".
- Length: 0 to 589 tokens, with an average of 82.2 and a median of 68.
- Labels: a score from 0 to 1, a written feedback text, and a label. The label is automatic: Incorrect for score 0, Correct for score 1, and Partially Correct for every score between.
- Rubric: each question has a scoring rubric, which the annotators refined together.
- Agreement: on the English data, two annotators agreed on 89.46% of cases, with Krippendorff's alpha of 0.91 (N = 2,112).
- Published model result: the paper reports T5 baselines only. A zero-shot result for a current model was not found.

Mapping to verdicts:

- Correct maps to Move on. Incorrect maps to Reteach.
- Partially Correct does not map cleanly. Read the feedback text to split it. "The definition is missing" points to Probe. "The first challenge stated is not a challenge specific to mobile routing" points to Reteach.
- That split is a manual pass by a person. Plan for it before you count Probe and Reteach results.

Weaknesses:

- No lecture text. Each row has the question and a reference answer.
- The paper says the English questions "were answered in groups of up to three students in voluntary quizzes". An answer is not always one learner's work.
- Many questions ask for a list ("name and describe two challenges"). That is recall more than explanation.
- The data has been public since 2022. Models have probably seen it. This is an estimate.

## I-STUDIO

- Data: [Penn State Data Commons folder](https://www.datacommons.psu.edu/download/engineering/li-et-al-i-studio-a-reliable-statistical-automatic-short-answer-assessment-dataset-2023/). The folder lists a 1.1 MB zip and a [readme](https://www.datacommons.psu.edu/download/engineering/li-et-al-i-studio-a-reliable-statistical-automatic-short-answer-assessment-dataset-2023/readme.txt). The folder and the readme loaded without a login. A request for the first two bytes of the zip succeeded. The zip itself was not downloaded.
- Papers: [Answer-state Recurrent Relational Network (AsRRN)](https://aclanthology.org/2023.findings-emnlp.254), Li and others, Findings of EMNLP 2023. [Foundations for AI-Assisted Formative Assessment Feedback](https://par.nsf.gov/servlets/purl/10335034), Lloyd and others, 2022.

Facts:

- Size: 5,018 train, 627 validation, and 627 test answers, after answers longer than 125 tokens were removed.
- Learners: 1,935 college students with an introductory statistics background, "from colleges across the USA and elsewhere".
- Content: three scenarios, each with two questions about statistical reasoning. `question_info.csv` holds the scenario text, the question, and 12 reference answers per question.
- Length: a mean of 42 tokens and a median of 35, by BERT tokens, from [a later paper by the same group](https://arxiv.org/abs/2504.03877).
- Labels: incorrect, partially correct, or correct, from a detailed rubric. The zip includes a rubric excerpt as a PDF.
- Agreement: rater pairs reached a quadratic weighted kappa above 0.79, and Fleiss' kappa was 0.70, on the items that several raters scored. The test split holds those items. One investigator labelled the rest.
- Access terms: the readme says the review board "confirmed that the data can now be made public for research purposes in this de-identified form". There is no formal licence.
- Published model result: the AsRRN paper compares GPT-3.5 with and without rubrics. The later paper tests models with concept-based rubrics. The exact figures were not extracted reliably from the PDF tables.

Mapping: correct to Move on, incorrect to Reteach, and partially correct split by hand with the rubric.

Weaknesses: the answers are short. The scenario is a problem statement, not a lesson. "Partially correct" has the same problem as in SAF. There are only six questions.

Training-data exposure: low. This is an estimate. The data sits in a zip on a university server.

## DT-Grade

- Paper: [DT-Grade](https://aclanthology.org/W16-0520), Banjade and others, BEA 2016.
- Authors' link: `http://language.memphis.edu/dt-grade`. The connection timed out. The link was also dead on 2026-11-30.
- Third-party copy: [SebasEliens/DTGrade-ASAG](https://github.com/SebasEliens/DTGrade-ASAG) holds `data/grade_data.xml` (1.3 MB). The repo has no licence. The first records match the paper's format.

Facts from the paper:

- Size: 900 answers, from "40 junior level college students" who solved conceptual physics problems with the DeepTutor system.
- Labels: correct (365), correct but incomplete (209), contradictory (84), and incorrect (242). Each record also has the problem description, the tutor question, reference answers, and an annotator comment.
- Agreement: Cohen's kappa of 0.891 for the correctness label.
- Annotators judged against the reference answers and "were explicitly told not to use their own science knowledge to fill-in the missing parts".

Mapping: correct to Move on, correct but incomplete to Probe, contradictory and incorrect to Reteach. This is the cleanest mapping of any set.

Weaknesses: no licence from the authors and no working official download. The answers are one or two sentences. About 25% need the dialogue context.

Language: English. Published results for a current model: not checked. Training-data exposure: medium, as an estimate. The set is from 2016, but few copies exist.

## SemEval-2013 Beetle (update to the earlier shortlist)

- The learner level is now verified. The SemEval task paper does not state it. The [Beetle II system paper](https://aclanthology.org/P10-4003) says the 2009 study had 81 participants, "undergraduates recruited from a Southeastern University in the USA", with "little or no prior knowledge of the domain".
- The same paper says students "read pre-authored curriculum slides". Those slides are not in the dataset copies that were checked.
- The Hugging Face copy [nkazi/Beetle](https://huggingface.co/datasets/nkazi/Beetle) has 3,941 train, 439 unseen-answer, and 819 unseen-question rows. A third party uploaded it and tagged it CC BY 4.0. The licence from the original authors is not verified.
- Published model result: [Kortemeyer (2023)](https://arxiv.org/abs/2309.09338) tested GPT-4 on the 2-way and 3-way labels, with and without the reference answer. It found GPT-4 "comparable to hand-engineered models, but worse than pre-trained LLMs that had specialized training". No 5-way result for a current model was found.

## CLASSE (CommonLit "Evaluate Student Summaries")

- Paper: [A World CLASSE Student Summary Corpus](https://aclanthology.org/2024.bea-1.9), Crossley and others, BEA 2024.
- Repo: [scrosseye/CLASSE](https://github.com/scrosseye/CLASSE), MIT licence. `summaries.csv` and `prompts.csv` are in the repo. No Kaggle login is needed.

Facts:

- Size: 11,213 summaries on six prompts. By the paper's grade table, 6,858 are from grades 9 to 12. That figure was read from a text extraction of the table. `student_grade` in the file lets you filter by grade.
- Language: English. The mean length is about 75 words.
- Source text: `prompts.csv` has the full text that the students summarised.
- Labels: two continuous scores, `content` and `wording`. The paper says raters scored six analytic items from 0 to 4. The file does not hold those item scores.
- Agreement: quadratic weighted kappa from 0.532 (wording) to 0.694 (organization).

This is the only open set with a real source text. It meets point 1 only for the upper-secondary part, and it fails point 2. A continuous content score cannot say whether a summary has an error or only a gap. It could support a side test: does the judge rank answers about a text in the same order as people do?

Published results for a current model: not checked. The corpus was a Kaggle competition with over 2,000 teams, and the paper describes a Longformer baseline. Training-data exposure: high, as an estimate.

## OS dataset

- Paper: [Grade Like a Human](https://arxiv.org/abs/2405.19694), Xie and others. Repo: [wenjing1170/llm_grader](https://github.com/wenjing1170/llm_grader), no licence.
- Six questions from an undergraduate operating systems course, with answers from 40 students per question.
- Each record has the question, the answer, a sample answer, grading criteria with points per criterion, and three total scores from three teaching assistants.
- The repo includes the tutorial code that the questions refer to.

The scores are totals only, so the per-criterion result is not recorded. The set is small.

Language: English. Published model results: the paper tests its own grading system on this set, and S-GRADES includes five of the six questions. The figures were not extracted. Training-data exposure: not checked.

## Rejected

- **SemEval-2013 SciEntsBank:** the learners are in grades 3 to 6.
- **ASAP-SAS:** school students in grades 7, 8, and 10, and a score from 0 to 3 from two raters. The Kaggle page did not load without JavaScript, so the licence was not read. An open third-party copy, [nlpatunt/D_ASAP-SAS](https://huggingface.co/datasets/nlpatunt/D_ASAP-SAS), has scores in its train rows.
- **EngSAF:** the [authors' repo](https://github.com/dishankaggarwal/EngSAF) still requires a request form and prohibits redistribution. A third-party Hugging Face copy tagged Apache-2.0 does not change the authors' terms.
- **Mohler (Texas) dataset:** undergraduate answers of about 18 words, with a score from 0 to 5 from two graders. There is no category for incomplete or wrong.
- **ASAG2024:** a merge of older sets with grades from 0 to 1, as the earlier shortlist recorded.
- **MathDial:** the students are simulated. The paper pairs "human teachers with a Large Language Model (LLM) prompted to represent common student errors".
- **TutorEval:** the questions are "written by experts" about textbook chapters. It tests a model as a tutor and has no learner answers.
- **CIMA:** the dialogues come from "crowdworkers role-playing as both students and tutors".
- **Bridge:** 700 real tutoring conversations. The expert labels name the student's error and the tutor's strategy. They give no verdict on an explanation. The learner level was not checked.
- **SelfCode 2.0:** labels for correctness and completeness would fit, but the [Zenodo record](https://zenodo.org/records/10912669) is restricted and lists no files.
- **EL2 summaries (Zagreb):** college summaries of source texts with six analytic scores, but the data page `takelab.fer.hr/el2-summaries` returns 404.
- **ALICE:** a 2026 German benchmark with rubrics per knowledge element. It is in German. Its learner level was not confirmed.
- **SAF, German parts:** in German.
- **Covenant University dataset:** the [paper](https://www.mdpi.com/2306-5729/10/6/87) states "Dataset License: None" and offers raw data on request.
- **2JC ReGrading dataset:** engineering answers with a total score from 0 to 8. The S-GRADES test split has 198 answers.
- **Essay sets (ASAP-AES, ASAP 2.0, PERSUADE 2.0, IELTS, CSEE):** they score writing quality with a holistic score, not understanding of a concept.
- **EvoGrader and AACR:** both projects score undergraduate biology explanations against key concepts and naive ideas. One search for each found no public download of the answers.
- **Pedagogical knowledge set (arXiv 2504.05239):** answers by teachers with rubrics, but no release was found.

## Not verified

- **The RiceChem licence and the right to use the open copy.** No licence text and no permission statement were found.
- **Agreement between graders for RiceChem.** The paper does not report it.
- **Labels in the RiceChem validation split.** Only the train split was checked.
- **The ASAP-SAS licence and rules.** The Kaggle page needs JavaScript. The grade levels come from a table in a later paper, not from Kaggle.
- **The original licence of SemEval-2013 Task 7 and of the Mohler set.** The CC BY 4.0 tags are on third-party Hugging Face copies.
- **Whether the DT-Grade copy on GitHub is complete and unchanged.** Only the first records were read.
- **Model results on I-STUDIO.** The PDF tables did not extract cleanly. Read the two papers before you quote a number.
- **Zero-shot results for a current model on SAF.** None was found.
- **CLASSIFIES**, a newer set of undergraduate statistics answers (mean 73 tokens) from the I-STUDIO group. Its availability was not checked.
- **JorGPT and BeSTraP.** University answers in computer science with instructor scores. Language, licence, and download were not confirmed.
- **SAS-Bench.** It has 4,109 answers with step-wise scores and expert error categories. Its language, learner level, and licence were not checked.
- **The RIKEN analytic-score set (Japanese)**, the Ghana reading-comprehension set (secondary school, correct or incorrect), a Standard-12 reading set from India, MIME, and AMMORE. These were seen in search results only.
- **CoMTA and TSCC.** Not checked.
- **A Mendeley set of 50 scanned data science exam papers.** Seen in search results only.
- **iSTART and iTELL self-explanation and summary data.** No public release was found. The CLASSE paper says earlier summary collections were closed.
- **Tagalog or Tagalog-English learner answers.** Two more web searches and three Hugging Face searches (`tagalog`, `filipino`, `taglish`) found none. One 2011 University of the Philippines thesis on scoring Filipino essays appeared, with no sign of released data.
- **Training-data exposure.** Every exposure rating in this file is an estimate from age and download counts. No test was run.

## Method

- Facts in the candidate sections come from the papers, the dataset pages, the repos, and the licence files. Web search was used to find candidates. Some entries in "Rejected" and "Not verified" rest on search results or an abstract only, and they say so.
- For each Hugging Face set, the dataset API gave the gated flag, the licence tag, and the file list. Only the first rows of a file were fetched.
- For each GitHub repo, the API gave the licence and the file tree.
- No sign-up, no request form, and no full dataset download was used.
