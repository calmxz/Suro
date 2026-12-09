---
status: accepted
---

# Send each material to the model through the Files API on every turn

Suro uploads each material once to the Anthropic Files API. Every tutoring request then refers to the material by its `file_id`, with prompt caching. Suro does not extract the text of a material into its own storage first. We chose this because the model sees the real pages, including diagrams, and because the build needs no extraction step.

The decision was made on 2026-11-29 in [Which materials does v1 accept, and with what limits?](https://github.com/calmxz/Suro/issues/11). That ticket holds the cost figures and the sources.

The owner changed one part on 2026-12-08, as a trial. A tutor call no longer reads the whole material. It reads the pages of the current objective and an index of the material: see ADR 0008. The rest stands. Suro uploads each material once to the Files API, the split and the reading check read the whole material by its `file_id`, and Suro extracts no text.

The owner changed a second part on 2026-12-09, as a trial. Suro now keeps the text of each page, the text layer: see ADR 0008. Plain code reads it from a PDF page with real text, and Google's text recognition (OCR) reads it from a scanned page and from a photo. Code uses the text layer to find pages and to check the index. The tutor, the split, and the reading check still read the real pages.

## Considered options

- **Extract the text once, then send only the text.** This is about 40% cheaper for each turn. We rejected it because it adds a build step, and because a diagram becomes a description. With prompt caching, the saving is a few cents for each session.
- **Send the material as base64 in each request.** We rejected it because every request would carry the whole file, which is slow on a small host.

## Consequences

- Reading a material works only on Anthropic's own API. A different provider means a new reading design.
- A `file_id` saves the upload, not the cost. Every request pays for the material as input tokens, at the cache price when the cache is warm.
- The cache lasts 5 minutes. After a longer pause, the next request pays the full cache write price again.
- A file belongs to the workspace, not to a learner. The backend must keep the link between a learner and a `file_id`, and must never accept a `file_id` from the browser.
- A file stays at Anthropic until Suro deletes it or it expires. The deletion duty to learners covers these files too. The owner decided on 2026-12-07 that a file gets no expiry. An expiry is at most 90 days, and it cannot change after the upload, so it would break a session that a learner still uses. Suro deletes the file when the learner deletes the session or the account, or 6 months after the learner's last use of Suro. The period was first 12 months after the last sign-in. The owner changed it later on 2026-12-07, with the choice of a sign-in that has no end: see ADR 0007. A learner who loses an idle place keeps the account and the records, by the place rules.
- Suro keeps its own copy of each uploaded file in private storage on Google Cloud, and its database refers to that copy. The owner decided this on 2026-12-07. A file that Suro uploads to the Files API cannot be downloaded again, and the judge needs the pages of a concept. Suro deletes both copies together. The copy is the file as the learner gave it, and not extracted text. In the tests, the judge got text that plain code read from the pages. The build decides whether the judge gets that text or the pages cut from the file.
- Suro recognizes a material that a learner gives again by a fingerprint of the file's bytes, for that learner only. A photo that the learner takes again has other bytes, so it counts as a new material.
- Suro holds no extracted text of a material. Work that needs the text, such as splitting a material into concepts, must ask the model. Since 2026-12-08, Suro holds an index of each material, which is a model's notes on each page. See ADR 0008.
- Since 2026-12-08, the consequences above on the cost of every request and on the cache hold for a call that reads the whole material: the split, and the reading check. A tutor call pays for the pages of one objective and for the index.
- Since 2026-12-09, Suro holds the text layer of each material, and "Suro holds no extracted text" no longer stands. This is not the rejected option "extract the text once, then send only the text": a model still reads the real pages, and the text layer only finds pages and checks the index. Suro deletes the text layer with the material. Google reads each scanned page and each photo, so the deletion duty also covers what Google keeps. See ADR 0008.
