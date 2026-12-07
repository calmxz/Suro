---
status: accepted
---

# Suro's server runs the source search, and code shows the checked answer

For each outside fact, Suro's server runs the search, fetches the pages, and has separate model calls write and check a short answer. Plain code then shows the checked answer word for word, with its source. The tutor does not search, and it does not write the sourced answer. We chose this because the server must start every search, and because the learner must read exactly the text that passed the checks.

The decision was made on 2026-12-05 in [How does Suro search for and check a source?](https://github.com/calmxz/Suro/issues/18). That ticket holds the facts from the documentation and the points that are not tested.

## The decision

1. The tutor names the kind of each learner question in a field of its reply: the material answers it, it is closely related, or it is unrelated. It names a missing idea the same way. It also marks each outside fact that it states while it teaches. Plain code starts every search.
2. Suro searches first and writes second. The tutor restates the question as one sentence that stands alone, and code uses that sentence as the first query.
3. Suro's server calls the search service and fetches each page itself. Code applies the block list before a fetch. The quote always comes from Suro's own copy of the page.
4. Three model calls work on a search, and none of them reads the material. The writer writes one to three sentences from the page text, in its own words, and cites a block of the page for each sentence. A block is one or two sentences of the page. The checker says whether each block supports its sentence. It gets the block and the paragraph around it, and code picks the paragraph. The reviewer can object to the fact.
5. A source passes four checks: the link opens, the quote is on the page word for word, the checker answers "supported", and the reviewer has no objection.
6. Plain code shows the checked answer word for word, with the link, the site name, and the date. The quote is the cited block. The learner sees it only after they open it with a control. Code adds the answer to the tutor's conversation, and the tutor ties it back to the material.
7. Suro never shows its own outside fact before the checks end. The learner sees a status line until the source or the label is ready.
8. Suro saves each checked answer in the records of the session and shows it again with its original date.

The model of each call, the search service, the number of attempts, and the reviewer are trials. The ticket names each one.

A test on 2026-12-07 covered the checker, the reviewer, and the guards against a hidden instruction. [Do the checker, the reviewer, and the guards against hidden instructions do their jobs?](https://github.com/calmxz/Suro/issues/49) holds the result. After the test, the owner moved the checker to Sonnet 5.5, at low effort. The writer stays on Haiku 5.5. The reviewer stays on Sonnet 5.5, at low effort.

## Considered options

- **The Claude web search tool inside the tutor's conversation.** We did not choose it. Sonnet 5.5 rejects a forced tool call, so the model decides whether to search, and it skips a search for an established fact. The result gives a quote of at most 150 characters, and the page text is encrypted, so the word-for-word check needs a second fetch. The search results also stay in the conversation and are paid again on every later turn.
- **The tutor answers first, and Suro then looks for a page that supports each fact.** We did not choose it for a question. It needs one search for each fact, and more answers end without a source. Suro still works in this order when the claim exists before the search: a fact that the tutor marked, or a statement that the judge doubts.
- **The tutor writes the sourced answer from the passages.** We did not choose it. The tutor has a fixed reply format, and the API rejects a request that has both citations and a fixed reply format. The tutor's wording can also differ from the text that was checked.
- **The Claude web fetch tool.** We did not choose it. The model decides when to fetch, and its documentation warns of a data risk with untrusted input. A fetch by the server is also the first check.
- **A search through an MCP server, or through a skill.** With an MCP server, the model decides when to call the tool. A skill on the API runs in a container with no network access. The owner removed the MCP arm from the later comparison on 2026-12-05.

## Consequences

- The tutor's reply format has fields for the kind of question, the stand-alone question, the missing idea, and each marked outside fact. Every tutor call carries them, because a session has one reply format.
- The writer does not read the material, so its answer can be pitched wrongly for the learner. The tutor's next message is the only place that connects the answer to the material.
- The search service sits behind one piece of code, so Suro can change it. A query comes from a learner's question, so the privacy notice names the service.
- A fetched page is untrusted input. The writer and the checker have no tools, no material, and no learner data. Code removes scripts, comments, and hidden elements before a model reads a page. The page text goes to the model as citable blocks, and the prompt treats a block as text to quote. The checker reports a block that gives instructions, and Suro then drops the page. v1 runs no browser, so it does not detect text that only a style hides. In the test of 2026-12-07, the writer followed no planted instruction that the cleaning left, and the checker reported each one. Each planted instruction named an AI openly, so no test covers an instruction that looks like ordinary page text.
- The owner chose the short, closed quote on 2026-12-05. The learner reads the writer's own words, and Suro shows and saves little of a page's text. The check of the quote runs on the server, so it does not need the learner to see the quote. A learner who does not open the quote does not compare it with the page.
- The checker gets the paragraph around a block, as context only. The owner chose this on 2026-12-07, after the test. With the short block alone, the checker rejected a quarter to a half of the correct blocks that point to their paragraph with a word such as "it". With the paragraph, it accepted nearly all of them. The paragraph has a cost: the checker can accept a block when only the paragraph states the fact. On Haiku 5.5, that happened in 0 or 1 of 20 such pairs in each run, at each effort level. On Sonnet 5.5 at low effort, it happened in none, in two runs. So the checker runs on Sonnet 5.5. With a stored copy of its prompt, one check then costs about $0.0007, against about $0.00005 on Haiku 5.5. With no stored copy, it costs about $0.004, against about $0.0002. A stored copy lasts 5 minutes, so the first check of an answer pays the higher cost. The owner confirmed the choice with both figures.
- The server fetches pages from addresses that a search returns. The fetch code refuses private addresses, and it limits the size and the time of a fetch.
- A page that needs JavaScript, or a site that refuses the fetch, gives no source.
- The judge names a doubted statement in a field of its reply. No judge test ran with that field.
- The search for a doubted statement runs before the verdict. The owner decided this on 2026-12-07, as a trial. Until then, the verdict came first, and the search never changed it. For a statement that the learner added, the result now decides whether the statement counts: a source that contradicts it makes it an error, and a supporting source brings no penalty. With no source, the statement gets the label "Not confirmed" and counts neither way, and the learner can start one more search from its card. In the passage test, the judge at low effort held back 59 of 59 answers with a false added sentence, by its own knowledge. So the build counts early how often a false statement ends as "Not confirmed". A statement of the material brings no penalty, and ADR 0006 holds that decision. The learner waits for such a verdict, and no test measured the wait. [What does Suro do when the judge believes that a statement of the material is false?](https://github.com/calmxz/Suro/issues/42) has the rules.
- Three labels tell the learner why an answer has no checked source. "Not sourced" means that a search ran and no source passed the checks. "Source not checked" means that a model refused the check. "Not searched" means that the paid search did not run after two requests. The owner added the third label on 2026-12-07, in the same ticket. For a verdict, the last two count like "no source passed", and so does a search that passes the limit on the wait. A fourth label, "Not confirmed", is of another kind: it is on a statement of the learner that no source confirms or contradicts.
- The reviewer judges by the model's own knowledge, and the model can be wrong. It can drop a true source. It never makes a fact count as true. In the test of 2026-12-07, it caught 37 of 40 false facts that are well known, and 12 of 20 false details of real pages. It cannot catch a false statement about an event after the end of its knowledge.
- ADR 0004 names the split, the tutor, and the judge. This decision adds the writer, the checker, and the reviewer. The rules of ADR 0004 hold for them: a call returns a result, and plain code saves it and applies the fixed rules.
