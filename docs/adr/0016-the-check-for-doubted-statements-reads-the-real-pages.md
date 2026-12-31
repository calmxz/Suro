---
status: accepted
---

# The check for doubted statements reads the real pages, and a failed check does not stop the teaching

When the learner starts an objective, one model call reads the pages of that objective and names each statement that it doubts. The call reads the real pages, in the file that the tutor reads. Suro saves the doubts and counts them, and the learner sees nothing yet. We chose the real pages because a figure or a table can hold a statement, and because a reading error of a text recognition can look like a mistake of the material.

The build of [Name the doubted statements of an objective](https://github.com/calmxz/Suro/issues/60) made these choices on 2026-12-20. The owner decided points 1 to 4 on that day. The other points are the agent's part, and the owner has not confirmed each one. Every rule is a trial, as every rule of ADR 0006 is. No paid test ran before the build.

## The decision

1. **The check reads the real pages.** It gets the upload of the tutor's conversation, so it needs no second upload. This closes the point "Whether the check reads the pages as images or the text layer" of ADR 0006.
2. **A failed check does not stop the teaching.** The tutor's first call follows a check that was refused, was cut off, or gave a broken reply. Suro saves that failure, and the report shows it as a failure and not as zero doubts.
3. **Plain code decides that two doubts name the same statement.** The check and the tutor each give a statement in the exact words of the page. Two doubts name the same statement when they have the same page, and one text contains the other. Code ignores case, spaces, and punctuation for this. This is the build's answer to a limit that ADR 0006 names. Suro saves the page and the words of each doubt as the model gave them, and the report applies the rule. So a change of the rule needs no change of the saved records.
4. **The report is a command.** `uv run python -m suro.doubt.doubt_report` prints the counts and the cost. Suro has no admin page yet, and the ticket allows no new screen.
5. **The check runs once for an objective.** Suro saves one record for each check that got a reply, apart from the records of its doubts. A start that runs again after a failed tutor call makes no second check. A check whose call ended with no reply leaves no record, and it runs again at the next start. A reply that broke off counts as no reply. A next start exists only when the tutor's first call also failed. After a start that worked, the objective has no check, and the report says "failed": see point 15.
6. **Code keeps a doubt only on a page of the objective.** The tutor's file also holds the pages of the earlier concepts that the objective builds on. The check's message names the pages of the objective, and code drops a doubt on any other page.
7. **The cost of the check is counted for a material, and its ledger line keeps the objective.** Until 2026-12-22, a line had a material and no objective. The report matches a check with no record by its objective.
8. **The tutor's reply has one new field, for each statement that it doubts.** A conversation keeps the reply format of its start, so an earlier conversation has no such field. The field for a page that the tutor lacks is not built yet.

9. **The tutor marks a doubted statement, and does not warn the learner about it.** The instruction for the new field says so. The owner decided this on 2026-12-20, after the build. It is the rule "The tutor does not warn in its own words" of the spec. Until the source search exists, the learner gets no warning about a statement that the tutor doubts.

10. **The check runs beside the tutor's first call, and not before it.** The two calls do not depend on each other, so the learner does not wait for the check. The owner decided this on 2026-12-20, in [Decide when the check for doubted statements runs, and its time limit](https://github.com/calmxz/Suro/issues/119). The paid run of the build measured 5 to 8 seconds for the check, and 12 to 14 seconds until the tutor's first words. Because of this choice, the tutor's first call cannot read the doubts of the check. [Run the check for doubted statements beside the tutor's first call](https://github.com/calmxz/Suro/issues/123) built it.
11. **The check has a time limit of 10 minutes.** The owner decided this on the same day. The other calls keep 20 minutes. The check stops at 16,000 output tokens, so a full reply takes an estimated 1.5 to 4.5 minutes, and the limit is about twice that. No run measured a long objective. A shorter limit can cut a check that would have ended: the call is paid, and by point 5 the check does not run again after a start that worked. A check that reaches the limit has no reply, so by point 5 it leaves no record, and the report says "failed": see point 15. The same ticket built this limit.

The owner decided points 12 to 14 on 2026-12-21, for the build of point 10.

12. **The learner's step ends with the tutor's reply.** The check continues in its own background task, as a judge call does (ADR 0015, point 2). The learner never waits for the check.
13. **A check continues when the tutor's first call fails.** Suro saves its record. The call is paid, and the record stops a second check at the next start.
14. **Point 5 stays.** Only a check with no reply runs again, and only at a next start. A next start exists only when the tutor's first call also failed. A start makes no second check while a check of the same objective still runs.
15. **The report reads the ledger for a check with no record.** The owner decided this on 2026-12-21. An objective with no record of a check that has a ledger line of a check is "failed" in the report, with the stop reason of the last such line: `suro:no_reply` or `suro:broken_off`. This is how a check that reached its time limit ends as a failed check. The report does not tell the time limit apart from a lost connection. The rules of the save do not change, so point 5 stays. "Not run" is left for an objective with no record and no ledger line.

16. **The instructions say how to check, and not only what to name.** The owner wanted the check on Sonnet 5.6, and the agent wrote the new text on 2026-12-31. With the old text, Sonnet 5.6 missed an error at the end of a range in each of 9 calls, at every effort level. A summary of its thinking showed that it had looked at that comparison and accepted it. The new text tells it to work out each calculation again, to compare each sentence with the numbers of its table, figure, or example, and to test the first and the last value of a range. It also says that a statement is false when the numbers on the pages contradict it. With the new text, Sonnet 5.6 at medium effort found that error in 3 of 3 calls. In three texts with 11 planted errors, read twice, it found 21 of 22. With the old text, it found 19, and Sonnet 5.5 at high effort found 20. No setting named a correct statement in those texts. On real pages, it names more statements than Sonnet 5.5 did: 8 and not 2 for one objective on economics, where the numbers on the pages contradict 7 of the 8. For one objective on Rizal, it named 6 and not 3. Sources support 4 of the 6, and probably a fifth, and none settled the last one. So no false alarm is proven, but one objective of each kind does not show how often a false alarm comes. The new text also leaves out "from your own knowledge", and it asks the model to be convinced that a statement is false. The tutor's field for doubted statements keeps its old text, so the two now differ. No test compared them. [Compare Sonnet 5.6 at several effort levels for every job](https://github.com/calmxz/Suro/issues/210) has the results.

## Considered options

- **The text layer for the check.** It costs fewer tokens, and the judge's passage uses it. We did not choose it. It has no figure and no table layout. After Suro gets a text recognition for scans, a reading error would look like a mistake of the material.
- **A failed check fails the start.** The learner would start again, and the check would run again. We did not choose it, because the check decides nothing in this ticket, and a new failure text is a change of a screen.
- **The page alone decides that two doubts name the same statement.** It counts too few marks of the tutor on a page that has two doubted statements.
- **The tutor reads the list of the check's doubts and gives a number.** It is the most exact option. We did not choose it, because it changes what the tutor knows while it teaches, and a later ticket designs that.
- **Two documented queries as the report.** They need no code. We did not choose them, because the rule of point 3 is hard to write in SQL.

## Consequences

- The learner no longer waits for the check before the tutor's first words. The paid run of 2026-12-20 measured a wait of 5 to 8 seconds for an objective of 3 or 4 pages, with the check before the tutor.
- A check can still run while the learner's next step runs. The budget is checked when a step starts, so the next step can start before the cost of the check is in the ledger. The owner's budget can go over by the cost of one check.
- A cancelled check no longer fails the start. Its cost is in the ledger once, and it saves no record.
- The server can stop during a check after a start that worked. The check then leaves no record, and it does not run again, because no next start comes. The report says "failed" for the objective when the ledger has the line of the check. The ledger line is lost too if the process ends before the line is written, and then the report says "not run".
- When a change replaces the objective of a check, the ledger line stays with its cost and has no objective any more.
- A ledger line from before 2026-12-22 got its objective in the migration, if its material had one taught objective. Otherwise it has none, and the report says "not run" for an objective with no record.
- The check pays for the pages of the objective at the full input price, because it does not share the tutor's stored copy.
- The rule of point 3 can miss a match when the tutor and the check quote different parts of one sentence. The report lists each mark of the tutor that has no match, so that the owner can read them.
- The report counts the marks that the check did not name only for an objective whose check gave its doubts, and only on the pages that the check read. After a failed check, every mark would count, and the number would say nothing about the check.
- A check can be paid and leave no record: the server stops during the call, or the database refuses the save at every try. The ledger still has its line. The check then runs again only at a next start.
- In the form with two calls, a mark in the rating call is lost when the second call fails. The rating turn is lost in the same way.
- A short quote of the tutor matches any doubt of the check on the same page that contains it.
- A check that failed never runs again for its objective. [Act on a doubt of the judge or the tutor](https://github.com/calmxz/Suro/issues/104) decides what a failed check means for the quiz.
- Since 2026-12-22, the check also runs when the learner skips the teaching and goes to the quiz of an objective, beside the quiz. The owner decided this: see ADR 0020. In point 5, such an objective has no next start, so a check with no reply does not run again.
