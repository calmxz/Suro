---
status: accepted
---

# The learner settles a reading that the OCR does not confirm, and the page stays as it was read

On a scan or a photo, the model and the OCR both read the page. After the second reading, they can still disagree on a name, a term, a date, or a number. The review of the objectives then asks the learner. Each answer is a record of its own, and code puts it together with the page when it needs the text or the index. We chose this because the first reading never changes, so a fault in a correction cannot damage saved text. [Confirm a reading that Suro is not sure of](https://github.com/calmxz/Suro/issues/72) has the two builds that we compared, and the measurements.

The owner decided points 1 to 6, and 10, on 2027-01-02. The other points are the agent's part. This ends the open case of ADR 0013 on words inside a picture, and it builds the trial of ADR 0008 of 2026-12-11.

## The decision

1. **Suro asks only about a page that the OCR read.** On a page with real text, code never sees the words inside a picture, so nobody disagrees with the model there. Such an item stays not confirmed, with no question.
2. **The questions are on the review, and the learner can open them at any time during the session.** The list of unreadable pages comes before any AI call, so no disagreement exists then. Nothing waits for an answer. During the session, they open in a dialog over the conversation, which goes on behind it. Suro saves an answer also during a quiz and while it writes a reply: see [Correct a reading during the session](https://github.com/calmxz/Suro/issues/258). Such an answer reaches the tutor from the next objective on, because the saved first message of a conversation never changes: see ADR 0014. After a pause of an hour in its conversation, an objective gets a new first message, so the answer then reaches it too: see ADR 0022. The pause can also lie before the answer, or come while the learner works on another objective. The screen says which of these is true for the learner now.
3. **The screen shows 5 questions at a time,** with dates and numbers first, then names, then terms. An answered question stays in its place, and the learner can change it. "Skip all" closes the list, and says that Suro keeps what it read. "Show them again" opens it. A typed answer that is not saved stops "Skip all" and the start once. During the session, it stays when the learner closes the dialog, until a reload of the page.
4. **An answer corrects the index and the text layer only.** The instructions of the tutor and the judge do not change.
5. **The page stays as it was read.** The table `reading_questions` has a row for each question, and `answered_pages` gives the page with the answers.
6. **On such a page, an item of several words counts as found when each of its words is on the page, and the important ones stand close together.** The OCR can misread the word between a number and its unit, and a page can join two terms. The numbers must stand in their order with one of the words. An item with a word of a single letter, such as "Vitamin A", always needs its exact words. The owner decided the rule, and the closeness is the agent's part.
7. **The text layer gets an answer at its end.** No code knows which words of the OCR are the wrong ones, and a first version that replaced similar words deleted right ones.
8. **The picture is the part of the page around the line of the OCR that is most like the item.** With no similar line, it is the whole page. Each question has a link to the whole page, because the part is only a guess.
9. **An answer never replaces a newer one that the learner did not see.** Each request says which answer it replaces, as the learner saw it at the click. The server refuses it when it has another one by then. A request can hang and arrive after the learner has answered again, also from a screen that they left.
10. **When an answer fails after the learner left the session or the review,** a message says so on each screen, until the learner sees the readings again, deletes the session, or reloads the page. It shows only the latest failure.

## Considered options

- **Write the page again after each answer, and keep the first reading beside it.** Later code then gets the corrected text with no extra step, also in a search in SQL. We did not choose it, because the same facts are in several places that must stay in step.
- **Send pages with real text to the OCR too.** This is the fallback of the owner for point 1. On a real PDF of 26 pages, 28 of 108 items stayed not confirmed, and most of the 108 look like labels of graphs.
- **Tell the tutor and the judge about a correction.** This is the fallback of the owner for point 4. It changes tested instructions, so it needs a paid test.
- **Ask only when the OCR has a similar reading.** It left 10 of 15 questions on 14 photos, but only 303 of 430 planted wrong digits still brought a question.
- **Point 6 with no closeness.** It left 8 of the 15 questions. On 69 real pages, it hid about 19% of the wrong small numbers with the word beside them, and it hid "Vitamin A" on almost every page with the word "vitamin".
- **Open the questions of the session on a page of their own.** It gives large pages more room. We did not choose it, because the learner then loses their place in the conversation, and a reply or a refusal that comes meanwhile can get lost. The owner chose the dialog on 2027-01-02.
- **Let the last request win, with a time limit.** It needs no new field. A test showed that an answer from a slow connection then replaces a newer one without a word.

## Consequences

- After the last objective has started, a new answer reaches the tutor only after a pause of an hour in the conversation of an objective.
- An answer that hangs, while the learner changes the question to another answer and back to the one before, can still replace it. Nobody has seen this.
- A tab from before this change sends no answer that it saw, so its late answer can still replace a newer one.
- At the review, an answer that still waits for its turn behind another one is dropped without a message when the learner leaves.
- An answer while Suro starts an objective can come before or after Suro reads the index for its first message. The saved message shows which one Suro used.
- The tutor and the judge still look at the photo, and can misread it again. An answer mainly helps Suro to find a page.
- On 14 simulated photos, all 15 readings that Suro asked about were right. Most often, the OCR had missed or misread something. With point 6, 11 questions are left, and 409 of 430 planted wrong digits still bring a question. On 69 real pages, point 6 hides less than 1% of the wrong numbers with the word beside them. For 6 of the 11 questions, the learner sees the whole page, because the OCR has no similar line. Nobody has tried real phone photos or Filipino text: [Test the reading on real materials](https://github.com/calmxz/Suro/issues/102) does.
- Code that reads the text or the lists of `Page` directly misses the answers. The test `test_answered_pages.py` fails when a new file does this.
- The wrong word of the OCR stays in the text layer beside the answer.
- A date and the year in it, such as "March 1341" and "1341", are two questions. An answer on the year also corrects a date with no answer.
- An answer does not reach the concept layer of the index. If the split made the same mistake in the name or the quote of a concept, the tutor still gets it there.
- The sentence of the index keeps a wrong term that it writes with other capitals or another apostrophe than the list.
- The OCR service sends the place of each line. With an older version of the service, the learner sees the whole page.
