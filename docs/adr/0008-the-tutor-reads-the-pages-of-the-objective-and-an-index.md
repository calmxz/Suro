---
status: accepted
---

# The tutor reads the pages of the current objective and an index of the material

A tutor call does not read the whole material. It gets the pages of the current objective, the pages of the earlier concepts that the objective builds on, and an index of the material. When the tutor needs another page, it names the page, and plain code adds it. We chose this because the whole material on every call costs more than the learner allowance covers, and because a pause over 5 minutes pays for the whole material again.

The owner decided this on 2026-12-08, in [the review before the spec](https://github.com/calmxz/Suro/issues/1#issuecomment-7513991563). That comment holds the figures and the points that are not tested. The decision replaces "on every turn" in ADR 0001, and it changes point 6 of ADR 0004. It is a trial, and no test ran.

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

## Considered options

- **The whole material on every tutor call.** This was the decision of ADR 0001. We did not keep it. By calculation, reading a 50-page material in the tutor's calls costs $1.90 to $4.00, and each pause over 5 minutes adds $0.36 to $0.55. The learner allowance is $4 a month.
- **The whole material with the 1-hour stored copy.** We did not choose it. A write then costs twice the input price, and the cost of each call stays the same.
- **A lower page limit.** We did not choose it. By a rough estimate, the whole material fits the allowance only at 15 to 20 pages. No calculation of that figure is on record.
- **The pages of the objective, with a list of the concepts only.** We did not choose it. The tutor then cannot explain an idea from an earlier objective from its page, and a fact that a page states in passing is in no list.
- **Embeddings with a vector search.** We did not choose them for v1. Anthropic offers no embeddings, so they need a second AI provider, which the privacy notice must name. A scan or a photo has no text, so it needs a model that embeds images. At 50 pages, the whole index fits in the call, and the model finds the page by reading it.

## Consequences

- The tutor does not see the pages of the other objectives. It sorts a learner's question from the index and from the pages that it has. No test shows how well it does this.
- A model writes the index, so the index can miss a detail. The index only finds pages. Suro never shows it to a learner and never judges with it. A miss costs one needless search for a source: Suro can then show a web page for a fact that the material states.
- Before the tutor calls a fact an outside fact, it asks for the page that the index points to. The word-for-word search for a quote across all pages stays as the guard. See ADR 0005.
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
