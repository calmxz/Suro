---
status: accepted
---

# The tutor reads the pages of the current objective and an index of the material

A tutor call does not read the whole material. It gets the pages of the current objective, the pages of the earlier concepts that the objective builds on, and an index of the material. When the tutor needs another page, it names the page, and plain code adds it. We chose this because the whole material on every call costs more than the learner allowance covers, and because a pause over 5 minutes pays for the whole material again.

The owner decided this on 2026-12-08, in [the review before the spec](https://github.com/calmxz/Suro/issues/1#issuecomment-7513991563). That comment holds the figures and the points that are not tested. The decision replaces "on every turn" in ADR 0001, and it changes point 6 of ADR 0004. It is a trial, and no test ran.

The owner added to the decision on 2026-12-09, as a trial, in [a second comment on the map](https://github.com/calmxz/Suro/issues/1#issuecomment-7538054535). Suro keeps the text of each page, code uses that text to find pages and to check the index, and one call on the whole material is a fallback that Suro adds only if those ways do not perform as well as expected. See "Added on 2026-12-09" below. No test ran.

## The decision

1. A tutor call gets the pages of the current objective, and the pages of the earlier concepts that the objective builds on. The split records those links.
2. Every tutor call also gets the index of the material. The index has two layers:
   - **The page layer.** For each page: one line on what the page says, and its names, terms, dates, and numbers. The reading check writes it.
   - **The concept layer.** Each objective and concept, with its pages, its quote, and the concepts that it builds on. The split writes it.
3. Suro builds the index once, when the learner gives the material.
4. Suro numbers the pages itself. A page is a position in a file, a photo is one page, and pasted text counts 500 words as a page.
5. The tutor names a page that it lacks in a field of its reply, by page or by concept. Plain code adds the page and runs the call again. A limit on the added pages of one call bounds the cost.
6. The split and the reading check still read the whole material.

"Index" is a name for the build, like the names in ADR 0004. It is not a glossary term, because a learner meets only Suro.

## Added on 2026-12-09: the text layer, and more than one way to find a page

The index alone has three faults. An index line can leave out a detail. A model can misread a scan and not report it. The tutor can answer without a request for the page. The owner decided the points below so that Suro does not depend on the index only, and so that a scan and a photo are covered.

1. **Suro keeps a text layer for every page.** The text layer is the text of each page of a material. For a PDF page with real text, plain code reads it. For a scanned page and for a photo, Google's text recognition (OCR) reads it. Pasted text is its own text layer. Suro builds the text layer once, when the learner gives the material.
2. **Code adds pages before a tutor call.** Code matches the words of the learner's message against the text layer of every page, and it adds the pages that match. The tutor does not have to ask for them. The limit on the added pages of one call holds here too.
3. **Code checks the index against the text layer.** Each name, term, date, and number in a line of the page layer must be in the text of that page. For a scan, this compares two different readers: the model and the OCR. On a disagreement, the reading check reads that page again and writes the line again, once. Suro logs the case.
4. **One call on the whole material is a fallback, and v1 starts without it.** Suro adds it only if the build measures that the ways above do not perform as well as the owner expects. It then runs as the last step, before Suro calls a fact an outside fact, and it runs rarely. It is the call of the judge's second look in ADR 0004, used for the tutor.
5. **A learner's question goes through the ways in this order:** the pages that the call already has, the pages that code adds from the match, the page that the tutor names from the index, and then the source search of ADR 0005. If Suro adds the call on the whole material, it runs before the source search.
6. **v1 starts with no embeddings.** The trigger under "Consequences" stands. The owner added a second trigger: if the match by code of point 2 does not perform as well as expected, Suro can combine it with embeddings.

"Text layer" is a name for the build, like "index".

## Considered options

- **The whole material on every tutor call.** This was the decision of ADR 0001. We did not keep it. By calculation, reading a 50-page material in the tutor's calls costs $1.90 to $4.00, and each pause over 5 minutes adds $0.36 to $0.55. The learner allowance is $4 a month.
- **The whole material with the 1-hour stored copy.** We did not choose it. A write then costs twice the input price, and the cost of each call stays the same.
- **A lower page limit.** We did not choose it. By a rough estimate, the whole material fits the allowance only at 15 to 20 pages. No calculation of that figure is on record.
- **The pages of the objective, with a list of the concepts only.** We did not choose it. The tutor then cannot explain an idea from an earlier objective from its page, and a fact that a page states in passing is in no list.
- **Embeddings with a vector search.** We did not choose them for v1. Anthropic offers no embeddings, so they need a second AI provider, which the privacy notice must name. A scan or a photo has no text, so it needs a model that embeds images. At 50 pages, the whole index fits in the call, and the model finds the page by reading it. Since 2026-12-09, a scan and a photo have text in the text layer, so that reason no longer stands. The reason of the second provider stands.
- **An open-source OCR engine on Suro's server.** The owner chose on 2026-12-09 to try Google's OCR first. The open-source engine keeps each page on Suro's server, and it adds no service to the privacy notice. Google's OCR is less to build, and Suro's copy of each file is already on Google Cloud. No test compares the two.
- **Claude Haiku 5.5 as the second reader of a scan.** The owner chose later on 2026-12-09 to keep Google's OCR as the trial, and to test Haiku 5.5 beside it in the build. A transcript by Haiku 5.5 adds no recipient of a learner's pages and no second service. By calculation, it costs about $0.03 to $0.08 for 50 scanned pages, against about $0.08 for Google's OCR, and Sonnet 5.5 would cost about $0.51 to $1.66. We did not choose it as the trial, because the text layer checks a model's index, and a transcript by a model of the same family can repeat the same error. Anthropic's page on vision says that Claude "might hallucinate or make mistakes when interpreting low-quality, rotated, or very small images". Haiku 5.5 also refused 45 requests on one concept in the criterion test of 2026-12-04. No test compares the two readers. [the later decisions of 2026-12-09](https://github.com/calmxz/Suro/issues/1#issuecomment-7540070958) has the calculation and the pages that were read.
- **The call on the whole material as a regular step.** We did not choose it on 2026-12-09. By the figure in ADR 0004, a call costs $0.12 to $0.17 with no stored copy of the whole material, and a 50-page material already costs at least about $2.60 to $4.30 by calculation.

## Consequences

- The tutor does not see the pages of the other objectives. It sorts a learner's question from the index and from the pages that it has. No test shows how well it does this.
- A model writes the index, so the index can miss a detail. The index only finds pages. Suro never shows it to a learner and never judges with it. A miss costs one needless search for a source: Suro can then show a web page for a fact that the material states.
- Before the tutor calls a fact an outside fact, it asks for the page that the index points to. The word-for-word search for a quote across all pages stays as the guard. See point 29 of [How does Suro search for and check a source?](https://github.com/calmxz/Suro/issues/18).
- An answer that needs a page that the tutor lacks takes one more run of the call. The learner waits some seconds longer for that answer.
- Suro holds a model's notes on each page of a material. This changes a consequence of ADR 0001. Suro deletes the index with the material.
- The file at Anthropic stays until Suro deletes the material. The split, the reading check, and a change of the objectives read the whole material.
- A learner's request to change the objectives needs a new read of the whole material, and a new concept layer.
- The reading check no longer fills the stored copy for the first tutoring turn. The stored copy of a tutor call holds the pages of one objective and the index, so a new objective pays for one new write.
- The split reports a disagreement between the files of a material, because it reads all of them.
- A second call that checks a learner's statements against the whole material loses its low price. That price needed the tutor's stored copy of the whole material. The build's test of the second look starts from the pages of the objective.
- Point 7 of ADR 0004 says to look at the advisor tool again in this case. No session looked at it.
- Embeddings are worth a test if the page limit grows to some hundreds of pages, or if the build measures many wrong pages. The build measures how often the tutor names the right page, for a question whose answer is outside its pages.
- Every cost figure is a calculation. The build measures the cost of a real session, and that measurement still sets the page limit and the learner allowance.

The consequences below follow from the addition of 2026-12-09. The agent wrote them, and the owner did not approve each line.

- Since 2026-12-09, a miss of the index leads less often to a needless search for a source. The match by code runs before that search.
- Suro holds the text of each page. This changes a consequence of ADR 0001 again. The tutor, the split, and the reading check still read the real pages, so this is not the option "send only the text" that ADR 0001 rejected. Suro deletes the text layer with the material.
- Google reads each scanned page and each photo, and the privacy notice names it. The owner decided later on 2026-12-09 that the consent text names Google too, as a recipient for the reading of a scan and a photo. The text is in place before a tester gives Suro a scan or a photo, and it holds only while Google reads the pages. [Which privacy parts does the v1 build contain?](https://github.com/calmxz/Suro/issues/45) has the change.
- A session read extracts of Google's pages on 2026-12-09, and not the full pages. For Cloud Vision, an immediate call processes the image in memory and does not write it to disk. A batch call stores the image for a short time, with a limit of a few hours, and it writes its results to Suro's own bucket. For Document AI, a batch call stores the document encrypted, with a limit of one day. Both pages say that Google uses the content only to provide the service, and not for training. The owner decided that the build uses the immediate call if it fits a 50-page PDF, so that Google keeps no copy of a page. The pages are the [data usage FAQ of Cloud Vision](https://docs.cloud.google.com/vision/docs/data-usage) and [Document AI security and compliance](https://docs.cloud.google.com/document-ai/docs/security).
- The build tests Claude Haiku 5.5 beside Google's OCR. Pages with real text become poor photos, and both readers run against the known text. The test counts the errors on names, dates, and numbers, and how often each reader repeats an error of the index. The owner sets the pass line first.
- [How can Suro read a material reliably?](https://github.com/calmxz/Suro/issues/4) gives about $1.50 for 1,000 pages of cloud OCR, which is about $0.08 for a scan of 50 pages, and a free allowance of 500 to 1,000 pages a month. No session checked those figures against their sources. The build chooses the Google product.
- ADR 0002 says that the spending cap covers Cloud Run only. The build checks what bounds the cost of the OCR.
- The match by code and the check of the index do not cover content that is visual by nature, such as a diagram. Only a model that sees the page covers it: the index, and the call on the whole material if Suro adds it.
- The accuracy of the OCR on phone photos, and on English, Filipino, and mixed text, is not measured. The build's test set of real materials measures it.
- No test shows that the model and the OCR make different errors. A blurred digit can mislead both.
- The check of the index does not show which reader is right. What Suro does when the model and the OCR still disagree after the second reading is not decided.
- The word-for-word check of a quote can now search the OCR text of a scan. An OCR error can make a true quote fail that check. Whether the check uses the OCR text is not decided.
- How code picks the words of a message to match is not decided. A match on every word finds almost every page.
- The pages that code adds cost input tokens on that tutor call. The cost is not calculated.
- The level that the ways must reach is not set. The owner sets that pass line first, as for the index.
- If the ways fall short, Suro adds the call on the whole material, or embeddings beside the match by code. Which of the two comes first is not decided.
- Embeddings beside the match by code need a second AI provider, which the privacy notice names. The text layer gives a scan the text that embeddings need.
- If Suro adds the call on the whole material, its exact condition is not set. A limit on these calls in one session bounds the cost, and its value is not set.
- [Does a second look at a few matching pages save a true statement that the judge cannot find?](https://github.com/calmxz/Suro/issues/40) says that a plain text search of the pages is not a stage of its own in the judge's second look. That order stands. The match by code is in the tutor's path.
- The judge's input does not change. For a scan, the judge still gets the pages as images: see ADR 0004.
- The build counts how often each way finds the page, and how often the model and the OCR disagree. The first count decides whether Suro adds the call on the whole material or the embeddings.
- On 2026-12-11, the owner decided that the cost of the OCR does not count toward the learner allowance, as a trial. The learner allowance measures the AI spend from the Anthropic credits, and Google bills the OCR. The page limit bounds the OCR of one material. The build measures the cost of the OCR. If that cost matters, the owner looks at the point again, and the fallback is that the cost counts. Not checked: whether the Google Cloud credit pays for the OCR, and the figure of about $0.08 for a scan of 50 pages.
- On 2026-12-11, the owner decided what Suro does when the model and the OCR still disagree after the second reading, as a trial: Suro asks the learner. At the upload, next to the reading check's list of the pages that Suro could not read, Suro shows the part of the page and its reading. The learner confirms the reading, types what the page says, or skips. Nothing waits for the answer, and a skipped item stays marked as not confirmed in the index. The question says what Suro read and why it asks. The owner wants more words there than a short line such as "Is this 1898?", and the build writes them. The build counts how many such questions one material brings, because a poor photo can bring many. This closes the open point above on a disagreement after the second reading. No test ran.
- On 2026-12-12, the owner decided the form of the cost estimate that the learner sees at the review of the objectives: a share of the learner's usage for the month, with no amount in dollars. The learner sees no dollars anywhere. Two resolutions disagreed. [How does a tutoring session run from upload to mastery?](https://github.com/calmxz/Suro/issues/9) says that Suro shows the cost estimate for the whole session as information only. [How do sign-in, the adults-only gate, and per-learner spending limits work?](https://github.com/calmxz/Suro/issues/15) says that the learner never sees dollars. Both sentences now hold. The words of the estimate are for the build. The alternative was an estimate in dollars, as the only place where the learner sees money. No ADR holds the rules of the learner allowance, so this note is beside the note of 2026-12-11 on the learner allowance.
- On 2026-12-14, the owner confirmed that Suro deletes the text layer with the material. The agent wrote that sentence into the point of 2026-12-09 above on the text of each page, and the owner had not confirmed it. The owner's words: "everything gets deleted". The text layer goes in the same action as the file, the index, and the records of the session. The alternative was that Suro keeps the text layer after a deletion.
- On 2026-12-22, the owner confirmed that a request to change the objectives needs a new read of the whole material. The call writes only the concepts that change, and the concept layer of the index comes from the saved objectives. ADR 0020 holds the decision.
- On 2026-12-28, the owner replaced Google's OCR with RapidOCR on Suro's own server: see ADR 0031. The points above on Google's OCR, its cost, and its place in the consent text no longer stand. Google's Document AI is plan B.
- Since 2027-01-02, Suro asks about a disagreement on the review of the objectives, and not at the upload, because no AI has read the material then: see ADR 0037. This changes the point of 2026-12-11 above.
