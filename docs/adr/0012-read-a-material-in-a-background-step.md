---
status: accepted
---

# Read a material in a background step, and open PDFs with pypdf

When the owner gives a material, the server checks it, records the step, and answers at once. The copy, the upload, and the split then run in the background, and the learner app asks for the state of the material until it is ready. We chose this because a split of 46 pages writes about 27,000 tokens, which takes minutes, and a browser can stop waiting before the reply.

The owner decided points 2 to 4 on 2026-12-16, at the start of the work on [Give Suro a PDF or a text and see its objectives](https://github.com/calmxz/Suro/issues/56). Point 1 is the agent's part.

## The decision

1. **One step at a time.** One short transaction locks the learner, checks the owner's budget, and records the start of the step. A step that a server stop cut off expires after 1 hour. Since 2026-12-16, it expires after 2 hours: see ADR 0013.
2. **A split that breaks a rule is saved.** Code checks each split against the numbers of the session flow, and saves the broken rules with the material. Code refuses only a reply that it cannot use. The numbers are trials, so the list shows how often each one breaks.
3. **pypdf opens the PDF.** It counts the pages and finds a password.
4. **A local folder holds Suro's own copy,** behind `server/suro/outside/`, until the deployment moves it to Google Cloud. Of a damaged PDF, it is the repaired copy, so that every part of Suro gives a page the same number.

## Considered options

- **PyMuPDF.** The owner asked for it first. We rejected it because its license is AGPL 3.0 or a paid one from Artifex. AGPL asks for the source of a service that people use over a network, and Suro can become a product with closed source. pypdf has the BSD license.
- **Refuse a split that breaks a rule.** We rejected it because the owner then pays for a second split over a number that is still a trial.

## Consequences

- The server must keep running after it answered the request. On Cloud Run, the processor can be slowed between requests. Nothing was tested there, so the deployment must check it. On 2026-12-27, a split of 4 minutes finished on Cloud Run with no open request, with instance-based billing: see ADR 0030.
- Suro refuses every encrypted PDF, also one that opens with no password, because Anthropic's API accepts none.
- On 2026-12-16, a 6-page PDF cost $0.15 and a text of 1,600 words cost $0.09. Neither split broke a rule.
- An AI call can break off after its reply started. The ledger then holds the input count, and an estimate of the output at one token for 3 characters, and it marks the line. The owner approved this on 2026-12-16. Hidden thinking can be missing from the estimate, so the line can be too low.
- Suro refuses a PDF of more than 600 pages before the upload, because Anthropic's API accepts no more in one request. This is not Suro's own page limit, which waits for the measurement of real sessions.
- Since 2026-12-27, the screen names what Suro does: it checks the pages, or it writes the objectives. See [Show the current step while Suro reads a material](https://github.com/calmxz/Suro/issues/185). The saved status "splitting" marks the second one, also in the first try. So a split that a server stop cut off no longer fails the material after 2 hours: the learner can try only the split again, and the reading is not paid twice.
- The screen says that the reading can take a few minutes only when Suro reads more than 10 pages, without the pages that the learner left out. In the ledger of 2026-12-27, 26 materials of up to 6 pages took 25 to 96 seconds, and one of 26 pages took 233 seconds. No material was between 6 and 26 pages, so the number is an estimate. Since 2026-12-28, all pages count until Suro knows which ones it can read, because the OCR of ADR 0031 can take minutes before that.
- Since 2026-12-27, any first split that breaks leaves the check of the pages in place, as a refused one does. See [Keep the paid check of the pages when the first split breaks](https://github.com/calmxz/Suro/issues/194). The learner can try only the split again, also when a server stop cancels the split. The saved status decides this at the end of a step that broke: "reading" becomes "failed", "splitting" becomes "refused", and any other status stays. So a repeated write changes nothing, and a split that is already saved stays. When the database did not save "splitting", the running step still knows that the pages are read. The check is lost only when the end of the step is not saved either, because the server crashes or the database stays down.
- A split that reaches the output limit shows that the material is too long, with no "Try again", because a new try would probably end in the same way. The check of the pages does the same. The owner chose this on 2026-12-27 over a "Try again" with advice beside it, which needs one more saved state.
