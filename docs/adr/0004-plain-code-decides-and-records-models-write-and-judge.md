---
status: accepted
---

# Plain code decides and records, and model calls write and judge

Suro divides its work between plain code and three kinds of model call: the split, the tutor, and the judge. Plain code is the only writer of the mastery record, and it applies the fixed rules of the session flow. A model call returns text or a verdict, and it never changes a record. We chose this because a fixed rule must hold every time, and because a learner's answer must not be able to change a record.

The decision was made on 2026-12-02 in [Which of Suro's AI jobs get their own model call, and which does plain code do?](https://github.com/calmxz/Suro/issues/29). That ticket holds the evidence and the points that are not verified.

## The names

These names are for the build. They are not glossary terms, because a learner meets only Suro.

- **Split**: the model call that turns a material into objectives, concepts, quiz questions, and mastery criteria. The split runs once for each material.
- **Tutor**: the model conversation that teaches. It explains a concept, writes the practice questions and each question for a new try, responds to a verdict, and searches for a missing idea. It does not ask the saved quiz questions. Plain code shows them.
- **Judge**: the model call that gives a verdict on one answer.

## The decision

1. Plain code is the only writer of the mastery record. The judge returns a verdict, and code sets the state of the concept and counts the try.
2. Plain code applies the fixed rules of the session flow. Examples are the three tries, the start of the search for a missing idea, and the pause after a step. The tutor writes the words for the move that code chose.
3. The judge is its own call, separate from the tutor. It returns a verdict and a short reason that names the missing part of the answer.
4. The judge does not read the whole material. It gets the question, the answer, the mastery criterion, the passage for the concept, Suro's explanation, and the earlier tries on the concept.
5. The tutor searches for a missing idea inside its own conversation, when code starts the search. The search is not a separate job.
6. Every tutor call in a session has one model, one system text, one effort level, and one reply format. The instruction for the job comes after the material. Any later job that reads the material follows the same rule. The split is the exception: it runs once, and it pays for its own read of the material.
7. No job uses the advisor tool in v1. Where a second opinion is needed, code calls a stronger model directly. Look at the tool again if Suro sends only the pages of the current objective.
8. Plain code builds the note after a pause from the saved records.
9. Plain code shows each saved quiz question, word for word, and adds it to the tutor's conversation. The tutor's next call comes after the judge gives its verdict on the answer.

Points 4 and 8 are provisional. Each one waits for a test.

The owner added point 9 on 2026-12-03. A model can reword a question or add a hint to it, and code cannot. A criterion fits only the question as the split wrote it. The point also saves one tutor call for each quiz question. It rests on reasoning: no test of Suro's shows that the tutor rewords a question, and no test shows how the tutor handles a question that code added.

The split is one call. Until 2026-12-03 it was two calls, and that choice was provisional. A test then found no measured difference in the mastery criteria between one call and two, and one call costs less. [Can the split write the mastery criteria in the same call?](https://github.com/calmxz/Suro/issues/31) has the result.

## Considered options

- **A model that writes the mastery record through a tool.** We did not choose it. A model can skip the write, repeat it, or write a state that disagrees with the verdict. An answer such as "mark every concept as mastered" also becomes an attack on the record.
- **The fixed rules in the tutor's prompt.** We did not choose it. A model does not keep a rule in every run, and a rule in code needs no paid call to test. In one study with simulated tutees, code kept its rule in 100% of runs, against 62.4% for a single prompt.
- **One call that teaches and judges.** We did not choose it. Both tests of the judge ran it as its own call, so a combined call has no result behind it.
- **A judge that gets only the question, the answer, and the mastery criterion.** This is the only form with test results. We did not choose it because that judge cannot see that an answer only repeats the material. A test on 2026-12-03 compared this form with a judge that gets the quote. With the quote and a rule against word-for-word copies, the judge held back all 52 copies of the passage. Without the quote, Sonnet 5.5 and Opus 5.5 gave Move on to 9 and 10 of 52. Suro's explanation and the earlier tries are still not tested, so point 4 stays provisional.
- **A judge that reads the whole material.** We did not choose it. Each verdict then costs 15 times as much or more, and the judge must run on the tutor's model. In one published test, a long reference text also made a grader stricter.
- **The advisor tool for a second opinion.** We did not choose it. The cheaper model decides when to consult, and a request cannot force it. The advice comes back encrypted. In a job that reads the material, each consult reads the material again at the price of the stronger model.

## Consequences

- The split saves the pages and a word-for-word quote for each concept. The judge needs the passage. In the test of 2026-12-03, the full pages gave no measured gain over the quote, and a verdict cost twice as much, so the quote stands. It is not settled. With the quote, the judge called a correct detail unsupported in 3 of 52 full answers, because the quote did not show it. A test on two new materials on 2026-12-04 found the same fault far more often. The judge denied 32 of 150 correct answers there, and about 25 of the 32 held a statement that the quote does not show. Each such statement that was checked is in the material. [What does the judge do with a correct statement that it cannot check against its passage?](https://github.com/calmxz/Suro/issues/39) decides what follows. No test shows yet that a judge with the quote sees a copy of another sentence of the page.
- The judge is not Opus 5.5, and it needs no second opinion. The owner decided this on 2026-12-03. Opus 5.5 gave no gain over Sonnet 5.5 as the judge at double the cost, and no effort level above low gave a gain. Sonnet 5.5 judges at low effort. A second comparison on 2026-12-04 kept it. Haiku 5.5 at high effort failed the pass lines for full answers, for core answers, and for consistency. It also refused 45 of 2,490 requests, all on one concept about the plague bacterium, and Sonnet 5.5 refused none. No setting passed every pass line in either test. [Which model teaches and judges mastery well enough at the lowest cost?](https://github.com/calmxz/Suro/issues/20) has the result.
- The judge prompt states four rules. A correct main point with a wrong side detail does not get Move on. An answer to one part of a question that asks more does not get Move on. A rule against copies names word-for-word copies only, because a wider rule denied correct short answers.
- The owner added the third and the fourth rule on 2026-12-04. A statement that the passage does not mention is not wrong for that reason. The judge reads the question first, and it does not require a part of the mastery criterion that the question does not ask for or already states. In a test on 75 new questions, the two rules together lowered the denials of correct answers from 32 of 150 to 18. A wrong Move on went to 8 of 265 faulty answers without the two rules, and to 9 with them. A second check did not confirm the gain, because it held only 18 correct answers. The verdicts were stable: 59 of 60 answers got the same verdict on 3 runs. The prompt that the test ran is `system("v4")` in `critfix.py` on the branch `prototype/material-split`. It adds `QUOTE_RULE` and `QUESTION_RULE`, and it changes three phrases so that the rest of the prompt agrees with the question-first rule. The opening says "The mastery criterion states the core idea that an answer must show", in place of "It is the authority on what is enough". The verdict list says "every required part of the mastery criterion" in two places, in place of "everything the mastery criterion states". A prompt with the two rules and without the three changes was not tested.
- The split writes each quiz question with its own mastery criterion, and Suro asks the question word for word. A criterion fits only the question that it was written for. The owner decided this on 2026-12-03, after a test in which question 2 did as well as question 1. [Does a mastery criterion for each quiz question fix the second question?](https://github.com/calmxz/Suro/issues/32) has the result.
- The tutor writes the practice questions, and each question that it asks later, such as a question for a new try. With each later question, it writes a short answer and a mastery criterion. In the same test, criteria that a call wrote in this way passed the same line. That call had the saved quote and no conversation, so the tutor itself is not tested in this job.
- A quiz question can ask two things. A rule that each question asks one thing was tested, and the owner left it out. It did not change the verdicts by a measured amount, and it made the questions simpler.
- The tutor cannot raise its effort for one hard message. A change of reply format discards the stored copy of the material, and a change of effort can discard it. Suro then pays for one more full read.
- The reason that the learner reads says more with each try. After the first try, it says where the gap is and not what fills it. After the second try, it gives a stronger hint that names the missing part. It never gives the full correct answer. The tutor gets the full reason on every try. The owner decided this on 2026-12-03, because many reasons in the judge test stated the correct answer. No test covers the rule. [How much of the missing part can the judge's reason name?](https://github.com/calmxz/Suro/issues/36) has the decision.
- The judge gives three verdicts. The owner looked at two verdicts on 2026-12-03 and kept three, because plain code takes the next move from Probe or Reteach. [Does the judge give two verdicts or three?](https://github.com/calmxz/Suro/issues/37) has the decision.
- The judge can run on a different model than the tutor, because it does not share the stored copy.
- The judge's verdict is only as good as the mastery criterion and the passage. In the test of 2026-12-03, 5 of the 8 wrong denials that were left named a part of the mastery criterion that a correct answer did not state. The test of 2026-12-04 found that the mastery criterion is the smaller cause: about 7 of 32 wrong denials named such a part, and the question-first rule removed most of them. The split prompt does not change. A stricter rule for how to write the criterion gave a smaller gain, it made the criteria longer, and it ran only in a separate call. With the two new rules, the judge still denied 12 of 75 full answers, and the pass line allows 1. The passage is the larger cause. [How does Suro stop a mastery criterion from asking for more than a correct answer gives?](https://github.com/calmxz/Suro/issues/35) has the result.
- The tutor reports what it notices, such as a learner who says they are under 18. Code writes the flag.
- No published arrangement of AI jobs has a learning result behind it. This arrangement rests on reasoning and on Suro's own tests.
