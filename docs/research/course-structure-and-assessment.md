# How courses structure objectives, checks, and a final assessment

This file answers [issue 22](https://github.com/calmxz/Suro/issues/22). The question: how do courses and tutoring systems split learning into objectives, a check for each objective, and a final assessment?

It covers eight parts of the question:

- How course designers split a subject into objectives and lessons.
- A check at the start, before teaching.
- A check for each objective, and what happens after a failed check.
- A final assessment across all objectives.
- The pass level that courses and tutoring systems use.
- How existing tutoring systems structure units, unit checks, and a final check.
- Which parts fit a single session, and which need several days.
- Systems that derive objectives from a material that a person uploads.

The file reports findings and trade-offs. It does not make the v1 decision. A later ticket makes that decision with the owner.

An earlier file covers tutoring, question types, feedback, per-concept models, and spacing. This file links to it and does not repeat it: [How good tutors check understanding and adapt to it](https://github.com/calmxz/Suro/blob/research/tutoring-and-gap-finding/docs/research/tutoring-and-gap-finding.md).

## Short answer

- Course designers work backward. They state what a person can do at the end, then choose the evidence, then plan the teaching.
- A good objective names one observable action. Asking it as a question before teaching helps more than showing it as a statement.
- A check before teaching is common practice for placement. Pretest questions also improve learning of the tested content, but not of the untested content.
- The cycle "check, correct, check again" is the core of the literature's "mastery learning." Reviews disagree on how large and how lasting its effect is.
- A check passed right after teaching is weak evidence of lasting learning. This is an indirect argument for a later check across all objectives.
- No study here tests directly whether a final assessment shows more than the per-objective checks show.
- Cumulative final exams go with better retention months later. The studies are few and are from college courses.
- Courses commonly set the pass level at 80% to 90%. Tutoring systems use rules such as three correct answers in a row. No study here shows one best level.
- Several LLM systems build objectives, questions, or tutoring scripts from a given text. No study here tests such objectives for quality or for learning.

## How to read the labels

Each finding has one label. The labels are the same as in the earlier file.

- **Strong evidence**: meta-analyses or several randomized trials agree on the direction of the effect.
- **Mixed evidence**: the evidence is from one trial, small studies, observational data, or benchmarks, or the results conflict.
- **Common practice**: courses or tutoring systems do this widely, but the papers here do not test whether it improves learning.

The reference list marks how each reference was read: full text, abstract only, or documentation page.

A note on terms. In this file, "mastery" and "gap" without a qualifier have their Suro glossary meaning. The glossary defines mastery for one concept only. It has no term yet for mastery of a whole material.

The literature and the systems use their own words. This file marks them as theirs.

- An "objective" is a statement of what a person can do after teaching. It is the closest term to a Suro concept plus its test.
- A "unit" or "lesson" is a group of objectives that a course teaches together. This is not the Suro material.
- A "skill," "topic," or "knowledge component" is one system's smallest tracked item. Each is close to a Suro concept.
- The literature's "mastery learning" means testing, correcting, and retesting until a person passes a set level.

This file calls the people in studies "tutees" or "participants." The word "learner" means an adult who uses Suro.

## 1. How course designers split a subject into objectives and lessons

### 1.1 Designers plan backward from the result

**Label: common practice.**

- The Understanding by Design framework plans a course in three stages: desired results, evidence, and learning plan ([McTighe and Wiggins, 2012](https://files.ascd.org/staticfiles/ascd/pdf/siteASCD/publications/UbD_WhitePaper0312.pdf)).
- The authors say this order avoids "treating the textbook as the curriculum rather than a resource" (same paper).
- They list six signs of understanding: the capacity to explain, interpret, apply, shift perspective, empathize, and self-assess.
- A university teaching center gives the same rule as "alignment." Objectives, assessments, and teaching methods must match each other ([Carnegie Mellon University, Eberly Center](https://www.cmu.edu/teaching/designteach/design/learningobjectives.html)).
- A review of the literature's "mastery learning" puts objectives first and formative tests second in the design ([Winget and Persky, 2022](https://doi.org/10.5688/ajpe8906)).

### 1.2 A good objective names one observable action and a standard

**Label: common practice.**

- The Eberly Center gives four rules. Objectives are "student-centered," break down the task, use action verbs, and are measurable.
- Its examples for a mathematics class are "state theorems," "prove theorems," and "apply theorems to solve problems."
- Each verb implies a different kind of test.
- One study gives the same rules: focus on what a person achieves, name specific cognitive processes, and be measurable ([Sridhar and others, 2023](https://arxiv.org/abs/2306.17459)).
- Winget and Persky (2022) describe an objective format that adds the condition and the acceptable level of performance.
- Their example ends with "the acceptable level of performance as 80% correct." This format puts the pass level inside the objective.

### 1.3 Objectives help more as questions than as statements

**Label: mixed evidence.** Three laboratory experiments in one paper.

- Participants read five passages on a neuroscience topic and then took a final test ([Sana and others, 2020](https://doi.org/10.1187/cbe.19-11-0257)).
- Objectives shown before each passage raised final test scores, compared with no objectives.
- Scores were highest when participants answered multiple-choice pretest questions in place of reading the objective statements.
- Feedback on the pretest answers lowered final test scores. This held for multiple-choice and short-answer pretests.
- The authors note that limited research has tested the effect of objectives on learning.

### 1.4 Finer units come from analysis of the task, not from the table of contents

**Label: mixed evidence.**

- The Knowledge-Learning-Instruction framework calls for a detailed analysis of the knowledge that people acquire in a course ([Koedinger, Corbett, and Perfetti, 2012](https://doi.org/10.1111/j.1551-6709.2012.01245.x)).
- It names three kinds of learning: memory and fluency, induction and refinement, and understanding and sense-making. Each kind suits different teaching.
- Cognitive task analysis is a method to find what an expert knows and does. Designers use it to choose the content of a course.
- A meta-analysis finds a large effect for training that is based on it, g = 0.871 ([Tofel-Grehl and Feldon, 2013](https://doi.org/10.1177/1555343412474821)).
- The authors warn that the number of studies is small and that effects vary by method and setting.

### 1.5 Splitting teaching into segments helps

**Label: strong evidence.** One meta-analysis, and it is about multimedia teaching.

- A meta-analysis of 56 investigations finds small to medium effects of segmenting on retention and transfer ([Rey and others, 2019](https://doi.org/10.1007/s10648-018-9456-4)).
- Segmenting means that the teaching comes in meaningful parts, not as one continuous unit.
- Segmenting lowers cognitive load and increases learning time (same paper).
- Participants with high prior knowledge gained more from segmenting than participants with low or no prior knowledge.

## 2. A check at the start, before teaching

### 2.1 Courses and systems check first to place the person

**Label: common practice.**

- Guskey lists "diagnostic pre-assessment with preteaching" as the first element of the literature's "mastery learning" ([Guskey, 2010](https://www.ascd.org/el/articles/lessons-of-mastery-learning)).
- ALEKS gives an Initial Knowledge Check at first login. It has about 20 to 30 adaptive questions ([ALEKS support](https://www.mheducation.com/support/aleks-support-center/knowledge/what-is-a-knowledge-check.html)).
- That check finds what a tutee knows, does not know, and is ready to learn. Tutees get no right-or-wrong feedback during it.
- Math Academy "meets each student where they are via an adaptive diagnostic assessment" ([Math Academy](https://mathacademy.com/how-it-works)).
- Winget and Persky (2022) recommend that these courses add an assessment of baseline knowledge.
- These pages describe the practice. They do not test whether placement saves time or improves learning.

### 2.2 Pretest questions improve learning of the tested content only

**Label: strong evidence.**

- A preregistered meta-analysis finds a moderate effect on the content that the pretest asked about, g = 0.54 from 97 effects ([St. Hilaire, Chan, and Ahn, 2024](https://doi.org/10.3758/s13423-023-02353-8)).
- It finds almost no effect on content that the pretest did not ask about, g = 0.04 from 91 effects.
- In five experiments, a pretest before reading beat extra reading time ([Richland, Kornell, and Kao, 2009](https://doi.org/10.1037/a0016496)).
- That result held for items that participants answered wrongly on the pretest.
- A review finds that the benefit needs a chance to study the correct answers afterward ([Pan and Carpenter, 2023](https://doi.org/10.1007/s10648-023-09814-5)).
- The same review states that the size of the benefit varies with the procedure and with the way learning is measured.
- Sana and others (2020) find that feedback on the pretest lowered final scores. See section 1.3.

### 2.3 What a person knows at the start predicts where they end, not how much they gain

**Label: strong evidence.**

- A meta-analysis covers 8,776 effect sizes ([Simonsmeier and others, 2022](https://doi.org/10.1080/00461520.2021.1939700)).
- The correlation between knowledge before and knowledge after teaching is high, r = .534.
- The correlation between knowledge before and normalized gains is close to zero, r = -.059. The 95% prediction interval is wide, from -.688 to .621.
- The authors conclude that prior knowledge can help, hurt, or not matter, and that the conditions are not yet known.

### 2.4 Teaching that suits a novice can fail for a person who knows more

**Label: mixed evidence.** One narrative review.

- The "expertise reversal effect" is an interaction between prior knowledge and teaching technique ([Kalyuga, 2007](https://doi.org/10.1007/s10648-007-9054-3)).
- The review draws implications for systems that tailor teaching to each person.
- This supports a check that changes how the system teaches, not only what it skips.

## 3. A check for each objective, and what happens after a failed check

### 3.1 The cycle is: teach, check, correct, check again

**Label: mixed evidence.** Reviews agree that the cycle helps on local tests. They conflict on size and on lasting effects.

- Bloom describes short "diagnostic-progress tests" after each unit ([Bloom, 1968](https://files.eric.ed.gov/fulltext/ED053419.pdf)).
- Each test shows whether the tutee mastered the unit and what the tutee must still do.
- Bloom states that the tests help to ensure that each unit is mastered before the next unit starts.
- Slavin defines the method by three features: a criterion level, frequent checks, and corrective teaching before a later parallel check ([Slavin, 1987](https://doi.org/10.3102/00346543057002175)).
- A meta-analysis of 108 controlled evaluations finds positive effects on exam performance. See [section 4.3 of the earlier file](https://github.com/calmxz/Suro/blob/research/tutoring-and-gap-finding/docs/research/tutoring-and-gap-finding.md).
- Slavin (1987) reviews group-based programs of at least 4 weeks in schools. He finds "essentially no evidence" of an effect on standardized tests.
- He finds moderate positive effects on tests made by the experimenters, "with little evidence that effects maintained over time."
- [Guskey (2007)](https://doi.org/10.4219/jaa-2007-704) reports gains beyond achievement, such as confidence, attendance, and attitudes toward learning.

### 3.2 After a failed check, the teaching changes and a second check follows

**Label: common practice.**

- Slavin (1987) lists the usual forms of corrective teaching: tutoring, small groups that review missed concepts, and alternative activities or materials.
- Guskey (2010) names the elements in order: formative assessment, corrective instruction, a second parallel formative assessment, and enrichment for those who pass.
- Corrective activities typically add about 10% to 20% more time to a unit (Guskey, 2010, citing Block, Efthim, and Burns, 1989).
- Winget and Persky (2022) describe the second check as one that measures the same objectives to the same standard with different questions.
- Tutoring systems send the item back for more practice. Section 6 lists what each system does.

### 3.3 Some people do not reach the pass level with more of the same practice

**Label: mixed evidence.** One analysis of data from two systems.

- "Wheel-spinning" is the authors' term for failure to master a skill in a timely manner ([Beck and Gong, 2013](https://doi.org/10.1007/978-3-642-39112-5_44)).
- A tutee who does not master a skill quickly in ASSISTments or the Cognitive Tutor "will probably never master the skill."
- The authors link this to "gaming" the system and to disengagement.
- They note that a tutoring system's teaching actions "may not be as effective as commonly believed."

### 3.4 Recall to a criterion, then relearn on later days

**Label: mixed evidence.** Three experiments and two classroom experiments by one research group.

- In three experiments, 533 participants learned concepts by recall practice with restudy ([Rawson and Dunlosky, 2011](https://doi.org/10.1037/a0023956)).
- They practiced each item until 1 to 4 correct recalls in the first session. They then relearned items in 1 to 5 later sessions.
- A stricter first-session criterion helped before any relearning. Its effect shrank as the number of relearning sessions grew.
- Relearning had large effects on retention after 1 to 4 months, for few extra practice trials.
- The authors advise 3 correct recalls in the first session, and then 3 relearning sessions at widely spaced intervals.
- Two classroom experiments find better course exam scores and better long-term retention with this method ([Rawson, Dunlosky, and Sciartelli, 2013](https://doi.org/10.1007/s10648-013-9240-4)).

## 4. A final assessment across all objectives

This section keeps two questions apart. The first is whether a final assessment adds evidence of mastery. The second is whether it helps retention.

### 4.1 A check passed during learning is weak evidence of lasting learning

**Label: strong evidence** for the gap between performance and learning. Its use as an argument for a final assessment is reasoning.

- Performance during teaching "is often an unreliable index" of long-term learning ([Soderstrom and Bjork, 2015](https://doi.org/10.1177/1745691615569000)).
- Gains in performance can fail to produce learning. Some manipulations have opposite effects on performance and on learning.
- People often take their performance during practice as a reliable guide to long-term learning. It is not.
- The next two bullets are reasoning from this review, not findings.
- A check right after teaching one objective measures performance in this sense.
- A check after other objectives have intervened is later and is mixed with other content. By this reasoning, it is closer to a measure of learning.

### 4.2 Gains on unit checks do not always show on later or broader tests

**Label: mixed evidence.**

- Slavin (1987) describes one experiment in which the corrected group passed about twice as many items on immediate chapter tests.
- That group also had about twice the teaching time. Four days later it retained more in total, with an effect size of 0.70.
- Per hour of teaching, the control group retained far more, with an effect size of -1.17.
- In ASSISTments, stricter rules for consecutive correct answers predicted a later transfer question better than looser rules ([Kelly and others, 2015](https://www.educationaldatamining.org/EDM2015/proceedings/poster630-631.pdf)).
- No paper here compares "unit checks only" with "unit checks plus a final assessment" as measures of what a person knows.

### 4.3 Systems re-check an item later before they trust it

**Label: common practice.**

- In Khan Academy, a skill reaches "Mastered" only through a mixed-skill assessment, after it is already "Proficient" ([Khan Academy, mastery levels](https://support.khanacademy.org/hc/en-us/articles/5548760867853--How-do-Khan-Academy-s-Mastery-levels-work)).
- A missed question on such an assessment moves the skill down one level (same page).
- ALEKS gives a Progress Knowledge Check after 20 learned topics and at least 5 hours of work (ALEKS support).
- That check is "intended mainly to check the students' retention of material recently learned."
- A topic that is not retained goes back into the learning path.
- Winget and Persky (2022) recommend that every unit check also covers older units.

### 4.4 Cumulative finals go with better retention months later

**Label: mixed evidence.** Two classroom papers and one laboratory experiment.

- Course sections with a cumulative final scored higher on a content exam right after the final ([Khanna, Brack, and Finken, 2013](https://doi.org/10.1177/0098628313487458)).
- Participants from those sections also retained more up to 18 months later. The gain was larger in introductory courses than in upper-division courses.
- In one upper-level course, a retention test came 4 to 5 months after the course ([Glass, Ingate, and Sinha, 2013](https://doi.org/10.1080/00221309.2013.797379)).
- Scores were 79% for content with a related question on the final exam and 67% for content without one.
- Participants who expected a final cumulative test gained more from earlier tests ([Szpunar, McDermott, and Roediger, 2007](https://doi.org/10.3758/BF03193473)). That study used word lists.

### 4.5 The retention benefit comes from recall, and it is narrower than it looks

**Label: strong evidence.**

- Tests that require recall improve retention. See [section 3.2 of the earlier file](https://github.com/calmxz/Suro/blob/research/tutoring-and-gap-finding/docs/research/tutoring-and-gap-finding.md).
- A meta-analysis of 192 effect sizes finds that tested learning transfers, d = 0.40 ([Pan and Rickard, 2018](https://doi.org/10.1037/bul0000151)).
- Transfer is strongest to application and inference questions and across test formats.
- Transfer is weakest to content that the person studied but that the first test did not cover.
- After correction for publication bias, the estimates often show no transfer unless certain favorable conditions are present.
- A final assessment mixes objectives. A meta-analysis of mixed, or "interleaved," practice finds g = 0.42 overall ([Brunmair and Richter, 2019](https://doi.org/10.1037/bul0000209)).
- For expository texts, the interleaving results in that meta-analysis are ambiguous and not significant.

### 4.6 More practice in the same session fades

**Label: mixed evidence.** Two experiments with facts and word definitions.

- "Overlearning" is more study in the same session after one perfect trial ([Rohrer and others, 2005](https://doi.org/10.1002/acp.1083)).
- Overlearners recalled far more after 1 week. The difference "decreased dramatically" at the later tests, up to 9 weeks.
- The authors call overlearning an inefficient way to learn for the long term.
- Section 3.4 shows the alternative with evidence: relearning on later days.

## 5. The pass level

### 5.1 Courses commonly use 80% to 90% correct

**Label: common practice.**

- In group-based programs, the criterion on the unit check is "usually in the range of 80-90% correct" (Slavin, 1987).
- Winget and Persky (2022) report that the literature recommends no lower than 80% and no higher than 90%.
- They add an exception for tasks that are critical, such as tasks that affect patient safety. Those need a higher level.
- They also state that the level must be high enough to move on, "but not too high as to make it unreasonable."
- Guskey (2010) describes one study that measured the outcome as 80% or more correct on a cumulative exam.

### 5.2 Tutoring systems use a count, a percentage, or a probability

**Label: common practice.**

- ASSISTments Skill Builders: three correct answers in a row ([ASSISTments](https://www.assistments.org/individual-resource/what-are-skill-builders-and-how-are-they-different-from-the-other-content-within-assistments)).
- Khan Academy: 70% to 99% on an exercise gives "Familiar," and 100% gives "Proficient." "Mastered" needs a later mixed-skill assessment (Khan Academy, mastery levels).
- MATHia: a 95% probability that the tutee understands the skill ([Carnegie Learning](https://support.carnegielearning.com/help-center/math/mathia-reports/skills-reports/article/skills-report/)). The page states the level as a probability.
- The ALEKS and Math Academy pages that I read do not publish a numeric pass level.

### 5.3 The evidence does not single out one level

**Label: mixed evidence.**

- A pass level is a trade-off "between unnecessary over-practice and the risk of premature declaration of mastery" ([Pelanek, 2018](https://www.fi.muni.cz/~xpelanek/publications/mastery-modeling.pdf)).
- Pelanek shows that one threshold mixes two things: how much the person knows, and how certain the estimate is.
- With simulated and real data, the threshold and the input data matter more than the model ([Pelanek and Rihak, 2018](https://doi.org/10.1080/13614568.2018.1476596)).
- In ASSISTments data, three correct in a row "provides adequate practice" (Kelly and others, 2015).
- This holds most for those who reach three in a row without an error.
- In the same paper, a consecutive-correct rule predicted the next answer more accurately than knowledge tracing did.
- Simple rules such as "N correct in a row" are optimal policies for variants of the knowledge tracing model ([Doroudi, 2020](https://doi.org/10.1007/978-3-030-52240-7_16)).
- Rawson and Dunlosky (2011) support a criterion of 3 correct recalls, and show that a stricter criterion matters less when relearning follows.
- These studies use short answers that are right or wrong. None sets a pass level for a judged free-text explanation.

## 6. How existing tutoring systems structure units, unit checks, and a final check

**Label: common practice.** Every row comes from the system's own pages or from its authors' paper. "Not found" means that the pages I read do not say.

| System | Check at the start | Check for each item | After a failed check | Check across items |
|--------|--------------------|---------------------|----------------------|--------------------|
| Khan Academy | Not found | Exercise per skill: under 70% "Attempted," 70% to 99% "Familiar," 100% "Proficient" | The skill moves down one level | Quizzes, unit tests, and a 30-question Course Challenge move skills up or down |
| ALEKS | Initial Knowledge Check, about 20 to 30 adaptive questions | Not found | The topic goes back into the learning path | Progress Knowledge Check after 20 topics and at least 5 hours |
| MATHia | Not found | 95% probability per skill | Not found | Not found |
| ASSISTments Skill Builders | Not found | Three correct in a row | After 10 questions without a pass, more problems open the next day | Not found |
| Math Academy | Adaptive diagnostic assessment | Not found | Missed quiz topics become review tasks, and a retake is optional | Timed quiz on recent topics every 150 XP, with no access to the teaching |
| Learn Your Way | Not found | Embedded multiple-choice questions on a segment of the text | Not found | Section quiz of 5 to 10 multiple-choice questions, with a score and feedback |

Notes on the table:

- Khan Academy also offers Mastery Challenges of 6 questions on 3 skills. They unlock at most once in 12 hours ([Khan Academy, Mastery Challenges](https://support.khanacademy.org/hc/en-us/articles/360037494231)).
- Two correct answers move a skill up. Two wrong answers move it down. One of each leaves it unchanged (same page).
- Khan Academy lists exercises, quizzes, unit tests, and course challenges as the activities that change skill levels ([Khan Academy, course and unit mastery](https://support.khanacademy.org/hc/en-us/articles/115002552631)).
- ALEKS separates a short Progress Knowledge Check from a longer Comprehensive Knowledge Check ([ALEKS support](https://www.mheducation.com/support/aleks-support-center/knowledge/what-is-the-difference-between-comprehensive-and-progress-knowledge-checks.html)).
- Math Academy states that 1 XP is about 1 minute of focused effort, so a quiz comes about every 150 minutes of work.
- Math Academy schedules later reviews of each topic with spaced repetition (Math Academy).
- Learn Your Way is a research system from Google. Its rows come from [LearnLM Team (2025)](https://arxiv.org/abs/2509.13348).
- The pages I read do not describe one single final assessment that certifies a whole course. The closest are the Course Challenge and the Comprehensive Knowledge Check.

## 7. Which parts fit a single session, and which need several days

**Label: mixed evidence.** This section states trade-offs, not a decision. The bullets apply the findings above to one session on a material of up to 50 pages.

Parts that can run in one session:

- Objectives or questions before teaching. The experiments in sections 1.3 and 2.2 present them just before the participant reads.
- The abstracts of those experiments do not state how long after the reading the final test came.
- A check for each objective, with correction and a second check. Nothing in the cycle needs a gap between days. This is reasoning.
- The evidence for that cycle comes from courses of weeks or months (section 9), not from one session.
- Recall to a criterion. Rawson and Dunlosky (2011) reach 1 to 4 correct recalls for each item in the first session. This is single-session evidence.
- A check across all objectives at the end of the session. The Learn Your Way trial did this after 20 to 40 minutes of study (LearnLM Team, 2025).
- [Section 6.1 of the earlier file](https://github.com/calmxz/Suro/blob/research/tutoring-and-gap-finding/docs/research/tutoring-and-gap-finding.md) reports a second single-session trial with a test right after the session.

Parts that need several days:

- Evidence that learning lasted. Soderstrom and Bjork (2015) separate performance during teaching from long-term learning. Only a later test measures the second.
- The retention benefit of relearning. It comes from sessions on later days (section 3.4). Extra practice on the same day fades (section 4.6).
- The retention checks that systems use. ALEKS waits for 20 topics and 5 hours. Khan Academy allows one Mastery Challenge in 12 hours.
- The benefit of cumulative finals. The papers in section 4.4 measure it over months, in courses that last a term.
- The Learn Your Way trial sent its retention test three days after the session, by email. Of 60 participants, 58 completed it.

Open points for a single session:

- A final check in the same session comes minutes after the last concept. It is later than a per-concept check, but it is still not a retention test.
- No paper here measures how many objectives or checks an adult can complete in one session before the answers get worse.

## 8. Systems that derive objectives from an uploaded material

**Label: mixed evidence.** The systems exist. No study here tests the quality of the derived objectives, or their effect on learning.

- Learn Your Way transforms a given textbook text with generative AI (LearnLM Team, 2025). It builds embedded questions and section quizzes from the text.
- In its trial, 60 participants aged 15 to 18 studied one textbook chapter that the researchers chose.
- The Learn Your Way group scored higher than a digital reader group right after the session (p = 0.03).
- It also scored higher on the retention test three days later (p = 0.03).
- I searched the paper for a step that lists objectives for the tutee and found none. Objectives appear in its rubric for expert raters.
- Ruffle&Riley "induces a tutoring script automatically from a lesson text" and runs it with two LLM agents ([Schmucker and others, 2023](https://arxiv.org/abs/2310.01420)).
- In a study with 100 participants, post-test scores did not differ from those of simpler chatbots or of reading. Participants rated the experience higher.
- GPT-4 wrote 127 objectives for a university course from a detailed prompt (Sridhar and others, 2023).
- The authors judge the objectives sensible, well-formed, and mostly at the right level of Bloom's taxonomy. No learning outcome was measured.
- That study generates objectives from a prompt about the course's modules and projects, not from an uploaded text.
- GPT-4 labeled multiple-choice questions with knowledge components ([Moore and others, 2024](https://doi.org/10.1145/3657604.3662030)).
- Its labels matched the human labels for 56% of chemistry questions and 35% of e-learning questions.
- Where the labels differed, expert evaluators preferred the GPT-4 label about two-thirds of the time.
- One pipeline derives objectives from textbook sections in steps ([Sosnovsky, He, and Bekema, 2026](https://ceur-ws.org/Vol-4231/itb26_s2p1.pdf)).
- It extracts key concepts, picks up to three Bloom's taxonomy verbs for each concept, and writes objectives. It then generates questions from the objectives.
- Experts rated its questions higher than questions from prompts without these steps. The test used one statistics textbook.
- The authors state that they did not evaluate the extracted concepts or the objectives themselves, and that they measured no learning.
- NotebookLM makes flashcards and quizzes from files that a person uploads ([Google, 2025](https://blog.google/technology/google-labs/notebooklm-student-features/)). This is a product announcement, not a study.

What I searched for and did not find:

- A study in which a model derives objectives from a text that the tutee chose, and that measures learning.
- A study that checks model-derived objectives from a text against objectives that an expert wrote for the same text.
- I ran a small number of searches. A wider search can find more.

## 9. Limits of this evidence

- Most studies here are with children, teenagers, or undergraduates. Suro's learners are adults.
- Most studies use a curriculum that teachers or researchers chose and analyzed in advance. A Suro material has no such analysis.
- The evidence on the literature's "mastery learning" comes from courses of weeks or months, not from one session.
- The pass-level studies use answers that are right or wrong. Suro judges a written explanation into three verdicts.
- The system descriptions come from vendor pages. Vendors can change the rules, and the pages do not report outcomes.
- I read many papers as abstracts only. The reference list marks them.

## What this means for Suro

These points connect the findings to Suro. They do not make the v1 decision.

- The owner's idea matches the standard course design: objectives, a check for each, and a check across all. It also matches Bloom's cycle.
- Backward design says to write the check for a concept before the teaching. Suro's prototype already needs a statement of what "enough" means for each concept. That statement works as the objective.
- The six signs of understanding in section 1.1 include "explain" and "apply." These are the two actions in the glossary meaning of mastery.
- A start check has two separate uses. It places the learner, which is common practice. It also improves learning of the asked concepts, which has strong evidence.
- A start check does not help the concepts that it does not ask about. Feedback on its answers lowered later scores in one paper.
- After a failed check, common practice is a different explanation and then a new question on the same concept. One paper finds that more of the same practice can fail (section 3.3).
- The Reteach verdict and then a second judgment match the "corrective, then parallel check" pattern.
- A final assessment across all concepts comes later than the per-concept checks and mixes the concepts. The argument that it adds evidence is indirect (section 4.1).
- No study here tests that argument directly (section 4.2).
- In one session, that added evidence is still short-term. A check on a later day is the only measure of retention in these studies.
- A final assessment is also one more recall of each concept. Recall has strong evidence for retention, so its value does not depend only on the score.
- The prototype puts one judgment at about 1 cent. The cost does not decide this. Learner time and the weak meaning of a same-session score are the trade-offs.
- No study gives a pass level for judged explanations. Common course practice is 80% to 90% of items. Rawson and Dunlosky support repeated success over one success.
- The glossary defines mastery for one concept. If Suro reports mastery of a whole material, it needs a rule that the glossary does not have yet.
- Mature systems treat a passed item as provisional and can take it back after a later check. A Suro gap can reopen in the same way.
- The step that derives concepts from the material has the least evidence. The one pipeline that does it did not evaluate its concepts or objectives.
- A related result is for labels on existing questions: 35% to 56% agreement with human labels (Moore and others, 2024).

## Not verified

- The effect of the pass level in Kulik, Kulik, and Bangert-Drowns (1990). I could not open the full text, so I report no finding on it.
- Any overall effect size from Kulik, Kulik, and Bangert-Drowns (1990). The abstract gives no number.
- A pass level in Bloom (1968). I searched the full text for one and did not find it. Bloom's later books may state one.
- Block (1972) on the best pass level. The index record gives no result, so this file does not use it.
- The 0.95 threshold in Corbett and Anderson (1994). I could not open that paper. The MATHia figure comes from Carnegie Learning's own page.
- Whether MATHia has a check at the start or a check across skills. The pages I read do not say.
- The exact rule by which ALEKS decides that a topic is learned or lost.
- The details of the revised Bloom's taxonomy in Krathwohl (2002). I confirmed only that the paper exists, so this file does not cite it.
- The original experiment that Slavin (1987) describes in section 4.2. I read only Slavin's account of it.
- Block, Efthim, and Burns (1989) on the time that correctives add. I cite it only through Guskey (2010).
- Driskell, Willis, and Copper (1992), a meta-analysis of overlearning. I could not read its abstract, so this file does not use it.
- Effect sizes in Rey and others (2019), Khanna and others (2013), and Rawson and others (2013). Their abstracts give directions, not numbers.
- Any effect size for the Learn Your Way trial. The paper reports p-values and a figure.
- Whether a pretest lets a system skip content with no loss. No paper here tests that.
- How long one session can be before an adult's answers get worse. I did not search this in depth.
- Whether NotebookLM, or any consumer product, shows a list of objectives that it derived from an upload.

## References

Each entry ends with how it was read: full text, abstract only, or documentation page.

- ALEKS support. What is an ALEKS Knowledge Check? McGraw Hill. https://www.mheducation.com/support/aleks-support-center/knowledge/what-is-a-knowledge-check.html (documentation page)
- ALEKS support. What is the difference between "Comprehensive" and "Progress" Knowledge Checks? McGraw Hill. https://www.mheducation.com/support/aleks-support-center/knowledge/what-is-the-difference-between-comprehensive-and-progress-knowledge-checks.html (documentation page)
- ASSISTments. What are Skill Builders and how are they different from the other content within ASSISTments? https://www.assistments.org/individual-resource/what-are-skill-builders-and-how-are-they-different-from-the-other-content-within-assistments (documentation page)
- Beck, J. E., and Gong, Y. (2013). Wheel-spinning: Students who fail to master a skill. *Artificial Intelligence in Education (AIED 2013)*, 431-440. https://doi.org/10.1007/978-3-642-39112-5_44 (abstract only)
- Bloom, B. S. (1968). Learning for mastery. *Evaluation Comment*, 1(2). ERIC ED053419. https://files.eric.ed.gov/fulltext/ED053419.pdf (full text, searched by keyword)
- Brunmair, M., and Richter, T. (2019). Similarity matters: A meta-analysis of interleaved learning and its moderators. *Psychological Bulletin*, 145(11), 1029-1052. https://doi.org/10.1037/bul0000209 (abstract only)
- Carnegie Learning. Understanding the skills report. https://support.carnegielearning.com/help-center/math/mathia-reports/skills-reports/article/skills-report/ (documentation page)
- Carnegie Mellon University, Eberly Center. Articulate your learning objectives. https://www.cmu.edu/teaching/designteach/design/learningobjectives.html (documentation page)
- Doroudi, S. (2020). Mastery learning heuristics and their hidden models. *Artificial Intelligence in Education (AIED 2020)*, 86-91. https://doi.org/10.1007/978-3-030-52240-7_16 (abstract only)
- Glass, A. L., Ingate, M., and Sinha, N. (2013). The effect of a final exam on long-term retention. *The Journal of General Psychology*, 140(3), 224-241. https://doi.org/10.1080/00221309.2013.797379 (abstract only)
- Google (2025). 6 ways to use NotebookLM to master any subject. https://blog.google/technology/google-labs/notebooklm-student-features/ (product announcement)
- Guskey, T. R. (2007). Closing achievement gaps: Revisiting Benjamin S. Bloom's "Learning for Mastery." *Journal of Advanced Academics*, 19(1), 8-31. https://doi.org/10.4219/jaa-2007-704 (abstract only)
- Guskey, T. R. (2010). Lessons of mastery learning. *Educational Leadership*, 68(2). https://www.ascd.org/el/articles/lessons-of-mastery-learning (full text, searched by keyword)
- Kalyuga, S. (2007). Expertise reversal effect and its implications for learner-tailored instruction. *Educational Psychology Review*, 19(4), 509-539. https://doi.org/10.1007/s10648-007-9054-3 (abstract only)
- Kelly, K., Wang, Y., Thompson, T., and Heffernan, N. (2015). Defining mastery: Knowledge tracing versus N-consecutive correct responses. *Proceedings of EDM 2015*, 630-631. https://www.educationaldatamining.org/EDM2015/proceedings/poster630-631.pdf (abstract of a two-page paper)
- Khan Academy Help Center. How do Khan Academy's Mastery levels work? https://support.khanacademy.org/hc/en-us/articles/5548760867853--How-do-Khan-Academy-s-Mastery-levels-work (documentation page)
- Khan Academy Help Center. What are Course and Unit Mastery? https://support.khanacademy.org/hc/en-us/articles/115002552631 (documentation page)
- Khan Academy Help Center. What are Mastery Challenges? https://support.khanacademy.org/hc/en-us/articles/360037494231 (documentation page)
- Khan Academy Help Center. Search results for "course challenge," which give the 30-question length. https://support.khanacademy.org/hc/en-us/search?query=course+challenge (documentation page, snippet only)
- Khanna, M. M., Brack, A. S. B., and Finken, L. L. (2013). Short- and long-term effects of cumulative finals on student learning. *Teaching of Psychology*, 40(3), 175-182. https://doi.org/10.1177/0098628313487458 (abstract only)
- Koedinger, K. R., Corbett, A. T., and Perfetti, C. (2012). The Knowledge-Learning-Instruction framework: Bridging the science-practice chasm to enhance robust student learning. *Cognitive Science*, 36(5), 757-798. https://doi.org/10.1111/j.1551-6709.2012.01245.x (abstract only)
- LearnLM Team, Google (2025). Towards an AI-augmented textbook. https://arxiv.org/abs/2509.13348 (full text, searched by keyword)
- Math Academy. How it works. https://mathacademy.com/how-it-works (documentation page)
- McTighe, J., and Wiggins, G. (2012). Understanding by Design framework. ASCD white paper. https://files.ascd.org/staticfiles/ascd/pdf/siteASCD/publications/UbD_WhitePaper0312.pdf (full text, searched by keyword)
- Moore, S., Schmucker, R., Mitchell, T., and Stamper, J. (2024). Automated generation and tagging of knowledge components from multiple-choice questions. *Proceedings of Learning @ Scale 2024*, 122-133. https://doi.org/10.1145/3657604.3662030 (abstract only)
- Pan, S. C., and Carpenter, S. K. (2023). Prequestioning and pretesting effects: A review of empirical research, theoretical perspectives, and implications for educational practice. *Educational Psychology Review*, 35(4). https://doi.org/10.1007/s10648-023-09814-5 (abstract only)
- Pan, S. C., and Rickard, T. C. (2018). Transfer of test-enhanced learning: Meta-analytic review and synthesis. *Psychological Bulletin*, 144(7), 710-756. https://doi.org/10.1037/bul0000151 (abstract only)
- Pelanek, R. (2018). Conceptual issues in mastery criteria: Differentiating uncertainty and degrees of knowledge. *Artificial Intelligence in Education (AIED 2018)*, 450-461. https://doi.org/10.1007/978-3-319-93843-1_33. Author's copy: https://www.fi.muni.cz/~xpelanek/publications/mastery-modeling.pdf (full text, searched by keyword)
- Pelanek, R., and Rihak, J. (2018). Analysis and design of mastery learning criteria. *New Review of Hypermedia and Multimedia*, 24(3), 133-159. https://doi.org/10.1080/13614568.2018.1476596 (abstract only)
- Rawson, K. A., and Dunlosky, J. (2011). Optimizing schedules of retrieval practice for durable and efficient learning: How much is enough? *Journal of Experimental Psychology: General*, 140(3), 283-302. https://doi.org/10.1037/a0023956 (abstract only)
- Rawson, K. A., Dunlosky, J., and Sciartelli, S. M. (2013). The power of successive relearning: Improving performance on course exams and long-term retention. *Educational Psychology Review*, 25(4), 523-548. https://doi.org/10.1007/s10648-013-9240-4 (abstract only)
- Rey, G. D., Beege, M., Nebel, S., Wirzberger, M., Schmitt, T. H., and Schneider, S. (2019). A meta-analysis of the segmenting effect. *Educational Psychology Review*, 31(2), 389-419. https://doi.org/10.1007/s10648-018-9456-4 (abstract only)
- Richland, L. E., Kornell, N., and Kao, L. S. (2009). The pretesting effect: Do unsuccessful retrieval attempts enhance learning? *Journal of Experimental Psychology: Applied*, 15(3), 243-257. https://doi.org/10.1037/a0016496 (abstract only)
- Rohrer, D., Taylor, K., Pashler, H., Wixted, J. T., and Cepeda, N. J. (2005). The effect of overlearning on long-term retention. *Applied Cognitive Psychology*, 19(3), 361-374. https://doi.org/10.1002/acp.1083 (abstract only)
- Sana, F., Forrin, N. D., Sharma, M., Dubljevic, T., Ho, P., Jalil, E., and Kim, J. A. (2020). Optimizing the efficacy of learning objectives through pretests. *CBE-Life Sciences Education*, 19(3), ar43. https://doi.org/10.1187/cbe.19-11-0257 (abstract only)
- Schmucker, R., Xia, M., Azaria, A., and Mitchell, T. (2023). Ruffle&Riley: Towards the automated induction of conversational tutoring systems. https://arxiv.org/abs/2310.01420 (abstract only)
- Simonsmeier, B. A., Flaig, M., Deiglmayr, A., Schalk, L., and Schneider, M. (2022). Domain-specific prior knowledge and learning: A meta-analysis. *Educational Psychologist*, 57(1), 31-54. https://doi.org/10.1080/00461520.2021.1939700 (abstract only)
- Slavin, R. E. (1987). Mastery learning reconsidered. *Review of Educational Research*, 57(2), 175-213. https://doi.org/10.3102/00346543057002175 (full text, searched by keyword)
- Soderstrom, N. C., and Bjork, R. A. (2015). Learning versus performance: An integrative review. *Perspectives on Psychological Science*, 10(2), 176-199. https://doi.org/10.1177/1745691615569000 (abstract only)
- Sosnovsky, S., He, K., and Bekema, A. (2026). From concepts to learning objectives to questions: A pedagogically-aware prompting pipeline to generate questions from textbooks. *Seventh Workshop on Intelligent Textbooks*, CEUR Workshop Proceedings, Vol. 4231. https://ceur-ws.org/Vol-4231/itb26_s2p1.pdf (full text, searched by keyword)
- Sridhar, P., Doyle, A., Agarwal, A., Bogart, C., Savelka, J., and Sakr, M. (2023). Harnessing LLMs in curricular design: Using GPT-4 to support authoring of learning objectives. https://arxiv.org/abs/2306.17459 (abstract only)
- St. Hilaire, K. J., Chan, J. C. K., and Ahn, D. (2024). Guessing as a learning intervention: A meta-analytic review of the prequestion effect. *Psychonomic Bulletin and Review*, 31(2), 411-441. https://doi.org/10.3758/s13423-023-02353-8 (abstract only)
- Szpunar, K. K., McDermott, K. B., and Roediger, H. L. (2007). Expectation of a final cumulative test enhances long-term retention. *Memory and Cognition*, 35(5), 1007-1013. https://doi.org/10.3758/BF03193473 (abstract only)
- Tofel-Grehl, C., and Feldon, D. F. (2013). Cognitive task analysis-based training: A meta-analysis of studies. *Journal of Cognitive Engineering and Decision Making*, 7(3), 293-304. https://doi.org/10.1177/1555343412474821 (abstract only)
- Winget, M., and Persky, A. M. (2022). A practical review of mastery learning. *American Journal of Pharmaceutical Education*, 86(10), ajpe8906. https://doi.org/10.5688/ajpe8906 (full text, searched by keyword)
