---
status: accepted
---

# The learner has the final say on a disputed statement

When Suro doubts a statement of the material, it searches for a source and shows the learner a warning. The learner then chooses the version that Suro uses: the material's version, the version of a source or of Suro, or the learner's own correction. We chose this because the material, a source, and the model can each be wrong, and the learner is the one who can ask a teacher.

The decision was made on 2026-12-07 in [What does Suro do when the judge believes that a statement of the material is false?](https://github.com/calmxz/Suro/issues/42). That ticket holds the full rules and the points that are not tested.

## The decision

1. A statement of the material brings no penalty in an answer that the learner wrote before they took another version.
2. Suro warns with a checked source, and also with none. With none, the warning says that Suro could not confirm the statement. A fix from the model then carries the label "Suro's suggestion".
3. The choice is about one statement. The rest of the material stays as it is, and the material still sets the scope of what Suro teaches and checks.
4. Plain code saves the statement, the versions, and the choice in the records of the session. The tutor and the judge get the learner's version from then on.
5. No earlier verdict changes, and the learner can change the choice later.
6. Suro does not wait for the choice. Until the learner chooses, the material's version stands.
7. The warning is the same when the judge doubts the statement in an answer and when the tutor doubts it while it teaches. Suro warns once for a statement.

Every rule is a trial. No test ran.

## What v1 builds

The owner sorted the parts of this decision on 2026-12-07, and the decision stays accepted. The owner changed the sorting on 2026-12-09, and the next section has the change.

- **In v1:** point 1, the warning of point 2 with a checked source, and one warning for each statement. Suro saves the warning card. With no source, Suro gives a neutral warning and suggests that the learner ask their teacher. Suro keeps teaching and checking the material as written, and the warning card says so, because an answer with the source's version can count as an error.
- **How point 1 holds in v1:** for a statement that the judge's own pages state, the judge gives its verdict both ways, and code takes the one that does not count the statement. A rule in the judge's prompt alone did not stop the judge in a test.
- **After the testers:** the learner's choice in points 3 to 6, the fix with the label "Suro's suggestion", and the card for a statement that the tutor doubts. In v1, the tutor warns in its own words.

A part is in v1 only if the spec has nothing to write without it. The ticket has the full list.

## The check for doubted statements, since 2026-12-09

The owner decided this on 2026-12-09, as a trial. No test ran. [The owner's reading of the review before the spec](https://github.com/calmxz/Suro/issues/1#issuecomment-7549436530) has the record. The owner's goal: no quiz and no final assessment runs with a possible mistake of the material.

1. When the learner opens an objective, a check reads the pages of that objective. It names every statement that the model doubts, and it runs before the first teaching call of that objective.
2. Every doubt is checked with a source before the learner sees it. Suro searches for a source for each doubted statement, and the search ends in one of three ways. A checked source gives another version: the statement gets a card. A checked source confirms the material: the doubt is closed. The learner then sees nothing, unless Suro showed the doubt before. In that case, Suro tells the learner that the earlier flag was wrong and that the material is right. No checked source settles it: the learner gets a short note.
3. The session continues while a card is open. Suro has no state for a session that waits.
4. The learner sees the card when they reach the concept of that statement. The card shows the correction and asks for one of three choices: keep the material's version, take the correction, or write their own correction.
5. No question on that concept runs until the learner chooses. That covers a practice question, a quiz question, a question for a new try, and a question of the final assessment. The other concepts of the objective stay open.
6. The tutor, the judge, and the question writer use the version that the learner chose.
7. The judge is the net for a mistake that the check missed. When the judge doubts a statement of the material in an answer, and the statement has no card, Suro gives no verdict on that answer and searches first. With a checked source, the learner gets the card and chooses a version, and Suro then asks a new question on the concept. With no checked source, the verdict comes, and it does not count the statement.
8. The note says that the statement might be a mistake, and that Suro could not confirm it. It gives no correction. It has one optional control, "Write my own correction", and nothing waits for it. Its words do not assume that the learner is a student, so it does not say "ask your teacher". The note is the same after a doubt of the check, of the tutor, and of the judge. After the judge's doubt, it comes with the verdict of point 7. Suro shows the note, and the message that the material is right, as a notification or as a card. The owner left that form open, and wants no interruption of the teaching for either one.
9. The tutor does not warn in its own words. When the tutor doubts a statement of the material while it teaches, it marks the statement in a field of its reply, and code runs the same search. A checked source gives the same card. The owner's words: "if it comes from its own knowledge, maybe we can err on the side of caution and search about it". The tutor's field stays in v1: the owner confirmed it at the end of 2026-12-09, after the agent proposed to move it back. The thin path counts how often the tutor marks a statement that the check did not.

The owner decided points 7 to 9 later on 2026-12-09, after a side agent's note on point 7. One rule stands behind points 2 and 8: a correction needs a checked source, and a note that Suro could not confirm a statement needs none. A first form of that rule showed the note only after the judge's doubt, and nothing after a doubt of the check or of the tutor. The owner corrected it on the same evening: a doubt with no checked source is still shown, as a possible mistake that Suro could not confirm. The owner then decided three more parts: the learner can write their own correction from the note, Suro says that the material is right when it showed a doubt that a source then disproves, and both come as a notification or a card.

10. A quiz question is written late where the learner changed a version. After the learner takes the correction or writes their own, Suro does not use the saved quiz questions of that concept. The questions of that concept are written when its quiz starts, with the version that the learner chose, each with its own mastery criterion. Every other concept keeps the quiz questions that the split wrote at the upload. After "keep the material's version", nothing changes.
11. The judge's prompt gets one more rule: where a mastery criterion and the learner's version of a statement disagree, the learner's version wins.
12. The learner starts the quiz of an objective. When the teaching of the objective ends, Suro says so, and the learner starts the quiz or asks more first. If a card of that objective is still open, the learner settles it at this moment. The card still appears first at the concept, while Suro teaches.
13. The final assessment does not open while a card is open.

The owner decided points 10 to 13 last on 2026-12-09, after two notes of a side agent. The split writes each quiz question and its mastery criterion from the material at the upload, so they would still carry the material's version after the learner took another one. The owner's idea: a question that is written after the doubts are cleared cannot carry the old version, and the learner chooses when the quiz starts. Suro does not write every quiz question late, because every test of the judge used the questions of the split, and a writer at the start of each quiz costs one call for every quiz. A first form of point 10, a model call that rewrites the saved questions after the choice, was replaced on the same evening. Point 10 covers the concepts of the statement's page. For a concept of another page that builds on the statement, point 11 is the only guard. The agent proposed the writer of the late question: the tutor's job that writes a question for a new try, with its short answer and its mastery criterion. The owner did not confirm that part by itself. No test covers the late question or the rule of point 11. The build tests both on a material with a planted mistake: after the learner takes the correction, an answer with the corrected value gets Move on, and an answer with the old value does not.

A side agent's note on the same evening listed the parts that these decisions moved into v1. The owner then confirmed two of them. The verdict of point 7 waits in v1, because the owner wants no Move on that rests on a mistake of the material. And the third choice, the learner's own correction, stays in v1: a source from the internet and the learner's own subject or teacher can differ, so the learner must be able to give their own version.

What this changes in the decision and in the sorting above:

- **The learner's choice is in v1.** Points 3 to 5, the saved version, and the three choices are no longer after the testers. So the consequence below on the material's old version holds in v1: after the learner takes another version, the old version counts as an error in a later answer.
- **Point 6 changes for a statement with a card.** The questions on its concept wait for the choice. The session does not wait, and a session cannot be complete while a card is open.
- **Point 2 holds in a new form.** Suro warns with a checked source, and also with none. With none, the note names a possible mistake, and it gives no correction.
- **The fix with the label "Suro's suggestion" has no use in this check,** because it is a fix with no source.
- **The search before the verdict is in v1 for one case:** a statement of the material that the judge doubts. For a statement that the learner added, the verdict still comes first.
- **The tutor's field for a doubted statement is in v1.** The line above that the tutor warns in its own words has no more use.
- **The neutral warning with no source stays,** for a doubt of the check, of the tutor, and of the judge, in words that do not assume a student.
- **The sentence above that Suro keeps teaching and checking the material as written holds until the learner chooses.** After the choice, Suro teaches and checks the version that the learner chose, by point 6.

A gap that the owner knows: for a real mistake with no checked source, the learner gets the note and no card. The quiz then runs on the material's version, and an answer with the mistake can get Move on.

The owner decided these points on 2026-12-11, as trials. No test ran.

- Suro does not search for a source on the learner's own correction by itself. The owner's reason: the correction came from the learner. The owner gave two ideas with this answer, and decided both later on the same day. The card has one fixed sentence in v1. It says that Suro teaches and checks with the version that the learner chooses, so a wrong version can affect their progress. The build writes its words. A control that the learner selects, to make Suro search for a source on their own correction, is built after the testers. Nobody has designed what Suro does when a source disagrees with the learner's own correction.
- In the case of point 7, the answer that got no verdict does not count as a try. Code counts a try from a verdict, and Suro gave none. The new question on the concept is the try. The owner's view: the material is solid before a practice question, a quiz, or the final assessment, because the check of point 1 runs first. Point 7 stays the net for a mistake that the check missed.
- When the judge doubts more than one statement in one answer, a statement of the material comes before a statement that the learner added. Suro searches for the statement of the material, and the verdict waits for it by point 7. The statement that the learner added gets no search for that answer.
- When the judge doubts more than one statement of the material in one answer, Suro searches for each of them. This is the only case where one answer gets more than one search in v1. The limit of one search for an answer stays for a statement that the learner added. The owner's reason is the goal of this check: no Move on rests on a mistake of the material. The agent recommended it and expects the case to be rare. No test counted it.
- The name of a concept stays as the split wrote it, after the learner changed a version of its statement. The agent gave the reason with the choice: a name is a label of the topic, and it rarely holds the value. This closes that point of the list "Not decided" below.
- The note of point 8, and the message that the material is right, come as a small card in the conversation, at the concept of the statement. The card needs no action, and the teaching continues. v1 has no list outside the conversation for them. This closes the form that point 8 left open.
- Since 2026-12-11, the term "disputed statement" covers both kinds: a statement with a checked source, and a statement that Suro could not confirm. The owner's view: both come on a card, and the only difference is that one has evidence. The rules do not change. The correction, the three choices, and the wait of the questions hold only for a card with a checked source. `GLOSSARY.md` has the term.

The owner decided these points on 2026-12-14. Each one is a trial, as every rule of this decision is. No test ran.

- The correction on a card is the checked answer of ADR 0005, which the writer wrote and the checker confirmed. Suro adds nothing of its own to it. Under it, the card shows the exact quote of the source open, with the link, the site name, and the date. So the learner needs no control to compare the two versions. The owner's words: "as long as its quoted", and "we can work with exact quote and the citation already there". This confirms the part of the list below on the correction, with one change: on this card, the quote is not closed. ADR 0005 has that change. The alternative was that the model writes the correction in its own words, with the source as support. The model can then add a claim that the source does not state. The agent gave the limit with the choice: on this card, the learner sees one block of a page, of one or two sentences, with no control.
- Plain code matches the page of a statement to the concepts that use that page. The card appears once, at the first of those concepts that the learner reaches. This confirms the part of the list below on the page of a statement, and it makes point 4 above exact. The card gets one line that names each other concept that uses the page, such as "Page 12 is also used for: the cardiac cycle". Plain code writes the line from the record of the split. The line does not say that the statement affects those concepts, because code knows only that they share a page. The line was the owner's idea. The alternative was a model call that decides which concept the statement belongs to. It is more exact, and it adds a call that no test covers, for each card. The agent gave the limit with the choice: the card can come one concept early.
- While the card is open, no question runs on any concept that uses the page of the statement. This widens point 5 above, which holds the questions on the concept of the statement: code cannot tell which concept of the page that is. Point 5 also says that the other concepts of the objective stay open. That now holds for the concepts that do not use the page. The agent gave the limit with the choice: a concept that the statement does not touch waits too. Point 12 settles the card before the quiz, so the wait shows mostly at a practice question on a later concept of the page. The agent wrote one more line into the rule, and the owner did not confirm it by itself: if the card is still open when the learner reaches a later concept of the page, Suro shows the same card there. That is the saved card, and not a second warning.
- Suro searches once for a statement: one search, with its two attempts. A statement that the check already searched gets no second search when the tutor or the judge doubts it, and Suro uses the saved result. After a note, the verdict comes and does not count the statement, as in point 7. After a source that confirmed the material, the material stands, and the statement brings no penalty. This confirms the last part of the list below. It extends a rule of 2026-12-07 in [What does Suro do when the judge believes that a statement of the material is false?](https://github.com/calmxz/Suro/issues/42), that a statement with a saved card gets no second search and no second warning. The rule now also holds for a statement with a note, and for a doubt that a source closed. The alternative was a new search at each doubt. It uses one of the month's free searches each time, and the learner waits for the verdict each time. The agent gave the limits with the choice. A second search in other words can find a source that the first one did not. And no record says how plain code tells that two doubts name the same statement: the check, the tutor, and the judge each word a statement themselves. The build settles that.

Parts that came from the agent, and that the owner has not confirmed:

- A separate model call makes the check, so no tested call changes. Its doubt only picks what Suro searches for.
- The correction on a card is the version of the checked source.
- The searches run while the learner starts the objective. A card must be ready before the tutor teaches the concept of its statement.
- The tutor gets the statement and the source when it teaches that concept, so it does not teach the doubted version as a plain fact.
- Plain code matches the page of a statement to a concept. Suro warns once for a statement, at the first concept of that page that the learner reaches.
- One list outside the conversation, such as "Checks on your material", holds the notes and the messages, and a card comes into the conversation only when a question waits. The owner said that a notification or a card is fine, and did not choose this list.
- Suro searches once for a statement. A statement that the check already searched gets no second search when the tutor or the judge doubts it.

Not decided:

- The words of the note of point 8.
- How long the learner waits for a verdict in the case of point 7. No test measured the wait.
- The name of a concept after the learner changed a version of its statement. The split wrote the name from the material.
- What decides that a source confirms the material or gives another version. No test covers that judgment.
- Whether the check reads the pages as images or the text layer of ADR 0008. A reading error of the OCR can look like a mistake of the material. Decided on 2026-12-20: the check reads the real pages. See ADR 0016.
- A limit on the number of searches for one objective or one material. A narrower check, only for a statement that a mastery criterion rests on, is the fallback if the build counts too many.

The owner decided two other forms first and changed them in the same reading. A check of the whole material after the upload is a call on the whole material at every upload, which ADR 0008 keeps out of v1. A session on hold until the learner chooses annoys the learner.

## Considered options

- **The material always wins.** Suro teaches and checks the material as written, and nothing changes what counts as right. We did not choose it because a learner who knows of an error in the material would be held to that error.
- **A checked source wins.** We did not choose it. The checks show that a page states a fact. They do not show that the page is right where it disagrees with the material.
- **The judge's own knowledge wins.** We did not choose it. In a test, the judge called a statement of the material incorrect, and a rule in its prompt did not stop it. The model can be the one that is wrong.
- **A warning with a checked source only.** We did not choose it. The sources policy of 2026-11-29 already warned with no source and told the learner to ask their teacher. The owner kept that warning and added the model's suggestion to it.

## Consequences

- The learner's version can be wrong, and Suro then teaches and checks that version. Suro's terms carry the notice that a fact in an answer can be wrong.
- After the learner takes another version, the material's old version counts as an error in a later answer. The owner approved this with a doubt, so it is the first rule that the build checks on real answers.
- The records of a session can hold a statement that differs from the material. Every call that teaches or judges that statement needs the learner's version, and the note after a pause carries it too.
- A warning with no source rests on the model's own knowledge. No test shows how often such a warning is a false alarm.
- When the judge doubts a statement, the search runs before the verdict, so the learner waits for that verdict. ADR 0005 has the order, and ADR 0004 has the new parts of the judge's reply. This order is built after the testers. In v1, the verdict comes first, the search follows as a card, and it does not change the verdict. See ADR 0005. Since the reading of 2026-12-09, one case differs in v1: for a statement of the material, the verdict waits for the search. Point 7 of the section on the check has it.
