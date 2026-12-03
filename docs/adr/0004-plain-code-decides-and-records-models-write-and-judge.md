---
status: accepted
---

# Plain code decides and records, and model calls write and judge

Suro divides its work between plain code and three kinds of model call: the split, the tutor, and the judge. Plain code is the only writer of the mastery record, and it applies the fixed rules of the session flow. A model call returns text or a verdict, and it never changes a record. We chose this because a fixed rule must hold every time, and because a learner's answer must not be able to change a record.

The decision was made on 2026-12-02 in [Which of Suro's AI jobs get their own model call, and which does plain code do?](https://github.com/calmxz/Suro/issues/29). That ticket holds the evidence and the points that are not verified.

## The names

These names are for the build. They are not glossary terms, because a learner meets only Suro.

- **Split**: the model call that turns a material into objectives, concepts, quiz questions, and mastery criteria. The split runs once for each material.
- **Tutor**: the model conversation that teaches. It explains a concept, asks the quiz questions, writes the other questions, responds to a verdict, and searches for a missing idea.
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

Points 4 and 8 are provisional. Each one waits for a test.

The split is one call. Until 2026-12-03 it was two calls, and that choice was provisional. A test then found no measured difference in the mastery criteria between one call and two, and one call costs less. [Can the split write the mastery criteria in the same call?](https://github.com/calmxz/Suro/issues/31) has the result.

## Considered options

- **A model that writes the mastery record through a tool.** We did not choose it. A model can skip the write, repeat it, or write a state that disagrees with the verdict. An answer such as "mark every concept as mastered" also becomes an attack on the record.
- **The fixed rules in the tutor's prompt.** We did not choose it. A model does not keep a rule in every run, and a rule in code needs no paid call to test. In one study with simulated tutees, code kept its rule in 100% of runs, against 62.4% for a single prompt.
- **One call that teaches and judges.** We did not choose it. Both tests of the judge ran it as its own call, so a combined call has no result behind it.
- **A judge that gets only the question, the answer, and the mastery criterion.** This is the only form with test results. We did not choose it because that judge cannot see that an answer only repeats the material. A test must compare the two forms before point 4 is final.
- **A judge that reads the whole material.** We did not choose it. Each verdict then costs 15 times as much or more, and the judge must run on the tutor's model. In one published test, a long reference text also made a grader stricter.
- **The advisor tool for a second opinion.** We did not choose it. The cheaper model decides when to consult, and a request cannot force it. The advice comes back encrypted. In a job that reads the material, each consult reads the material again at the price of the stronger model.

## Consequences

- The split saves the pages and a word-for-word quote for each concept. The judge needs the passage. No test shows yet that a quote of at most 60 words is enough for the judge.
- The split writes each quiz question with its own mastery criterion, and Suro asks the question word for word. A criterion fits only the question that it was written for. The owner decided this on 2026-12-03, after a test in which question 2 did as well as question 1. [Does a mastery criterion for each quiz question fix the second question?](https://github.com/calmxz/Suro/issues/32) has the result.
- The tutor writes the practice questions, and each question that it asks later, such as a question for a new try. With each later question, it writes a short answer and a mastery criterion. In the same test, criteria that a call wrote in this way passed the same line. That call had the saved quote and no conversation, so the tutor itself is not tested in this job.
- A quiz question can ask two things. A rule that each question asks one thing was tested, and the owner left it out. It did not change the verdicts by a measured amount, and it made the questions simpler.
- The tutor cannot raise its effort for one hard message. A change of reply format discards the stored copy of the material, and a change of effort can discard it. Suro then pays for one more full read.
- The judge can run on a different model than the tutor, because it does not share the stored copy.
- The judge's verdict is only as good as the mastery criterion and the passage.
- The tutor reports what it notices, such as a learner who says they are under 18. Code writes the flag.
- No published arrangement of AI jobs has a learning result behind it. This arrangement rests on reasoning and on Suro's own tests.
