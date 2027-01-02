---
status: accepted
---

# Ask about unreadable pages before any AI call, and send them blank

Plain code reads the text of each page first, and decides which pages Suro cannot read. Suro then asks the learner about those pages, before it uploads the material or calls the AI. We chose this order because a material that needs a correction then costs nothing.

The owner decided points 1 to 3 on 2026-12-16, at the start of the work on [Check the reading of each page and build the index](https://github.com/calmxz/Suro/issues/57). Points 4 to 7 are the agent's part.

## The decision

1. **Code decides that a page is unreadable** in two cases. The page has a picture or a drawing, and fewer than 20 letters or digits. Or more than half of its characters are broken. A page with no text, no picture, and no drawing is empty, and Suro does not list it.
2. **To replace pages, the learner gives a corrected file or text** for the whole material. Suro does not merge single pages.
3. **When the learner continues, the uploaded file has a blank page in place of each unreadable page.** The page numbers stay, the prompt of the split stays, and the model never sees those pages. Suro's own copy stays complete.
4. **A pasted text follows the rule on broken characters too.**
5. **The reading check runs before the split.** When the first reading fails, the material fails, and nobody pays for the split.
6. **A failed second reading does not fail the material.** Suro keeps the first lines, and marks the items that code did not find as not confirmed.
7. **Code removes the left-out pages from the split.** A concept that is only on left-out pages is not saved.

## Considered options

- **List every page with almost no text.** The rule is simpler. We rejected it because an empty page or a page that says only "Part II" then stops the learner with a question.
- **Let the learner upload only the missing page.** We rejected it for now, because it needs more screens and a new check of the added page.
- **Tell the model to skip the pages.** We rejected it because the tested prompt of the split changes, and the model can still use what it saw.
- **One stored copy for the reading check and the split.** It is not possible. Anthropic's documentation says that a change of the output format makes the stored copy invalid, and the two calls have different formats.

## Consequences

- A step can make three AI calls of up to 20 minutes each, so it now expires after 2 hours. This changes point 1 of ADR 0012.
- A material that waits for the learner holds no step, and it does not expire.
- A nearly empty page with a painted background or a ruled line is listed as unreadable, because the background counts as a drawing.
- A scan with poor hidden text from the scanner passes as readable until the OCR of [Read page photos and scans](https://github.com/calmxz/Suro/issues/71).
- A page whose only content is a note, a stamp, or a filled field counts as a page with a picture.
- A PDF font with no character map can give ordinary but wrong letters. Suro does not list such a page, because the model still reads it correctly. Code finds few of its items, so the page costs a second reading, and code cannot search its text.
- The lines of all pages must fit in one reply. By a rough calculation from the real run, a material of more than about 200 pages does not fit. Suro then says that the material is too long, after it paid for that call. The page limit stops it earlier, when the owner confirms it in [Measure real sessions and confirm the three limits](https://github.com/calmxz/Suro/issues/61).
- A started step makes its calls without a new check of the budget, so it can pass the limit. The spec accepts this.
- Only code reports an unreadable page. The model does not report one yet.
- Unused data of a left-out page can stay inside the uploaded file, such as a bookmark or the bytes of a shared picture. No page shows it.
- A footnote number that the PDF joins to another number causes a second reading that was not needed.
- **The words inside a picture cause false disagreements.** The text layer does not have them. The prompt says to take items only from the text, but the model also copies labels of a graph. Such a page costs a second reading, and a correct item can stay not confirmed. [Confirm a reading that Suro is not sure of](https://github.com/calmxz/Suro/issues/72) must look at this first, or Suro asks the learner about correct readings.
- Code checks the four lists of a page and the numbers in its line. It finds a wrong name or term that is only in the line when the model also puts it in a list, as the prompt asks.
- When the database fails while Suro saves the first reading, the material fails and that paid reading is lost. Its ledger line stays.
- The reading check uses the API's fallback, as every AI call does. The spec names the fallback for the split, the tutor, and the judge, and does not name the reading check.
- One real run on 2026-12-16 used a PDF of 6 pages. The first reading disagreed with the text on 4 pages. After the second reading, 5 terms on one page stayed not confirmed. All 5 are labels of the graph on that page, so the reading was right. The log does not show the items of the other 3 pages, so their cause is not known. The first reading cost $0.05, the second one $0.03, and the split $0.11.
- Since 2026-12-28, the OCR of ADR 0031 reads the listed pages of a PDF first, and also a scan with poor hidden text. Suro asks only about a page on which the OCR finds almost no text. The learner can use such a page as a picture, and the model then sees the real page.
- Since 2027-01-02, the review asks the learner about an item that is not confirmed on a page that the OCR read. A page with words inside a picture brings no question: see ADR 0037.
